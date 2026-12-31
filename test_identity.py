import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mcp_identity_contract import audit_identity


def reply(name="fixture-server", version="1.2.3", protocol="2025-11-25"):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "protocolVersion": protocol,
            "capabilities": {},
            "serverInfo": {"name": name, "version": version},
        },
    }


def fixture():
    return {
        "expected": {"name": "fixture-server", "version": "1.2.3"},
        "required_transports": ["stdio", "http"],
        "captures": [
            {"transport": "stdio", "reply": reply()},
            {"transport": "http", "reply": reply()},
        ],
    }


class AuditTests(unittest.TestCase):
    def test_match(self):
        self.assertTrue(audit_identity(fixture())["ok"])

    def test_sdk_version_leak(self):
        x = fixture()
        x["captures"][1]["reply"] = reply(version="1.30.0")
        self.assertEqual(audit_identity(x)["reports"][1]["problems"], ["version-mismatch"])

    def test_name_mismatch(self):
        x = fixture()
        x["captures"][0]["reply"] = reply(name="other")
        self.assertFalse(audit_identity(x)["ok"])

    def test_missing_transport(self):
        x = fixture()
        x["captures"].pop()
        self.assertEqual(audit_identity(x)["missing_transports"], ["http"])

    def test_empty_captures(self):
        x = fixture()
        x["captures"] = []
        self.assertFalse(audit_identity(x)["ok"])

    def test_duplicate_capture(self):
        x = fixture()
        x["captures"].append(copy.deepcopy(x["captures"][0]))
        self.assertIn("duplicate-transport", audit_identity(x)["reports"][2]["problems"])

    def test_no_required_transport(self):
        x = fixture()
        x["required_transports"] = []
        with self.assertRaises(ValueError):
            audit_identity(x)

    def test_duplicate_requirements(self):
        x = fixture()
        x["required_transports"] = ["stdio", "stdio"]
        with self.assertRaises(ValueError):
            audit_identity(x)

    def test_error_reply(self):
        x = fixture()
        x["captures"][0]["reply"] = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32603}}
        self.assertEqual(audit_identity(x)["reports"][0]["problems"], ["error-reply"])

    def test_invalid_envelope(self):
        x = fixture()
        x["captures"][0]["reply"] = {"serverInfo": {"name": "fixture-server"}}
        self.assertEqual(audit_identity(x)["reports"][0]["problems"], ["invalid-reply"])

    def test_missing_init_protocol(self):
        x = fixture()
        del x["captures"][0]["reply"]["result"]["protocolVersion"]
        self.assertIn("invalid-initialize-result", audit_identity(x)["reports"][0]["problems"])

    def test_different_negotiated_protocol_versions(self):
        x = fixture()
        x["captures"][1]["reply"] = reply(protocol="2025-06-18")
        self.assertTrue(audit_identity(x)["ok"])

    def test_missing_server_info(self):
        x = fixture()
        del x["captures"][0]["reply"]["result"]["serverInfo"]
        self.assertIn("missing-server-info", audit_identity(x)["reports"][0]["problems"])

    def test_missing_identity_fields(self):
        x = fixture()
        x["captures"][0]["reply"]["result"]["serverInfo"] = {}
        self.assertEqual(audit_identity(x)["reports"][0]["problems"], ["missing-name", "missing-version"])

    def test_bad_version_type(self):
        x = fixture()
        x["captures"][0]["reply"]["result"]["serverInfo"]["version"] = 123
        self.assertIn("missing-version", audit_identity(x)["reports"][0]["problems"])

    def test_expected_bad_name(self):
        x = fixture()
        x["expected"]["name"] = ""
        with self.assertRaises(ValueError):
            audit_identity(x)

    def test_extra_transport_also_checked(self):
        x = fixture()
        x["captures"].append({"transport": "sse", "reply": reply(version="0.0.1")})
        self.assertFalse(audit_identity(x)["ok"])

    def test_no_capture_values_echoed(self):
        x = fixture()
        x["captures"][0]["reply"]["result"]["serverInfo"]["version"] = "synthetic-hidden-value"
        self.assertNotIn("synthetic-hidden-value", json.dumps(audit_identity(x)))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as path:
            f = Path(path) / "fixture.json"
            script = Path(__file__).with_name("mcp_identity_contract.py")
            for value, expected in ((fixture(), 0), ({"expected": {}, "captures": []}, 2)):
                f.write_text(json.dumps(value), encoding="utf-8")
                self.assertEqual(subprocess.run([sys.executable, str(script), str(f)], capture_output=True).returncode, expected)
            x = fixture()
            x["captures"].pop()
            f.write_text(json.dumps(x), encoding="utf-8")
            self.assertEqual(subprocess.run([sys.executable,str(script),str(f)],capture_output=True).returncode,1)


if __name__ == "__main__":
    unittest.main()
