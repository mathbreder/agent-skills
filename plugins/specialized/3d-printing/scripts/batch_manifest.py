"""Single-writer, atomic JSON checkpoints for resumable print batches."""
import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

VERSION = 1
STAGES = ("geometry", "layout", "slice", "preview", "artifact", "physical")
STATES = {"pending", "pass", "fail", "not_applicable"}
MAX_BYTES = 16 * 1024 * 1024


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    with Path(path).open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def _require_string_keys(value):
    # JSON object keys must be strings; coercion can create duplicate keys.
    # Track containers by identity so shared or cyclic input cannot loop here.
    pending = [value]
    seen = set()
    while pending:
        current = pending.pop()
        if not isinstance(current, (dict, list, tuple)) or id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, dict):
            if any(not isinstance(key, str) for key in current):
                raise ValueError("JSON object keys must be strings")
            pending.extend(current.values())
        else:
            pending.extend(current)


def validate(doc):
    if not isinstance(doc, dict) or doc.get("version") != VERSION:
        raise ValueError("unsupported manifest version")
    _require_string_keys(doc)
    if not isinstance(doc.get("batch_id"), str) or not doc["batch_id"].strip():
        raise ValueError("missing batch ID")
    if not isinstance(doc.get("items"), dict) or not doc["items"]:
        raise ValueError("missing items")
    for key, item in doc["items"].items():
        if not isinstance(key, str) or not key.strip() or not isinstance(item, dict):
            raise ValueError("invalid item")
        for field in ("plan", "observed", "checks", "job", "outputs", "errors"):
            if field not in item:
                raise ValueError("missing " + field)
        plan = item["plan"]
        if not isinstance(plan, dict) or not isinstance(plan.get("sources"), dict) or not plan["sources"]:
            raise ValueError("missing sources")
        if any(not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v)
               for v in plan["sources"].values()):
            raise ValueError("invalid source hash")
        for field in ("components", "transforms", "profiles", "output_kind"):
            if field not in plan:
                raise ValueError("missing plan " + field)
        if item.get("plan_hash") != fingerprint(plan):
            raise ValueError("plan fingerprint mismatch")
        if not isinstance(item["observed"], dict) or not isinstance(item["outputs"], dict) or not isinstance(item["errors"], list):
            raise ValueError("invalid observation, output or error record")
        if not isinstance(item["job"], dict) or item["job"].get("state") not in ("idle", "running", "blocked", "unknown", "terminal"):
            raise ValueError("invalid job state")
        if not isinstance(item["checks"], dict) or set(item["checks"]) != set(STAGES):
            raise ValueError("invalid checks")
        for check in item["checks"].values():
            if (not isinstance(check, dict) or not isinstance(check.get("state"), str)
                    or check["state"] not in STATES
                    or (check["state"] != "pending" and not check.get("evidence"))):
                raise ValueError("invalid check or missing evidence")
    return doc


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("manifest too large")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject_constant(value):
        raise ValueError("invalid JSON constant: " + value)
    doc = json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
    # Reject overflowed numeric literals (e.g. 1e999) anywhere in the document.
    json.dumps(doc, allow_nan=False)
    return validate(doc)


def save(path, doc):
    validate(doc)
    path = Path(path)
    data = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False).encode()
    if len(data) > MAX_BYTES:
        raise ValueError("manifest too large")
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".batch-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        if os.name == "posix":
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def new_item(plan):
    return {"plan": plan, "plan_hash": fingerprint(plan), "observed": {},
            "checks": {stage: {"state": "pending"} for stage in STAGES},
            "job": {"state": "idle"}, "outputs": {}, "errors": []}


def replan(item, plan):
    if item["plan_hash"] == fingerprint(plan):
        return item
    if item["job"]["state"] not in ("idle", "terminal"):
        raise ValueError("reconcile active or unknown job first")
    replacement = new_item(plan)
    replacement["errors"] = item["errors"] + [{"reason": "plan changed; prior evidence invalidated"}]
    return replacement


def resume_action(item):
    if item["job"]["state"] not in ("idle", "terminal"):
        return "reconcile"
    if all(c["state"] in ("pass", "not_applicable") for c in item["checks"].values()):
        return "verify_checkpoint"
    return "resume_pending"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args()
    doc = load(args.manifest)
    print(json.dumps({key: resume_action(item) for key, item in doc["items"].items()}, indent=2))


if __name__ == "__main__":
    main()
