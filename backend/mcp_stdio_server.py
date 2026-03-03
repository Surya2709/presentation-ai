from __future__ import annotations

import json
import os
import sys
from typing import Any

from mcp_tools import McpToolRegistry, envelope
from service import ApiError, ErrorCode


def response_ok(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def response_err(req_id: Any, code: int, message: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {
            "code": code,
            "message": message,
            "data": data or {},
        },
    }


def handle_request(registry: McpToolRegistry, req: dict[str, Any]) -> dict[str, Any]:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "initialize":
        return response_ok(
            req_id,
            {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "presentation-mcp", "version": "1.0.0"},
                "capabilities": {"tools": {}},
            },
        )

    if method == "tools/list":
        tools = registry.tool_catalog()
        return response_ok(req_id, {"tools": tools})

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        token = params.get("token") or os.getenv("PRESENTATION_API_TOKEN", "dev-token")
        try:
            output = registry.call_tool(name, arguments, token=token)
            wrapped = envelope(True, data=output)
            return response_ok(
                req_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(wrapped),
                        }
                    ]
                },
            )
        except ApiError as err:
            wrapped = envelope(
                False,
                error={
                    "code": err.code,
                    "message": err.message,
                    "details": err.details or {},
                },
            )
            return response_ok(
                req_id,
                {
                    "isError": True,
                    "content": [{"type": "text", "text": json.dumps(wrapped)}],
                },
            )

    return response_err(req_id, -32601, f"Method not found: {method}")


def main() -> int:
    registry = McpToolRegistry(
        db_path=os.getenv("PRESENTATION_DB_PATH"),
        valid_token=os.getenv("PRESENTATION_API_TOKEN", "dev-token"),
        workspace_id=os.getenv("DEFAULT_WORKSPACE_ID", "ws_demo"),
    )
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                raise ValueError("Request must be a JSON object")
            resp = handle_request(registry, req)
        except json.JSONDecodeError:
            resp = response_err(None, -32700, "Parse error")
        except Exception as err:  # noqa: BLE001
            resp = response_err(
                None,
                -32000,
                "Internal server error",
                {"code": ErrorCode.INTERNAL_SERVER_ERROR, "message": str(err)},
            )

        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
