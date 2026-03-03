from __future__ import annotations

import json
import os
import queue
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, Response, g, jsonify, request, stream_with_context

from db import DB_FILENAME, Database, IdempotencyConflictError
from mcp_tools import McpToolRegistry, envelope as mcp_envelope
from service import ApiError, ErrorCode, PresentationService


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_envelope(
    *,
    success: bool,
    data: Any = None,
    error: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "success": success,
        "data": data if success else None,
        "error": None if success else (error or {"code": ErrorCode.INTERNAL_SERVER_ERROR, "message": "Unknown error", "details": {}}),
        "meta": {
            "timestamp": utc_now(),
            "requestId": getattr(g, "request_id", "req_unknown"),
        },
    }


def create_app(db_path: str | None = None) -> Flask:
    base_dir = Path(__file__).resolve().parent
    database = Database(db_path or str(base_dir / DB_FILENAME))
    service = PresentationService(database)

    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    app.config["SERVICE"] = service
    app.config["DATABASE"] = database
    app.config["API_TOKEN"] = os.getenv("PRESENTATION_API_TOKEN", "dev-token")
    app.config["DEFAULT_WORKSPACE_ID"] = os.getenv("DEFAULT_WORKSPACE_ID", "ws_demo")
    app.config["MCP_REGISTRY"] = McpToolRegistry(
        db_path=db_path or str(base_dir / DB_FILENAME),
        valid_token=app.config["API_TOKEN"],
        workspace_id=app.config["DEFAULT_WORKSPACE_ID"],
    )
    app.config["MCP_SESSIONS"] = {}
    app.config["MCP_LOCK"] = threading.Lock()

    @app.before_request
    def assign_request_id() -> None:
        g.request_id = f"req_{uuid.uuid4().hex[:10]}"

    @app.after_request
    def add_cors_headers(resp):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, Idempotency-Key"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
        return resp

    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        payload = make_envelope(
            success=False,
            error={
                "code": err.code,
                "message": err.message,
                "details": err.details or {},
            },
        )
        return jsonify(payload), err.status

    @app.errorhandler(IdempotencyConflictError)
    def handle_idempotency_error(err: IdempotencyConflictError):
        payload = make_envelope(
            success=False,
            error={
                "code": ErrorCode.CONFLICT,
                "message": str(err),
                "details": {},
            },
        )
        return jsonify(payload), 409

    @app.errorhandler(Exception)
    def handle_generic_error(err: Exception):
        payload = make_envelope(
            success=False,
            error={
                "code": ErrorCode.INTERNAL_SERVER_ERROR,
                "message": "An unexpected error occurred",
                "details": {},
            },
        )
        return jsonify(payload), 500

    @app.route("/api/v1/health", methods=["GET"])
    def health_check():
        return jsonify(make_envelope(success=True, data={"status": "ok"}))

    def parse_json() -> dict[str, Any]:
        payload = request.get_json(silent=True)
        if payload is None:
            return {}
        if not isinstance(payload, dict):
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Request body must be a JSON object", 400)
        return payload

    def auth_context(write: bool = False) -> dict[str, Any]:
        public_paths = ["/api/v1/health", "/api/v1/share/"]
        if any(request.path.startswith(p) for p in public_paths):
            return {"actor": "public", "workspaceIds": [app.config["DEFAULT_WORKSPACE_ID"]]}

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise ApiError(ErrorCode.UNAUTHORIZED, "Missing Bearer token", 401)

        token = auth_header.replace("Bearer ", "", 1).strip()
        expected = app.config["API_TOKEN"]
        if token != expected:
            raise ApiError(ErrorCode.UNAUTHORIZED, "Invalid token", 401)

        scope = request.headers.get("X-Tool-Scope", "write")
        if write and scope not in {"write", "admin"}:
            raise ApiError(ErrorCode.FORBIDDEN, "Token does not have write scope", 403)

        return {
            "actor": f"token:{token[:4]}***",
            "workspaceIds": [app.config["DEFAULT_WORKSPACE_ID"]],
        }

    def idempotency_key(payload: dict[str, Any]) -> str | None:
        key = request.headers.get("Idempotency-Key")
        if key:
            return key
        body_key = payload.get("idempotencyKey")
        return body_key if isinstance(body_key, str) else None

    @app.route("/api/v1/decks", methods=["GET"])
    def list_decks():
        ctx = auth_context(write=False)
        workspace_id = request.args.get("workspaceId", app.config["DEFAULT_WORKSPACE_ID"])
        if workspace_id not in ctx["workspaceIds"]:
            raise ApiError(ErrorCode.FORBIDDEN, "Workspace access denied", 403)
        limit = int(request.args.get("limit", "20"))
        offset = int(request.args.get("offset", "0"))
        data = service.list_decks(workspace_id, limit=limit, offset=offset)
        return jsonify(make_envelope(success=True, data=data))

    @app.route("/api/v1/decks", methods=["POST"])
    def create_deck():
        ctx = auth_context(write=True)
        payload = parse_json()
        workspace_id = payload.get("workspaceId", app.config["DEFAULT_WORKSPACE_ID"])
        if workspace_id not in ctx["workspaceIds"]:
            raise ApiError(ErrorCode.FORBIDDEN, "Workspace access denied", 403)

        result = database.idempotent(
            scope="create_deck",
            key=idempotency_key(payload),
            payload=payload,
            execute_fn=lambda: service.create_deck(payload, actor=ctx["actor"]),
        )
        return jsonify(make_envelope(success=True, data=result.response)), 201

    @app.route("/api/v1/decks/<deck_id>", methods=["GET"])
    def get_deck(deck_id: str):
        auth_context(write=False)
        deck = service.get_deck(deck_id)
        return jsonify(make_envelope(success=True, data=deck))

    @app.route("/api/v1/decks/<deck_id>", methods=["PATCH"])
    def update_deck(deck_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        deck = service.update_deck(deck_id, payload, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=deck))

    @app.route("/api/v1/decks/<deck_id>/publish", methods=["POST"])
    def publish_deck(deck_id: str):
        ctx = auth_context(write=True)
        output = service.publish_deck(deck_id, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=output))

    @app.route("/api/v1/decks/<deck_id>/slides", methods=["POST"])
    def create_slide(deck_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        result = database.idempotent(
            scope=f"create_slide:{deck_id}",
            key=idempotency_key(payload),
            payload=payload,
            execute_fn=lambda: service.create_slide(deck_id, payload, actor=ctx["actor"]),
        )
        return jsonify(make_envelope(success=True, data=result.response)), 201

    @app.route("/api/v1/slides/<slide_id>", methods=["PATCH"])
    def update_slide(slide_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        slide = service.update_slide(slide_id, payload, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=slide))

    @app.route("/api/v1/slides/<slide_id>", methods=["DELETE"])
    def delete_slide(slide_id: str):
        ctx = auth_context(write=True)
        output = service.delete_slide(slide_id, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=output))

    @app.route("/api/v1/slides/<slide_id>/blocks", methods=["POST"])
    def create_block(slide_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        result = database.idempotent(
            scope=f"create_block:{slide_id}",
            key=idempotency_key(payload),
            payload=payload,
            execute_fn=lambda: service.add_block(slide_id, payload, actor=ctx["actor"]),
        )
        return jsonify(make_envelope(success=True, data=result.response)), 201

    @app.route("/api/v1/blocks/<block_id>", methods=["PATCH"])
    def update_block(block_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        block = service.update_block(block_id, payload, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=block))

    @app.route("/api/v1/blocks/<block_id>", methods=["DELETE"])
    def delete_block(block_id: str):
        ctx = auth_context(write=True)
        output = service.delete_block(block_id, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=output))

    @app.route("/api/v1/blocks/<block_id>/animation", methods=["PATCH"])
    def set_block_animation(block_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        block = service.set_block_animation(block_id, payload, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=block))

    @app.route("/api/v1/decks/<deck_id>/apply-template", methods=["POST"])
    def apply_template(deck_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        deck = service.update_deck(deck_id, {"templateId": payload.get("templateId")}, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=deck))

    @app.route("/api/v1/decks/<deck_id>/present/sessions", methods=["POST"])
    def create_present_session(deck_id: str):
        ctx = auth_context(write=True)
        state = service.create_presentation_session(deck_id, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=state)), 201

    @app.route("/api/v1/decks/<deck_id>/present/state", methods=["GET"])
    def get_present_state(deck_id: str):
        auth_context(write=False)
        state = service.get_presentation_state(deck_id, request.args.get("sessionId"))
        return jsonify(make_envelope(success=True, data=state))

    @app.route("/api/v1/decks/<deck_id>/present/state", methods=["PATCH"])
    def patch_present_state(deck_id: str):
        ctx = auth_context(write=True)
        payload = parse_json()
        state = service.update_presentation_state(deck_id, payload, actor=ctx["actor"])
        return jsonify(make_envelope(success=True, data=state))

    @app.route("/api/v1/workflow-runs", methods=["POST"])
    def create_workflow_run():
        ctx = auth_context(write=True)
        payload = parse_json()
        result = database.idempotent(
            scope="workflow_run",
            key=idempotency_key(payload),
            payload=payload,
            execute_fn=lambda: service.generate_deck_from_workflow(payload, actor=ctx["actor"]),
        )
        return jsonify(make_envelope(success=True, data=result.response)), 201

    @app.route("/api/v1/share/<share_token>", methods=["GET"])
    def get_shared_deck(share_token: str):
        deck = service.get_shared_deck(share_token)
        return jsonify(make_envelope(success=True, data=deck))

    @app.route("/api/v1/audit/log-count", methods=["GET"])
    def get_audit_log_count():
        auth_context(write=False)
        return jsonify(make_envelope(success=True, data={"count": service.get_audit_log_count()}))

    @app.route("/api/v1/options", methods=["OPTIONS"])
    def preflight():
        return jsonify(make_envelope(success=True, data={"ok": True}))

    # Legacy MCP HTTP+SSE endpoints for clients that ask for MCP Server URL.
    # GET /sse opens server->client stream. POST /messages sends client->server JSON-RPC.
    def _mcp_response_ok(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _mcp_response_err(req_id: Any, code: int, message: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message, "data": data or {}},
        }

    def _mcp_handle_jsonrpc(req_obj: dict[str, Any]) -> dict[str, Any]:
        req_id = req_obj.get("id")
        method = req_obj.get("method")
        params = req_obj.get("params") or {}
        registry: McpToolRegistry = app.config["MCP_REGISTRY"]
        token = (
            params.get("token")
            or request.headers.get("X-MCP-Token")
            or request.headers.get("Authorization", "").replace("Bearer ", "")
            or app.config["API_TOKEN"]
        )

        if method == "initialize":
            return _mcp_response_ok(
                req_id,
                {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "presentation-mcp", "version": "1.0.0"},
                    "capabilities": {"tools": {}},
                },
            )
        if method == "tools/list":
            return _mcp_response_ok(req_id, {"tools": registry.tool_catalog()})
        if method == "tools/call":
            try:
                output = registry.call_tool(params.get("name"), params.get("arguments") or {}, token=token)
                wrapped = mcp_envelope(True, data=output)
                return _mcp_response_ok(req_id, {"content": [{"type": "text", "text": json.dumps(wrapped)}]})
            except ApiError as err:
                wrapped = mcp_envelope(
                    False,
                    error={"code": err.code, "message": err.message, "details": err.details or {}},
                )
                return _mcp_response_ok(
                    req_id,
                    {"isError": True, "content": [{"type": "text", "text": json.dumps(wrapped)}]},
                )

        return _mcp_response_err(req_id, -32601, f"Method not found: {method}")

    @app.route("/sse", methods=["GET"])
    def mcp_sse():
        host_url = request.host_url.rstrip("/")
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        q: queue.Queue[str] = queue.Queue()

        with app.config["MCP_LOCK"]:
            app.config["MCP_SESSIONS"][session_id] = q

        endpoint_payload = json.dumps({"uri": f"{host_url}/messages?session_id={session_id}"})

        @stream_with_context
        def generate():
            try:
                yield f"event: endpoint\\ndata: {endpoint_payload}\\n\\n"
                # Keep stream open and deliver queued JSON-RPC responses.
                while True:
                    try:
                        msg = q.get(timeout=15)
                        yield f"event: message\\ndata: {msg}\\n\\n"
                    except queue.Empty:
                        # SSE keepalive comment
                        yield ": keepalive\\n\\n"
            finally:
                with app.config["MCP_LOCK"]:
                    app.config["MCP_SESSIONS"].pop(session_id, None)

        return Response(generate(), mimetype="text/event-stream")

    @app.route("/messages", methods=["POST"])
    def mcp_messages():
        session_id = request.args.get("session_id")
        if not session_id:
            return jsonify(_mcp_response_err(None, -32600, "Missing session_id")), 400

        with app.config["MCP_LOCK"]:
            q = app.config["MCP_SESSIONS"].get(session_id)
        if q is None:
            return jsonify(_mcp_response_err(None, -32001, "Unknown or expired session_id")), 404

        req_obj = request.get_json(silent=True)
        if not isinstance(req_obj, dict):
            return jsonify(_mcp_response_err(None, -32700, "Parse error")), 400

        try:
            resp_obj = _mcp_handle_jsonrpc(req_obj)
        except Exception as err:  # noqa: BLE001
            resp_obj = _mcp_response_err(
                req_obj.get("id"),
                -32000,
                "Internal server error",
                {"code": ErrorCode.INTERNAL_SERVER_ERROR, "message": str(err)},
            )

        q.put(json.dumps(resp_obj))
        return ("", 202)

    return app


if __name__ == "__main__":
    host = os.getenv("BACKEND_HOST", "127.0.0.1")
    port = int(os.getenv("BACKEND_PORT", "8000"))
    app = create_app()
    app.run(host=host, port=port, debug=False)
