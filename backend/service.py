from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from typing import Any

from db import Database, parse_json_field, row_to_dict, utc_now


class ErrorCode:
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INVALID_INPUT = "INVALID_INPUT"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    INVALID_LAYOUT = "INVALID_LAYOUT"
    SVG_SANITIZATION_FAILED = "SVG_SANITIZATION_FAILED"
    INVALID_ANIMATION_PRESET = "INVALID_ANIMATION_PRESET"
    WORKSPACE_NOT_FOUND = "WORKSPACE_NOT_FOUND"
    DECK_NOT_FOUND = "DECK_NOT_FOUND"
    SLIDE_NOT_FOUND = "SLIDE_NOT_FOUND"
    BLOCK_NOT_FOUND = "BLOCK_NOT_FOUND"


ALLOWED_BLOCK_TYPES = {"title", "text", "image", "svg", "card", "columns", "cta"}
ALLOWED_ANIMATION_PRESETS = {"fade", "slide", "scale", "sequence", "stagger-cards"}
ALLOWED_ANIMATION_TRIGGERS = {"on-enter", "on-click", "manual"}
MAX_TITLE_LENGTH = 500
MAX_DESCRIPTION_LENGTH = 1000
MAX_SVG_LENGTH = 100_000


@dataclass
class ApiError(Exception):
    code: str
    message: str
    status: int = 400
    details: dict[str, Any] | None = None


class PresentationService:
    def __init__(self, db: Database, default_workspace_id: str = "ws_demo") -> None:
        self.db = db
        self.default_workspace_id = default_workspace_id
        self.db.ensure_workspace(default_workspace_id, "Demo Workspace")

    def _new_id(self, prefix: str) -> str:
        return f"{prefix}_{uuid.uuid4().hex[:12]}"

    def _require_workspace(self, workspace_id: str) -> None:
        workspace = self.db.query_one("SELECT id FROM workspaces WHERE id = ?", (workspace_id,))
        if workspace is None:
            raise ApiError(
                ErrorCode.WORKSPACE_NOT_FOUND,
                f"Workspace '{workspace_id}' not found",
                status=404,
            )

    def _get_deck_row_or_error(self, deck_id: str):
        row = self.db.query_one("SELECT * FROM decks WHERE id = ?", (deck_id,))
        if row is None:
            raise ApiError(ErrorCode.DECK_NOT_FOUND, f"Deck '{deck_id}' not found", status=404)
        return row

    def _get_slide_row_or_error(self, slide_id: str):
        row = self.db.query_one("SELECT * FROM slides WHERE id = ?", (slide_id,))
        if row is None:
            raise ApiError(ErrorCode.SLIDE_NOT_FOUND, f"Slide '{slide_id}' not found", status=404)
        return row

    def _get_block_row_or_error(self, block_id: str):
        row = self.db.query_one("SELECT * FROM blocks WHERE id = ?", (block_id,))
        if row is None:
            raise ApiError(ErrorCode.BLOCK_NOT_FOUND, f"Block '{block_id}' not found", status=404)
        return row

    def _serialize_block(self, row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "slideId": row["slide_id"],
            "type": row["type"],
            "slot": row["slot"],
            "position": parse_json_field(row["position_json"]) or {},
            "content": parse_json_field(row["content_json"]) or {},
            "style": parse_json_field(row["style_json"]) or {},
            "animation": parse_json_field(row["animation_json"]),
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
        }

    def _serialize_slide(self, row, include_blocks: bool = True) -> dict[str, Any]:
        slide = {
            "id": row["id"],
            "deckId": row["deck_id"],
            "position": row["position"],
            "layoutId": row["layout_id"],
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
            "blocks": [],
        }
        if include_blocks:
            blocks = self.db.query_all(
                "SELECT * FROM blocks WHERE slide_id = ? ORDER BY created_at ASC",
                (row["id"],),
            )
            slide["blocks"] = [self._serialize_block(b) for b in blocks]
        return slide

    def _serialize_deck(self, row, include_children: bool = True) -> dict[str, Any]:
        deck = {
            "id": row["id"],
            "workspaceId": row["workspace_id"],
            "title": row["title"],
            "description": row["description"],
            "status": row["status"],
            "themeId": row["theme_id"],
            "templateId": row["template_id"],
            "shareToken": row["share_token"],
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
            "slides": [],
        }
        if include_children:
            slides = self.db.query_all(
                "SELECT * FROM slides WHERE deck_id = ? ORDER BY position ASC",
                (row["id"],),
            )
            deck["slides"] = [self._serialize_slide(s, include_blocks=True) for s in slides]
        return deck

    def _validate_title(self, title: Any) -> str:
        if not isinstance(title, str) or not title.strip():
            raise ApiError(ErrorCode.VALIDATION_ERROR, "title is required", 400)
        title = title.strip()
        if len(title) > MAX_TITLE_LENGTH:
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                f"title exceeds max length {MAX_TITLE_LENGTH}",
                400,
            )
        return title

    def _validate_description(self, description: Any) -> str | None:
        if description is None:
            return None
        if not isinstance(description, str):
            raise ApiError(ErrorCode.VALIDATION_ERROR, "description must be a string", 400)
        if len(description) > MAX_DESCRIPTION_LENGTH:
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                f"description exceeds max length {MAX_DESCRIPTION_LENGTH}",
                400,
            )
        return description

    def _sanitize_svg(self, svg_text: Any) -> str:
        if not isinstance(svg_text, str) or not svg_text.strip():
            raise ApiError(ErrorCode.SVG_SANITIZATION_FAILED, "SVG content must be a non-empty string", 400)
        if len(svg_text) > MAX_SVG_LENGTH:
            raise ApiError(
                ErrorCode.SVG_SANITIZATION_FAILED,
                f"SVG exceeds max length {MAX_SVG_LENGTH}",
                400,
            )

        cleaned = re.sub(r"<script[\\s\\S]*?</script>", "", svg_text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\\son[a-zA-Z]+\\s*=\\s*\"[^\"]*\"", "", cleaned)
        cleaned = re.sub(r"\\son[a-zA-Z]+\\s*=\\s*'[^']*'", "", cleaned)
        cleaned = re.sub(r"javascript:", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"xlink:href=\"https?://[^\"]*\"", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"href=\"https?://[^\"]*\"", "", cleaned, flags=re.IGNORECASE)

        lowered = cleaned.lower()
        if "<script" in lowered or "javascript:" in lowered:
            raise ApiError(
                ErrorCode.SVG_SANITIZATION_FAILED,
                "SVG still contains unsafe content after sanitization",
                400,
            )
        return cleaned

    def _validate_animation(self, animation: Any) -> dict[str, Any] | None:
        if animation is None:
            return None
        if not isinstance(animation, dict):
            raise ApiError(
                ErrorCode.INVALID_ANIMATION_PRESET,
                "animation must be an object",
                400,
            )

        preset = animation.get("preset", "fade")
        trigger = animation.get("trigger", "on-enter")
        duration_ms = int(animation.get("durationMs", 500))
        delay_ms = int(animation.get("delayMs", 0))

        if preset not in ALLOWED_ANIMATION_PRESETS:
            raise ApiError(
                ErrorCode.INVALID_ANIMATION_PRESET,
                f"Unsupported animation preset '{preset}'",
                400,
                {
                    "supportedPresets": sorted(ALLOWED_ANIMATION_PRESETS),
                    "suggestion": "Use one of the supported presets and retry.",
                },
            )
        if trigger not in ALLOWED_ANIMATION_TRIGGERS:
            raise ApiError(
                ErrorCode.INVALID_ANIMATION_PRESET,
                f"Unsupported animation trigger '{trigger}'",
                400,
                {"supportedTriggers": sorted(ALLOWED_ANIMATION_TRIGGERS)},
            )
        if duration_ms < 0 or delay_ms < 0:
            raise ApiError(
                ErrorCode.INVALID_ANIMATION_PRESET,
                "Animation duration/delay must be non-negative",
                400,
            )

        return {
            "preset": preset,
            "trigger": trigger,
            "durationMs": duration_ms,
            "delayMs": delay_ms,
        }

    def log_action(self, actor: str, action: str, entity_id: str | None, payload: dict[str, Any] | None) -> None:
        self.db.execute(
            """
            INSERT INTO audit_logs(id, actor, action, entity_id, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                self._new_id("log"),
                actor,
                action,
                entity_id,
                json.dumps(payload or {}),
                utc_now(),
            ),
        )

    def list_decks(self, workspace_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        self._require_workspace(workspace_id)
        safe_limit = max(1, min(100, int(limit)))
        safe_offset = max(0, int(offset))

        total_row = self.db.query_one(
            "SELECT COUNT(*) AS total FROM decks WHERE workspace_id = ?",
            (workspace_id,),
        )
        rows = self.db.query_all(
            """
            SELECT * FROM decks
            WHERE workspace_id = ?
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (workspace_id, safe_limit, safe_offset),
        )
        items = [self._serialize_deck(r, include_children=False) for r in rows]
        total = int(total_row["total"]) if total_row else 0
        return {
            "items": items,
            "pagination": {
                "total": total,
                "limit": safe_limit,
                "offset": safe_offset,
                "hasMore": safe_offset + safe_limit < total,
            },
        }

    def create_deck(self, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        workspace_id = payload.get("workspaceId") or self.default_workspace_id
        self._require_workspace(workspace_id)
        title = self._validate_title(payload.get("title"))
        description = self._validate_description(payload.get("description"))
        ts = utc_now()
        deck_id = self._new_id("deck")

        self.db.execute(
            """
            INSERT INTO decks(
                id, workspace_id, title, description, status, theme_id, template_id,
                share_token, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'draft', ?, ?, NULL, ?, ?)
            """,
            (
                deck_id,
                workspace_id,
                title,
                description,
                payload.get("themeId"),
                payload.get("templateId"),
                ts,
                ts,
            ),
        )
        self.log_action(actor, "deck_created", deck_id, {"workspaceId": workspace_id})
        return self.get_deck(deck_id)

    def get_deck(self, deck_id: str) -> dict[str, Any]:
        row = self._get_deck_row_or_error(deck_id)
        return self._serialize_deck(row, include_children=True)

    def update_deck(self, deck_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        deck = self._get_deck_row_or_error(deck_id)
        title = deck["title"]
        description = deck["description"]
        theme_id = deck["theme_id"]
        template_id = deck["template_id"]

        if "title" in payload:
            title = self._validate_title(payload["title"])
        if "description" in payload:
            description = self._validate_description(payload["description"])
        if "themeId" in payload:
            theme_id = payload["themeId"]
        if "templateId" in payload:
            template_id = payload["templateId"]

        self.db.execute(
            """
            UPDATE decks
            SET title = ?, description = ?, theme_id = ?, template_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (title, description, theme_id, template_id, utc_now(), deck_id),
        )
        self.log_action(actor, "deck_updated", deck_id, payload)
        return self.get_deck(deck_id)

    def publish_deck(self, deck_id: str, actor: str = "api") -> dict[str, Any]:
        deck = self._get_deck_row_or_error(deck_id)
        share_token = deck["share_token"] or self._new_id("share")
        self.db.execute(
            "UPDATE decks SET status = 'published', share_token = ?, updated_at = ? WHERE id = ?",
            (share_token, utc_now(), deck_id),
        )
        self.log_action(actor, "deck_published", deck_id, {"shareToken": share_token})
        row = self._get_deck_row_or_error(deck_id)
        return {
            "deckId": deck_id,
            "status": row["status"],
            "shareToken": share_token,
        }

    def get_shared_deck(self, share_token: str) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM decks WHERE share_token = ?", (share_token,))
        if row is None:
            raise ApiError(ErrorCode.DECK_NOT_FOUND, "Shared deck not found", status=404)
        return self._serialize_deck(row, include_children=True)

    def create_slide(self, deck_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        self._get_deck_row_or_error(deck_id)
        layout_id = payload.get("layoutId", "title-and-content")
        slide_id = self._new_id("sld")
        ts = utc_now()

        def txn(conn):
            if payload.get("position") is None:
                max_row = conn.execute(
                    "SELECT COALESCE(MAX(position), 0) AS max_pos FROM slides WHERE deck_id = ?",
                    (deck_id,),
                ).fetchone()
                position = int(max_row["max_pos"]) + 1
            else:
                position = max(1, int(payload["position"]))
                conn.execute(
                    "UPDATE slides SET position = position + 1 WHERE deck_id = ? AND position >= ?",
                    (deck_id, position),
                )

            conn.execute(
                """
                INSERT INTO slides(id, deck_id, position, layout_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (slide_id, deck_id, position, layout_id, ts, ts),
            )

        self.db.transact(txn)
        self.db.execute("UPDATE decks SET updated_at = ? WHERE id = ?", (utc_now(), deck_id))
        self.log_action(actor, "slide_created", slide_id, {"deckId": deck_id})
        row = self._get_slide_row_or_error(slide_id)
        return self._serialize_slide(row, include_blocks=True)

    def update_slide(self, slide_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        slide = self._get_slide_row_or_error(slide_id)
        deck_id = slide["deck_id"]
        old_position = int(slide["position"])
        new_position = payload.get("position")
        new_layout = payload.get("layoutId", slide["layout_id"])

        def txn(conn):
            if new_position is not None:
                target = max(1, int(new_position))
                if target != old_position:
                    conn.execute("UPDATE slides SET position = -1 WHERE id = ?", (slide_id,))
                    if target < old_position:
                        conn.execute(
                            """
                            UPDATE slides
                            SET position = position + 1
                            WHERE deck_id = ? AND position >= ? AND position < ?
                            """,
                            (deck_id, target, old_position),
                        )
                    else:
                        conn.execute(
                            """
                            UPDATE slides
                            SET position = position - 1
                            WHERE deck_id = ? AND position <= ? AND position > ?
                            """,
                            (deck_id, target, old_position),
                        )
                    conn.execute("UPDATE slides SET position = ? WHERE id = ?", (target, slide_id))

            conn.execute(
                "UPDATE slides SET layout_id = ?, updated_at = ? WHERE id = ?",
                (new_layout, utc_now(), slide_id),
            )

        self.db.transact(txn)
        self.db.execute("UPDATE decks SET updated_at = ? WHERE id = ?", (utc_now(), deck_id))
        self.log_action(actor, "slide_updated", slide_id, payload)
        row = self._get_slide_row_or_error(slide_id)
        return self._serialize_slide(row, include_blocks=True)

    def delete_slide(self, slide_id: str, actor: str = "api") -> dict[str, Any]:
        slide = self._get_slide_row_or_error(slide_id)
        deck_id = slide["deck_id"]
        position = int(slide["position"])

        def txn(conn):
            conn.execute("DELETE FROM slides WHERE id = ?", (slide_id,))
            conn.execute(
                "UPDATE slides SET position = position - 1 WHERE deck_id = ? AND position > ?",
                (deck_id, position),
            )

        self.db.transact(txn)
        self.db.execute("UPDATE decks SET updated_at = ? WHERE id = ?", (utc_now(), deck_id))
        self.log_action(actor, "slide_deleted", slide_id, {"deckId": deck_id})
        return {"deleted": True, "slideId": slide_id}

    def add_block(self, slide_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        self._get_slide_row_or_error(slide_id)
        block_type = payload.get("type")
        if block_type not in ALLOWED_BLOCK_TYPES:
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                f"Unsupported block type '{block_type}'",
                400,
                {"supportedBlockTypes": sorted(ALLOWED_BLOCK_TYPES)},
            )

        content = payload.get("content") or {}
        if not isinstance(content, dict):
            raise ApiError(ErrorCode.VALIDATION_ERROR, "content must be an object", 400)

        if block_type == "svg":
            raw_svg = content.get("svg")
            content["svg"] = self._sanitize_svg(raw_svg)

        animation = self._validate_animation(payload.get("animation"))

        block_id = self._new_id("blk")
        ts = utc_now()
        self.db.execute(
            """
            INSERT INTO blocks(
                id, slide_id, type, slot, position_json, content_json, style_json,
                animation_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                block_id,
                slide_id,
                block_type,
                payload.get("slot"),
                json.dumps(payload.get("position") or {}),
                json.dumps(content),
                json.dumps(payload.get("style") or {}),
                json.dumps(animation) if animation else None,
                ts,
                ts,
            ),
        )
        self.log_action(actor, "block_created", block_id, {"slideId": slide_id, "type": block_type})
        row = self._get_block_row_or_error(block_id)
        return self._serialize_block(row)

    def update_block(self, block_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        block = self._get_block_row_or_error(block_id)
        block_type = payload.get("type", block["type"])
        if block_type not in ALLOWED_BLOCK_TYPES:
            raise ApiError(ErrorCode.VALIDATION_ERROR, f"Unsupported block type '{block_type}'", 400)

        content = payload.get("content")
        if content is None:
            content = parse_json_field(block["content_json"]) or {}
        if not isinstance(content, dict):
            raise ApiError(ErrorCode.VALIDATION_ERROR, "content must be an object", 400)

        if block_type == "svg":
            content["svg"] = self._sanitize_svg(content.get("svg"))

        style = payload.get("style")
        if style is None:
            style = parse_json_field(block["style_json"]) or {}

        if "animation" in payload:
            animation = self._validate_animation(payload.get("animation"))
        else:
            animation = parse_json_field(block["animation_json"])

        self.db.execute(
            """
            UPDATE blocks
            SET type = ?, slot = ?, position_json = ?, content_json = ?, style_json = ?,
                animation_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                block_type,
                payload.get("slot", block["slot"]),
                json.dumps(payload.get("position", parse_json_field(block["position_json"]) or {})),
                json.dumps(content),
                json.dumps(style),
                json.dumps(animation) if animation else None,
                utc_now(),
                block_id,
            ),
        )
        self.log_action(actor, "block_updated", block_id, payload)
        row = self._get_block_row_or_error(block_id)
        return self._serialize_block(row)

    def set_block_animation(self, block_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        animation = self._validate_animation(payload)
        return self.update_block(block_id, {"animation": animation}, actor=actor)

    def delete_block(self, block_id: str, actor: str = "api") -> dict[str, Any]:
        self._get_block_row_or_error(block_id)
        self.db.execute("DELETE FROM blocks WHERE id = ?", (block_id,))
        self.log_action(actor, "block_deleted", block_id, None)
        return {"deleted": True, "blockId": block_id}

    def set_deck_theme(self, deck_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        theme_id = payload.get("themeId")
        if not isinstance(theme_id, str) or not theme_id.strip():
            raise ApiError(ErrorCode.VALIDATION_ERROR, "themeId is required", 400)
        self._get_deck_row_or_error(deck_id)
        self.db.execute(
            "UPDATE decks SET theme_id = ?, updated_at = ? WHERE id = ?",
            (theme_id.strip(), utc_now(), deck_id),
        )
        self.log_action(actor, "deck_theme_set", deck_id, {"themeId": theme_id.strip()})
        return self.get_deck(deck_id)

    def create_presentation_session(self, deck_id: str, actor: str = "api") -> dict[str, Any]:
        self._get_deck_row_or_error(deck_id)
        session_id = self._new_id("prs")
        ts = utc_now()
        self.db.execute(
            """
            INSERT INTO presentation_sessions(id, deck_id, current_slide_index, mode, created_at, updated_at)
            VALUES (?, ?, 0, 'present', ?, ?)
            """,
            (session_id, deck_id, ts, ts),
        )
        self.log_action(actor, "presentation_started", deck_id, {"sessionId": session_id})
        return self.get_presentation_state(deck_id, session_id)

    def get_presentation_state(self, deck_id: str, session_id: str | None = None) -> dict[str, Any]:
        deck = self.get_deck(deck_id)
        session = None
        if session_id:
            session = self.db.query_one(
                "SELECT * FROM presentation_sessions WHERE id = ? AND deck_id = ?",
                (session_id, deck_id),
            )
        if session is None:
            session = self.db.query_one(
                "SELECT * FROM presentation_sessions WHERE deck_id = ? ORDER BY created_at DESC LIMIT 1",
                (deck_id,),
            )
        if session is None:
            return {
                "deckId": deck_id,
                "sessionId": None,
                "mode": "present",
                "currentSlideIndex": 0,
                "slideCount": len(deck["slides"]),
            }
        return {
            "deckId": deck_id,
            "sessionId": session["id"],
            "mode": session["mode"],
            "currentSlideIndex": session["current_slide_index"],
            "slideCount": len(deck["slides"]),
        }

    def update_presentation_state(self, deck_id: str, payload: dict[str, Any], actor: str = "api") -> dict[str, Any]:
        state = self.get_presentation_state(deck_id, payload.get("sessionId"))
        session_id = state.get("sessionId")
        if not session_id:
            created = self.create_presentation_session(deck_id, actor)
            session_id = created["sessionId"]
            state = created

        current = int(state["currentSlideIndex"])
        slide_count = int(state["slideCount"])
        mode = payload.get("mode", state["mode"])

        action = payload.get("action")
        if action == "next":
            current = min(max(0, slide_count - 1), current + 1)
        elif action == "prev":
            current = max(0, current - 1)

        if "currentSlideIndex" in payload:
            current = max(0, min(max(0, slide_count - 1), int(payload["currentSlideIndex"])))

        self.db.execute(
            "UPDATE presentation_sessions SET current_slide_index = ?, mode = ?, updated_at = ? WHERE id = ?",
            (current, mode, utc_now(), session_id),
        )
        self.log_action(actor, "presentation_state_updated", deck_id, payload)
        return self.get_presentation_state(deck_id, session_id)

    def generate_deck_from_workflow(self, payload: dict[str, Any], actor: str = "mcp") -> dict[str, Any]:
        workflow = payload.get("workflow")
        workspace_id = payload.get("workspaceId") or self.default_workspace_id
        if not isinstance(workflow, dict):
            raise ApiError(ErrorCode.VALIDATION_ERROR, "workflow must be an object", 400)

        deck_meta = workflow.get("deckMeta", {})
        title = deck_meta.get("title") or payload.get("title") or "Generated Presentation"

        deck = self.create_deck(
            {
                "workspaceId": workspace_id,
                "title": title,
                "description": deck_meta.get("audience"),
                "templateId": workflow.get("templateId"),
            },
            actor=actor,
        )
        deck_id = deck["id"]

        slides = workflow.get("slides") or []
        if not isinstance(slides, list):
            raise ApiError(ErrorCode.VALIDATION_ERROR, "workflow.slides must be an array", 400)

        for slide_spec in slides:
            if not isinstance(slide_spec, dict):
                continue
            slide = self.create_slide(
                deck_id,
                {
                    "layoutId": slide_spec.get("layout", "title-and-content"),
                },
                actor=actor,
            )
            motion = slide_spec.get("motion") if isinstance(slide_spec.get("motion"), dict) else None
            slots = slide_spec.get("slots") or {}
            if not isinstance(slots, dict):
                slots = {}

            for idx, (slot_key, slot_value) in enumerate(slots.items()):
                block_payload: dict[str, Any] = {
                    "slot": slot_key,
                    "position": {"x": idx % 3, "y": idx // 3, "w": 1, "h": 1},
                    "animation": motion,
                }
                if isinstance(slot_value, str):
                    block_payload["type"] = "title" if slot_key == "title" else "text"
                    block_payload["content"] = {"text": slot_value}
                elif isinstance(slot_value, dict) and "svg" in slot_value:
                    block_payload["type"] = "svg"
                    block_payload["content"] = {"svg": slot_value["svg"]}
                elif isinstance(slot_value, dict):
                    block_payload["type"] = "card"
                    block_payload["content"] = slot_value
                else:
                    block_payload["type"] = "text"
                    block_payload["content"] = {"text": str(slot_value)}
                self.add_block(slide["id"], block_payload, actor=actor)

        run_id = self._new_id("wfr")
        self.db.execute(
            """
            INSERT INTO workflow_runs(id, deck_id, workspace_id, input_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (run_id, deck_id, workspace_id, json.dumps(workflow), utc_now()),
        )

        if payload.get("publish", False):
            publish = self.publish_deck(deck_id, actor=actor)
            share_token = publish["shareToken"]
        else:
            share_token = None

        output = {
            "workflowRunId": run_id,
            "deckId": deck_id,
            "slideCount": len(slides),
            "shareToken": share_token,
        }
        self.log_action(actor, "workflow_generated_deck", deck_id, output)
        return output

    def get_audit_log_count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS count FROM audit_logs")
        return int(row["count"]) if row else 0
