"""Client tests that exercise request construction without a live server."""

from __future__ import annotations

import unittest

from dflocal.client import DataFormulatorClient, DataFormulatorError, Event


class ClientTest(unittest.TestCase):
    def test_workspace_header(self) -> None:
        c = DataFormulatorClient("http://127.0.0.1:5567/", workspace="ws1")
        self.assertEqual(c.base_url, "http://127.0.0.1:5567")
        self.assertEqual(c._headers()["X-Workspace-Id"], "ws1")
        self.assertNotIn("X-Workspace-Id", DataFormulatorClient("http://x")._headers())

    def test_requires_workspace_before_upload(self) -> None:
        c = DataFormulatorClient("http://127.0.0.1:5567")
        with self.assertRaises(DataFormulatorError):
            c.upload_csv("/nonexistent.csv")

    def test_event_accessors(self) -> None:
        ev = Event(type="tool_start", payload={"type": "tool_start", "tool": "visualize"})
        self.assertEqual(ev["tool"], "visualize")
        self.assertEqual(ev.get("missing", "fallback"), "fallback")

    def test_ask_rejects_unknown_table(self) -> None:
        c = DataFormulatorClient("http://127.0.0.1:5567", workspace="ws1")
        c.list_tables = lambda: []  # type: ignore[assignment]
        with self.assertRaises(DataFormulatorError):
            list(c.ask("q", "sales", "global-x-y"))


if __name__ == "__main__":
    unittest.main()
