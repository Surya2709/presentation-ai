from __future__ import annotations

import json
from pathlib import Path

from mcp_tools import McpToolRegistry


def main() -> int:
    db_path = str(Path(__file__).with_name("presentation_cms.db"))
    registry = McpToolRegistry(
        db_path=db_path,
        valid_token="dev-token",
        workspace_id="ws_demo",
    )

    workflow = {
        "deckMeta": {
            "title": "Intraday Trading Playbook",
            "audience": "Retail trader",
            "tone": "Practical and risk-first",
        },
        "templateId": "tpl_trading_01",
        "slides": [
            {
                "layout": "title-and-content",
                "slots": {
                    "title": "Intraday Trading Playbook",
                    "body": "A structured framework for high-probability setups and disciplined execution.",
                },
            },
            {
                "layout": "title-and-3-cards",
                "motion": {"preset": "stagger-cards", "trigger": "on-enter", "durationMs": 900},
                "slots": {
                    "title": "Market Open Checklist",
                    "card_1": {"title": "Bias", "description": "Identify trend/mean-reversion context from pre-market range."},
                    "card_2": {"title": "Levels", "description": "Mark VWAP, previous day high/low, opening range, key pivots."},
                    "card_3": {"title": "Risk", "description": "Set max daily loss and max risk per trade before entry."},
                },
            },
            {
                "layout": "title-and-content",
                "slots": {
                    "title": "Entry Rules",
                    "body": "Trade only A-grade setups: breakout-retest, pullback to VWAP, or range rejection with confirmation.",
                },
            },
            {
                "layout": "title-and-content",
                "slots": {
                    "title": "Risk Management",
                    "body": "Use fixed-R sizing, hard stop-loss, partials at 1R, trail remainder with structure.",
                },
            },
            {
                "layout": "title-and-content",
                "slots": {
                    "title": "Post-Trade Review",
                    "body": "Journal setup quality, execution, emotional discipline, and adherence to rules.",
                },
            },
        ],
        "rules": {"maxSlides": 12, "svgPolicy": "sanitized-only"},
    }

    generated = registry.call_tool(
        "generateDeckFromWorkflow",
        {
            "workspaceId": "ws_demo",
            "workflow": workflow,
            "publish": True,
            "idempotencyKey": "intraday-workflow-v1",
        },
        token="dev-token",
    )
    print("generateDeckFromWorkflow:\n", json.dumps(generated, indent=2))

    themed = registry.call_tool(
        "setDeckTheme",
        {
            "deckId": generated["deckId"],
            "themeId": "theme_market_dark",
            "idempotencyKey": "intraday-theme-v1",
        },
        token="dev-token",
    )
    print("setDeckTheme (deck status snapshot):\n", json.dumps({
        "deckId": themed["id"],
        "themeId": themed["themeId"],
        "status": themed["status"],
        "shareToken": themed["shareToken"],
    }, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
