"""Opt-in stdio -> loopback HTTP JSON bridge for OrcaSlicer nightly 77e54242.

Repairs the observed incorrect chunked header only for a valid JSON body.
Not a complete Streamable HTTP/SSE implementation or a permission boundary.
"""
import argparse
import json
import os
import re
import socket
import sys
import time
from pathlib import Path

MAX_RESPONSE = 32 * 1024 * 1024
HEADER_VALUE = re.compile(r"[\x21-\x7e]+\Z")


def header_value(value):
    if not isinstance(value, str) or not HEADER_VALUE.fullmatch(value):
        raise ValueError("invalid HTTP header value")
    return value


def read_token(server_json):
    with Path(server_json).open(encoding="utf-8") as file:
        return header_value(json.load(file)["token"])


def dechunk(data):
    out = bytearray()
    while True:
        end = data.find(b"\r\n")
        if end < 0:
            raise ValueError("incomplete chunk header")
        length = data[:end].split(b";", 1)[0]
        if not re.fullmatch(b"[0-9a-fA-F]+", length):
            raise ValueError("invalid chunk size")
        size = int(length, 16)
        data = data[end+2:]
        if size == 0:
            if data == b"\r\n" or (data.endswith(b"\r\n\r\n") and b":" in data):
                return bytes(out)
            raise ValueError("invalid chunk terminator")
        if size > len(data)-2 or data[size:size+2] != b"\r\n":
            raise ValueError("truncated chunk")
        out.extend(data[:size])
        data = data[size+2:]


def decode_response(raw):
    head, separator, body = raw.partition(b"\r\n\r\n")
    if not separator:
        raise ValueError("invalid HTTP response")
    lines = head.decode("latin-1").split("\r\n")
    status = int(lines[0].split()[1])
    headers = {}
    for line in lines[1:]:
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError("invalid HTTP header")
        key = key.lower()
        if key in headers:
            raise ValueError("duplicate HTTP header")
        headers[key] = value.strip()
    if status not in (200, 202, 204):
        raise ValueError(f"HTTP status {status}")
    if headers.get("content-type", "").lower().startswith("text/event-stream"):
        raise ValueError("SSE is unsupported by this build-specific bridge")
    transfer = headers.get("transfer-encoding", "").lower()
    if transfer:
        if transfer != "chunked":
            raise ValueError("unsupported HTTP transfer encoding")
        try:
            parsed = json.loads(body)
            if not isinstance(parsed, dict):
                raise ValueError("expected JSON-RPC object")
        except (ValueError, UnicodeError):
            body = dechunk(body)
    elif "content-length" in headers and int(headers["content-length"]) != len(body):
        raise ValueError("incomplete HTTP body")
    if not body.strip():
        return headers, None
    message = json.loads(body)
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        raise ValueError("expected JSON-RPC 2.0 object")
    return headers, message


def post(message, token, port, timeout, session=None, protocol=None):
    payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
    headers = ["POST /mcp HTTP/1.1", f"Host: 127.0.0.1:{port}",
               f"Authorization: Bearer {header_value(token)}",
               "Content-Type: application/json", "Accept: application/json, text/event-stream",
               f"Content-Length: {len(payload)}", "Connection: close"]
    if session:
        headers.append("Mcp-Session-Id: " + header_value(session))
    if protocol:
        headers.append("MCP-Protocol-Version: " + header_value(protocol))
    deadline = time.monotonic() + timeout
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as sock:
        sock.sendall(("\r\n".join(headers) + "\r\n\r\n").encode("ascii") + payload)
        raw = bytearray()
        while True:
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError("bridge deadline exceeded")
            sock.settimeout(remaining)
            chunk = sock.recv(65536)
            if not chunk:
                break
            raw.extend(chunk)
            if len(raw) > MAX_RESPONSE:
                raise ValueError("response size limit exceeded")
    return decode_response(bytes(raw))


def emit(message):
    sys.stdout.write(json.dumps(message, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def serve(token, port, timeout):
    session = protocol = None
    for line in sys.stdin:
        try:
            message = json.loads(line)
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                raise ValueError("invalid request")
        except (ValueError, UnicodeError):
            emit({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid request"}})
            continue
        try:
            headers, response = post(message, token, port, timeout, session, protocol)
            if "mcp-session-id" in headers:
                session = header_value(headers["mcp-session-id"])
            if message.get("method") == "initialize" and response:
                result = response.get("result")
                if isinstance(result, dict) and "protocolVersion" in result:
                    protocol = header_value(result["protocolVersion"])
            if "id" in message:
                if response is None or response.get("id") != message["id"]:
                    raise ValueError("missing or mismatched response id")
                emit(response)
        except (OSError, ValueError, KeyError, TypeError, UnicodeError):
            # Never echo raw HTTP, exception text, token, path or server.json.
            if "id" in message:
                emit({"jsonrpc": "2.0", "id": message["id"],
                      "error": {"code": -32000, "message": "Orca bridge HTTP/JSON transport failed"}})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-json", default=os.environ.get("ORCA_MCP_SERVER_JSON"))
    parser.add_argument("--port", type=int, default=13619)
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args(argv)
    try:
        if not args.server_json or not 1 <= args.port <= 65535 or not 0 < args.timeout <= 600:
            raise ValueError("invalid configuration")
        token = read_token(args.server_json)
    except (OSError, ValueError, KeyError, TypeError):
        print("Orca bridge configuration invalid; provide private server.json path", file=sys.stderr)
        return 1
    serve(token, args.port, args.timeout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
