"""Check captured MCP initialize replies for consistent server identity."""

import argparse
import json
from pathlib import Path
from typing import Any


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def audit_identity(fixture: dict) -> dict:
    """Compare exact expected name/version against each required transport."""
    if not isinstance(fixture, dict):
        raise ValueError("Expected an object")
    expected = fixture.get("expected")
    required = fixture.get("required_transports")
    captures = fixture.get("captures")
    if (
        not isinstance(expected, dict)
        or not _text(expected.get("name"))
        or not _text(expected.get("version"))
        or not isinstance(required, list)
        or not required
        or not all(_text(x) for x in required)
        or len(set(required)) != len(required)
        or not isinstance(captures, list)
    ):
        raise ValueError("Invalid expected identity, required transports or captures")

    seen = set()
    reports = []
    for index, capture in enumerate(captures, 1):
        if not isinstance(capture, dict) or not _text(capture.get("transport")):
            raise ValueError(f"Invalid capture {index}")
        transport = capture["transport"]
        problems: list[str] = []
        if transport in seen:
            problems.append("duplicate-transport")
        seen.add(transport)
        reply = capture.get("reply")
        if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0" or "id" not in reply:
            problems.append("invalid-reply")
        elif "error" in reply:
            problems.append("error-reply")
        else:
            result = reply.get("result")
            if not isinstance(result, dict) or not _text(result.get("protocolVersion")):
                problems.append("invalid-initialize-result")
            else:
                identity = result.get("serverInfo")
                if not isinstance(identity, dict):
                    problems.append("missing-server-info")
                else:
                    for field in ("name", "version"):
                        actual = identity.get(field)
                        if not _text(actual):
                            problems.append(f"missing-{field}")
                        elif actual != expected[field]:
                            problems.append(f"{field}-mismatch")
        reports.append({"transport": transport, "ok": not problems, "problems": problems})

    missing = [t for t in required if t not in seen]
    return {"ok": not missing and all(r["ok"] for r in reports), "missing_transports": missing, "reports": reports}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
        report = audit_identity(fixture)
    except (OSError, UnicodeError, ValueError):
        print("Invalid fixture; use synthetic captured initialize replies.")
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
