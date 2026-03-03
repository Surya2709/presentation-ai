from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from db import DB_FILENAME, Database
from service import ApiError, ErrorCode, PresentationService


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class McpContext:
    token: str
    workspace_id: str


class McpToolRegistry:
    def __init__(
        self,
        db_path: str | None = None,
        *,
        valid_token: str = "dev-token",
        workspace_id: str = "ws_demo",
    ) -> None:
        base_dir = Path(__file__).resolve().parent
        self.db = Database(db_path or str(base_dir / DB_FILENAME))
        self.service = PresentationService(self.db, default_workspace_id=workspace_id)
        self.valid_token = valid_token
        self.workspace_id = workspace_id
        self.tools: dict[str, Callable[[dict[str, Any], McpContext], dict[str, Any]]] = {
            "createDeck": self.create_deck,
            "createSlide": self.create_slide,
            "upsertBlock": self.upsert_block,
            "upsertSvgBlock": self.upsert_svg_block,
            "setBlockAnimation": self.set_block_animation,
            "setDeckTheme": self.set_deck_theme,
            "publishDeck": self.publish_deck,
            "generateDeckFromWorkflow": self.generate_deck_from_workflow,
        }

    def _auth(self, token: str | None, requested_workspace_id: str | None = None) -> McpContext:
        if token != self.valid_token:
            raise ApiError(ErrorCode.UNAUTHORIZED, "Invalid MCP token", 401)
        workspace_id = requested_workspace_id or self.workspace_id
        if workspace_id != self.workspace_id:
            raise ApiError(ErrorCode.FORBIDDEN, "Token cannot access requested workspace", 403)
        return McpContext(token=token, workspace_id=workspace_id)

    def _idempotent(self, scope: str, key: str | None, payload: dict[str, Any], fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        result = self.db.idempotent(scope=scope, key=key, payload=payload, execute_fn=fn)
        return result.response

    def tool_catalog(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "createDeck",
                "version": "v1",
                "description": "Create a presentation deck.",
                "inputSchema": {
                    "type": "object",
                    "required": ["workspaceId", "title"],
                    "properties": {
                        "workspaceId": {"type": "string"},
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "templateId": {"type": "string"},
                        "themeId": {"type": "string"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "createSlide",
                "version": "v1",
                "description": "Create a slide under a deck.",
                "inputSchema": {
                    "type": "object",
                    "required": ["deckId"],
                    "properties": {
                        "deckId": {"type": "string"},
                        "layoutId": {"type": "string"},
                        "position": {"type": "integer"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "upsertBlock",
                "version": "v1",
                "description": "Create or update a generic block.",
                "inputSchema": {
                    "type": "object",
                    "required": ["slideId", "type", "content"],
                    "properties": {
                        "blockId": {"type": "string"},
                        "slideId": {"type": "string"},
                        "type": {"type": "string"},
                        "slot": {"type": "string"},
                        "position": {"type": "object"},
                        "content": {"type": "object"},
                        "style": {"type": "object"},
                        "animation": {"type": "object"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "upsertSvgBlock",
                "version": "v1",
                "description": "Create or update an SVG block with sanitization.",
                "inputSchema": {
                    "type": "object",
                    "required": ["slideId", "svg"],
                    "properties": {
                        "blockId": {"type": "string"},
                        "slideId": {"type": "string"},
                        "slot": {"type": "string"},
                        "svg": {"type": "string"},
                        "style": {"type": "object"},
                        "animation": {"type": "object"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "setBlockAnimation",
                "version": "v1",
                "description": "Apply animation preset to a block.",
                "inputSchema": {
                    "type": "object",
                    "required": ["blockId", "preset"],
                    "properties": {
                        "blockId": {"type": "string"},
                        "preset": {"type": "string"},
                        "trigger": {"type": "string"},
                        "durationMs": {"type": "integer"},
                        "delayMs": {"type": "integer"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "setDeckTheme",
                "version": "v1",
                "description": "Set theme on an existing deck.",
                "inputSchema": {
                    "type": "object",
                    "required": ["deckId", "themeId"],
                    "properties": {
                        "deckId": {"type": "string"},
                        "themeId": {"type": "string"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "publishDeck",
                "version": "v1",
                "description": "Publish a deck and return share token.",
                "inputSchema": {
                    "type": "object",
                    "required": ["deckId"],
                    "properties": {
                        "deckId": {"type": "string"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
            {
                "name": "generateDeckFromWorkflow",
                "version": "v1",
                "description": "Generate a deck from slot-based workflow JSON.",
                "inputSchema": {
                    "type": "object",
                    "required": ["workspaceId", "workflow"],
                    "properties": {
                        "workspaceId": {"type": "string"},
                        "workflow": {"type": "object"},
                        "publish": {"type": "boolean"},
                        "idempotencyKey": {"type": "string"},
                    },
                },
            },
        ]

    def call_tool(self, name: str, arguments: dict[str, Any], token: str | None = None) -> dict[str, Any]:
        fn = self.tools.get(name)
        if fn is None:
            raise ApiError(
                ErrorCode.NOT_FOUND,
                f"MCP tool '{name}' is not registered",
                404,
                {"availableTools": sorted(self.tools.keys())},
            )

        workspace_id = arguments.get("workspaceId") if isinstance(arguments, dict) else None
        ctx = self._auth(token, workspace_id)
        return fn(arguments, ctx)

    def create_deck(self, args: dict[str, Any], ctx: McpContext) -> dict[str, Any]:
        payload = {
            "workspaceId": ctx.workspace_id,
            "title": args.get("title"),
            "description": args.get("description"),
            "templateId": args.get("templateId"),
            "themeId": args.get("themeId"),
        }
        return self._idempotent(
            "mcp_create_deck",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.create_deck(payload, actor="mcp"),
        )

    def create_slide(self, args: dict[str, Any], _: McpContext) -> dict[str, Any]:
        deck_id = args.get("deckId")
        payload = {"layoutId": args.get("layoutId"), "position": args.get("position")}
        return self._idempotent(
            f"mcp_create_slide:{deck_id}",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.create_slide(deck_id, payload, actor="mcp"),
        )

    def upsert_block(self, args: dict[str, Any], _: McpContext) -> dict[str, Any]:
        block_id = args.get("blockId")
        payload = {
            "type": args.get("type"),
            "slot": args.get("slot"),
            "position": args.get("position"),
            "content": args.get("content"),
            "style": args.get("style"),
            "animation": args.get("animation"),
        }
        if block_id:
            return self.service.update_block(block_id, payload, actor="mcp")
        return self._idempotent(
            f"mcp_upsert_block:{args.get('slideId')}",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.add_block(args.get("slideId"), payload, actor="mcp"),
        )

    def upsert_svg_block(self, args: dict[str, Any], _: McpContext) -> dict[str, Any]:
        payload = {
            "type": "svg",
            "slot": args.get("slot"),
            "content": {"svg": args.get("svg")},
            "style": args.get("style"),
            "animation": args.get("animation"),
        }
        block_id = args.get("blockId")
        if block_id:
            return self.service.update_block(block_id, payload, actor="mcp")
        return self._idempotent(
            f"mcp_upsert_svg:{args.get('slideId')}",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.add_block(args.get("slideId"), payload, actor="mcp"),
        )

    def set_block_animation(self, args: dict[str, Any], _: McpContext) -> dict[str, Any]:
        payload = {
            "preset": args.get("preset"),
            "trigger": args.get("trigger", "on-enter"),
            "durationMs": args.get("durationMs", 500),
            "delayMs": args.get("delayMs", 0),
        }
        return self._idempotent(
            f"mcp_set_animation:{args.get('blockId')}",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.set_block_animation(args.get("blockId"), payload, actor="mcp"),
        )

    def set_deck_theme(self, args: dict[str, Any], _: McpContext) -> dict[str, Any]:
        payload = {"themeId": args.get("themeId")}
        return self._idempotent(
            f"mcp_set_theme:{args.get('deckId')}",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.set_deck_theme(args.get("deckId"), payload, actor="mcp"),
        )

    def publish_deck(self, args: dict[str, Any], _: McpContext) -> dict[str, Any]:
        deck_id = args.get("deckId")
        return self._idempotent(
            f"mcp_publish_deck:{deck_id}",
            args.get("idempotencyKey"),
            {"deckId": deck_id},
            lambda: self.service.publish_deck(deck_id, actor="mcp"),
        )

    def generate_deck_from_workflow(self, args: dict[str, Any], ctx: McpContext) -> dict[str, Any]:
        payload = {
            "workspaceId": ctx.workspace_id,
            "workflow": args.get("workflow"),
            "publish": bool(args.get("publish", False)),
        }
        return self._idempotent(
            "mcp_generate_workflow",
            args.get("idempotencyKey"),
            payload,
            lambda: self.service.generate_deck_from_workflow(payload, actor="mcp"),
        )


def envelope(success: bool, data: Any = None, error: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "success": success,
        "data": data if success else None,
        "error": None if success else error,
        "meta": {
            "timestamp": utc_now(),
            "requestId": f"mcp_{datetime.now(timezone.utc).timestamp()}",
        },
    }


def serialize_result(result: dict[str, Any]) -> str:
    return json.dumps(result, separators=(",", ":"))
