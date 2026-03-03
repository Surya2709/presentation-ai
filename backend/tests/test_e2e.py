from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from mcp_tools import McpToolRegistry  # noqa: E402


class PresentationCmsE2ETest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmpdir = tempfile.TemporaryDirectory(prefix="presentation-cms-test-")
        cls.db_path = str(Path(cls.tmpdir.name) / "test.db")
        cls.app = create_app(db_path=cls.db_path)
        cls.client = cls.app.test_client()
        cls.auth_headers = {
            "Authorization": "Bearer dev-token",
            "Content-Type": "application/json",
        }

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmpdir.cleanup()

    def api(self, method: str, path: str, payload: dict | None = None, headers: dict | None = None):
        hdrs = dict(self.auth_headers)
        if headers:
            hdrs.update(headers)
        resp = self.client.open(
            path,
            method=method,
            data=json.dumps(payload or {}),
            headers=hdrs,
        )
        body = resp.get_json()
        self.assertIsNotNone(body)
        return resp.status_code, body

    def test_01_human_creates_deck_flow(self):
        status, body = self.api("POST", "/api/v1/decks", {"workspaceId": "ws_demo", "title": "Human Flow Deck"})
        self.assertEqual(status, 201)
        deck_id = body["data"]["id"]

        status, body = self.api("POST", f"/api/v1/decks/{deck_id}/slides", {"layoutId": "title-and-content"})
        self.assertEqual(status, 201)
        slide_id = body["data"]["id"]

        status, body = self.api(
            "POST",
            f"/api/v1/slides/{slide_id}/blocks",
            {"type": "title", "content": {"text": "Intraday Setup"}},
        )
        self.assertEqual(status, 201)

        status, body = self.api("POST", f"/api/v1/decks/{deck_id}/publish", {})
        self.assertEqual(status, 200)
        share = body["data"]["shareToken"]

        share_resp = self.client.get(f"/api/v1/share/{share}")
        share_body = share_resp.get_json()
        self.assertEqual(share_resp.status_code, 200)
        self.assertTrue(share_body["success"])

    def test_02_ai_generates_deck_via_mcp(self):
        registry = McpToolRegistry(
            db_path=self.db_path,
            valid_token="dev-token",
            workspace_id="ws_demo",
        )
        workflow = {
            "deckMeta": {"title": "Intraday Trading", "audience": "Beginners"},
            "slides": [
                {
                    "layout": "title-and-content",
                    "slots": {
                        "title": "Intraday Trading Fundamentals",
                        "body": "Trade with predefined risk, stop, and target.",
                    },
                }
            ],
        }
        output = registry.call_tool(
            "generateDeckFromWorkflow",
            {
                "workspaceId": "ws_demo",
                "workflow": workflow,
                "publish": True,
                "idempotencyKey": "mcp-e2e-workflow-1",
            },
            token="dev-token",
        )
        self.assertTrue(output["shareToken"])

        deck_id = output["deckId"]
        status, body = self.api("GET", f"/api/v1/decks/{deck_id}")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(body["data"]["slides"]), 1)

    def test_03_present_flow(self):
        _, body = self.api("POST", "/api/v1/decks", {"workspaceId": "ws_demo", "title": "Present Deck"})
        deck_id = body["data"]["id"]
        self.api("POST", f"/api/v1/decks/{deck_id}/slides", {"layoutId": "title-and-content"})
        self.api("POST", f"/api/v1/decks/{deck_id}/slides", {"layoutId": "title-and-content"})

        status, body = self.api("POST", f"/api/v1/decks/{deck_id}/present/sessions", {})
        self.assertEqual(status, 201)
        session_id = body["data"]["sessionId"]

        status, body = self.api(
            "PATCH",
            f"/api/v1/decks/{deck_id}/present/state",
            {"sessionId": session_id, "action": "next"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["currentSlideIndex"], 1)

    def test_04_edit_and_republish(self):
        _, body = self.api("POST", "/api/v1/decks", {"workspaceId": "ws_demo", "title": "Republish Deck"})
        deck_id = body["data"]["id"]

        _, first_publish = self.api("POST", f"/api/v1/decks/{deck_id}/publish", {})
        share_1 = first_publish["data"]["shareToken"]

        _, updated = self.api("PATCH", f"/api/v1/decks/{deck_id}", {"title": "Republish Deck Updated"})
        self.assertEqual(updated["data"]["title"], "Republish Deck Updated")

        _, second_publish = self.api("POST", f"/api/v1/decks/{deck_id}/publish", {})
        share_2 = second_publish["data"]["shareToken"]
        self.assertEqual(share_1, share_2)

        status, log_body = self.api("GET", "/api/v1/audit/log-count")
        self.assertEqual(status, 200)
        self.assertGreater(log_body["data"]["count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
