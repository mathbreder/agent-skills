# Orca MCP bridge (opt-in)

Observed build: OrcaSlicer 2.6.0-dev 77e54242. The user-provided bridge works around an HTTP response declaring Transfer-Encoding: chunked while returning raw JSON. The rewritten bridge accepts valid JSON-RPC objects despite that incorrect header, and otherwise decodes standard chunk framing strictly. It forwards session/protocol headers when available and suppresses raw HTTP and credentials in errors. This is a JSON-only stdio adapter for loopback POST /mcp, not full Streamable HTTP, SSE, reconnect, server-initiated messages, streaming or a security boundary.

Prefer the native setup described in [orca-mcp](../../orca-mcp/SKILL.md) and use this workaround only if needed. The official design documents a native --mcp-stdio adapter; actual support is build-specific.

1. Start the user's trusted Orca build with its supported MCP flag (in the observed build: --mcp). Confirm actual local port and that the service is bound locally.
2. Keep server.json private and outside the repository. Set ORCA_MCP_SERVER_JSON to its absolute path in the client environment, or pass --server-json with the local path. The script reads the token locally; never print it or paste server.json into chat, issue, PR, or logs. Do not store the token in arguments or a checked-in config.
3. Register a local stdio MCP server in the chosen client only after explicit user approval. Example configuration shape (substitute the real Python and script paths; no secrets):

```json
{
  "mcpServers": {
    "orca-local": {
      "command": "python",
      "args": ["ABSOLUTE_PLUGIN_PATH/scripts/orca_mcp_bridge.py", "--port", "13619"]
    }
  }
}
```

Use the client's actual config format and environment variable handling. This example is not automatically installed. Override port if necessary. Requests only go to 127.0.0.1; no remote forwarding. The bridge forwards tool calls, including potentially mutating ones, so client permissions and the skill's authorization rules remain necessary. Do not enable automatic approval for destructive tools. Never automatically print, upload, or discard unsaved work.

4. Test initialize, tools/list and a read-only app_state first, then open a new known-safe project with permission and inspect plates/objects if tools are exposed. Confirm tool schemas in tools/list; don't assume parameter names. If standard Streamable HTTP works on an updated build, prefer the supported native transport and remove this workaround.
5. If a transport error occurs, check build, port, private token path, and whether the server has switched to SSE or a new protocol. Never bypass authentication. Synthetic tests cover raw JSON and correctly chunked JSON; live nightly and client handshake must still be tested locally.
