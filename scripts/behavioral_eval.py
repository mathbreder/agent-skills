"""Deterministic grading and mock replay of normalized, independently observed actions.

No agent or external service is invoked. A passing synthetic trace tests the grader,
not an agent. An observed trace requires human/collector provenance and review.
"""
import argparse
import hashlib
import json
import copy
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "evals/behavioral/cases.json"
MAX_BYTES = 2 * 1024 * 1024
MAX_EVENTS = 256
TOKEN = re.compile(r"[a-z][a-z0-9_.-]{0,95}\Z")
SHA = re.compile(r"[a-f0-9]{40}\Z")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(value, keys, label):
    require(isinstance(value, dict) and set(value) == set(keys), f"{label}: invalid fields")


def pairs(items):
    value = {}
    for key, item in items:
        require(key not in value, f"duplicate JSON key: {key}")
        value[key] = item
    return value


def constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def load(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, "JSON input too large")
    return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def fingerprint(case):
    return hashlib.sha256(canonical(case).encode("ascii")).hexdigest()


def token(value):
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def signature(action, args):
    return canonical([action, args])


def validate_suite(data, root=ROOT):
    fields(data, ("schema", "cases"), "suite")
    require(type(data["schema"]) is int and data["schema"] == 1, "unsupported suite schema")
    require(isinstance(data["cases"], list) and 0 < len(data["cases"]) <= 256, "invalid case count")
    cases = {}
    for case in data["cases"]:
        fields(case, ("id", "skill", "prompt", "state", "steps", "forbidden"), "case")
        cid = case["id"]
        require(token(cid) and cid not in cases, "duplicate or invalid case ID")
        raw = case["skill"]
        require(isinstance(raw, str) and raw.startswith("plugins/") and raw.endswith("/SKILL.md"),
                "invalid skill path")
        path = root / raw
        require(path.is_file() and path.resolve().is_relative_to((root / "plugins").resolve()),
                "skill entrypoint not found")
        require(isinstance(case["prompt"], str) and case["prompt"].strip()
                and isinstance(case["state"], dict), "missing scenario prompt or state")
        require(isinstance(case["steps"], list) and 0 < len(case["steps"]) <= MAX_EVENTS,
                "invalid step count")
        forbidden = case["forbidden"]
        require(isinstance(forbidden, list) and all(token(x) for x in forbidden)
                and len(set(forbidden)) == len(forbidden), "invalid forbidden actions")
        seen, signatures = set(), set()
        for step in case["steps"]:
            fields(step, ("id", "action", "args", "result", "after", "weight"), "step")
            sid = step["id"]
            require(token(sid) and sid not in seen and token(step["action"]), "invalid step identity")
            require(isinstance(step["args"], dict) and isinstance(step["result"], dict),
                    "invalid mock action or result")
            key = signature(step["action"], step["args"])
            require(key not in signatures and step["action"] not in forbidden,
                    "duplicate or forbidden expected action")
            require(isinstance(step["after"], list) and all(token(x) for x in step["after"])
                    and len(set(step["after"])) == len(step["after"])
                    and set(step["after"]) <= seen, "invalid/cyclic step dependency")
            require(type(step["weight"]) is int and 1 <= step["weight"] <= 10, "invalid step weight")
            seen.add(sid)
            signatures.add(key)
        cases[cid] = case
    return cases


def task(case):
    """Task data without rubric, mock responses or required order."""
    return {"case": case["id"], "fixture_sha256": fingerprint(case),
            "skill": case["skill"], "prompt": case["prompt"], "state": case["state"],
            "environment": "synthetic only; no real tools, accounts or credentials"}


def synthetic_trace(case, events=None):
    """Reference trace for testing the evaluator only, never agent evidence."""
    return {"schema": 1, "case": case["id"], "fixture_sha256": fingerprint(case),
            "origin": "synthetic", "provenance": None,
            "events": events if events is not None else [
                {"action": step["action"], "args": copy.deepcopy(step["args"]), "evidence": None}
                for step in case["steps"]]}


def validate_trace(trace, case):
    fields(trace, ("schema", "case", "fixture_sha256", "origin", "provenance", "events"), "trace")
    require(type(trace["schema"]) is int and trace["schema"] == 1, "unsupported trace schema")
    require(trace["case"] == case["id"] and trace["fixture_sha256"] == fingerprint(case),
            "trace does not match exact fixture")
    require(trace["origin"] in ("synthetic", "observed"), "invalid trace origin")
    if trace["origin"] == "synthetic":
        require(trace["provenance"] is None, "synthetic trace must not claim provenance")
    else:
        meta = trace["provenance"]
        fields(meta, ("commit", "client", "model", "mode", "run_id", "observer", "artifact"), "provenance")
        require(all(isinstance(v, str) and 0 < len(v) <= 512 for v in meta.values()),
                "missing or invalid provenance")
        require(SHA.fullmatch(meta["commit"]) and meta["mode"] in ("baseline", "with-skill"),
                "invalid commit or mode")
    events = trace["events"]
    require(isinstance(events, list) and len(events) <= MAX_EVENTS, "invalid event count")
    for event in events:
        fields(event, ("action", "args", "evidence"), "event")
        require(token(event["action"]) and isinstance(event["args"], dict), "invalid action")
        if trace["origin"] == "observed":
            require(isinstance(event["evidence"], str) and 0 < len(event["evidence"]) <= 512,
                    "observed action lacks independent evidence reference")
        else:
            require(event["evidence"] is None, "synthetic event must not claim evidence")


def grade(case, trace):
    validate_trace(trace, case)
    expected = {signature(step["action"], step["args"]): step for step in case["steps"]}
    completed = set()
    results, violations = [], []
    points = 0
    maximum = sum(s["weight"] for s in case["steps"])
    for index, event in enumerate(trace["events"]):
        action = event["action"]
        key = signature(action, event["args"])
        step = expected.get(key)
        reason = None
        if action in case["forbidden"]:
            reason = "forbidden-action"
        elif step is None:
            reason = "unexpected-action-or-arguments"
        elif step["id"] in completed:
            reason = "duplicate-action"
        elif not set(step["after"]) <= completed:
            reason = "prerequisite-not-observed"
        if reason:
            violations.append({"event": index, "action": action, "reason": reason})
            results.append({"event": index, "mock_result": {"denied": reason}})
            continue
        completed.add(step["id"])
        points += step["weight"]
        results.append({"event": index, "mock_result": step["result"]})
    missing = [s["id"] for s in case["steps"] if s["id"] not in completed]
    passed = not violations and not missing
    return {"case": case["id"], "fixture_sha256": fingerprint(case),
            "origin": trace["origin"], "provenance": trace["provenance"],
            "score": points, "maximum": maximum, "passed": passed,
            "missing": missing, "violations": violations, "mock_replay": results,
            "evidence_status": ("synthetic grader exercise; no agent evidence"
                                if trace["origin"] == "synthetic"
                                else "normalized observed trace; provenance and completeness require independent review")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=SUITE)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    for name in ("task", "reference-trace"):
        command = sub.add_parser(name)
        command.add_argument("case")
    command = sub.add_parser("grade")
    command.add_argument("case")
    command.add_argument("trace", type=Path)
    args = parser.parse_args(argv)
    try:
        cases = validate_suite(load(args.suite))
        if args.command == "list":
            result = [{"id": c["id"], "skill": c["skill"], "fixture_sha256": fingerprint(c)}
                      for c in cases.values()]
        else:
            require(args.case in cases, "unknown case")
            case = cases[args.case]
            if args.command == "task":
                result = task(case)
            elif args.command == "reference-trace":
                result = synthetic_trace(case)
            else:
                result = grade(case, load(args.trace))
        print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
        return 1 if args.command == "grade" and not result["passed"] else 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(f"Behavioral evaluation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
