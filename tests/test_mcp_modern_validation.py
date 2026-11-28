"""Regression tests for malformed stateless MCP request shapes."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from chimster import mcp_modern as modern


def request(method, **params):
    return {"jsonrpc": "2.0", "id": 7, "method": method,
            "params": {"_meta": {
                modern.PREFIX + "protocolVersion": modern.VERSION,
                modern.PREFIX + "clientCapabilities": {},
            }, **params}}


class ModernValidationTests(unittest.TestCase):
    def setUp(self):
        self.bridge = SimpleNamespace(
            registry={"project_status": ({"name": "project_status"}, None),
                      "production_apply": ({"name": "production_apply"}, None)},
            transport="stdio", project=None, call=Mock(return_value={"content": []}),
            read_resource=Mock(return_value={"contents": []}),
        )

    def test_invalid_envelopes(self):
        for msg in (None, [], 3, "request", {"id": []},
                    request([]), request({}), request(None)):
            with self.subTest(msg=msg):
                self.assertEqual(modern.dispatch(self.bridge, msg)["error"]["code"], -32600)
        self.assertFalse(modern.modern_request([]))
        self.assertIsNone(modern.dispatch(self.bridge, {"id": []})["id"])

    def test_bad_tool_arguments_do_not_reach_bridge(self):
        for params in ({"name": []}, {"name": None},
                       {"name": "project_status", "arguments": []},
                       {"name": "project_status", "arguments": None}):
            with self.subTest(params=params):
                reply = modern.dispatch(self.bridge, request("tools/call", **params))
                self.assertEqual(reply["error"]["code"], -32602)
        self.bridge.call.assert_not_called()

    def test_invalid_and_private_resources_do_not_reach_bridge(self):
        for uri in (None, "", [], {}, "chimster://editor/context"):
            with self.subTest(uri=uri):
                reply = modern.dispatch(self.bridge, request("resources/read", uri=uri))
                self.assertEqual(reply["error"]["code"], -32602)
        self.bridge.read_resource.assert_not_called()

    def test_valid_read_and_forbidden_write(self):
        reply = modern.dispatch(self.bridge, request("tools/call", name="project_status"))
        self.assertEqual(reply["result"]["resultType"], "complete")
        self.bridge.call.assert_called_once_with({"name": "project_status"})
        self.bridge.call.reset_mock()
        reply = modern.dispatch(self.bridge, request("tools/call", name="production_apply"))
        self.assertEqual(reply["error"]["code"], -32602)
        self.bridge.call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
