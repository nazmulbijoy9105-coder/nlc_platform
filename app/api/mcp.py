"""Read-only Model Context Protocol endpoint for NLC.

Implements the MCP Streamable HTTP JSON-RPC surface without introducing a
second legal-rules engine. All requests use the existing JWT/user dependency.
Only the existing public legal-rule catalogue is exposed in this first slice.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
from typing import Any

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rules import _rule_to_response
from app.api.auth import limiter
from app.core.config import get_settings
from app.core.dependencies import get_catalog_db, get_current_user
from app.core.security import decode_token
from app.models.enums import RuleType
from app.models.user import User
from slowapi.util import get_remote_address
from app.services.rules_service import RulesService

logger = structlog.get_logger(__name__)
router = APIRouter()
SUPPORTED_PROTOCOL_VERSIONS = {"2025-06-18", "2025-11-25"}
DEFAULT_PROTOCOL_VERSION = "2025-11-25"
MAX_RULE_LIMIT = 100
MAX_MCP_REQUEST_BODY_BYTES = 1_048_576

TOOLS = [
    {
        "name": "nlc.list_rules",
        "description": (
            "List NLC legal-rule catalogue metadata. Catalogue membership, "
            "activation or a stored citation does not establish legal correctness, "
            "company-specific applicability or approval for statutory scoring."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "is_active": {"type": "boolean", "description": "Optional active-state filter."},
                "rule_type": {"type": "string", "enum": [item.value for item in RuleType]},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_RULE_LIMIT},
                "cursor": {"type": "string", "maxLength": 1024},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "nlc.get_rule",
        "description": (
            "Retrieve one exact rule by its current runtime rule ID. Returns stored "
            "metadata and review status, not a legal opinion or verification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "rule_id": {"type": "string", "minLength": 1, "maxLength": 80},
            },
            "required": ["rule_id"],
            "additionalProperties": False,
        },
    },
]


def _rpc_error(
    request_id: Any,
    code: int,
    message: str,
    protocol_version: str | None = None,
    *,
    http_status: int = 200,
) -> JSONResponse:
    headers = {"Cache-Control": "no-store"}
    if (
        isinstance(protocol_version, str)
        and protocol_version in SUPPORTED_PROTOCOL_VERSIONS
    ):
        headers["MCP-Protocol-Version"] = protocol_version
    return JSONResponse(
        status_code=http_status,
        content={
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": code, "message": message},
        },
        headers=headers,
    )


def _mcp_rate_limit_key(request: Request) -> str:
    """Key limits by verified access-token subject before FastAPI dependencies run."""
    authorization = request.headers.get("authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if separator and scheme.lower() == "bearer" and token.strip():
        payload = decode_token(token.strip(), expected_type="access")
        principal = payload.get("sub") if isinstance(payload, dict) else None
        if isinstance(principal, str) and principal:
            return f"mcp-user:{principal}"
    # Invalid/missing tokens are still bounded by a shared per-IP bucket.
    return f"mcp-ip:{get_remote_address(request)}"


def _cursor_signing_key() -> bytes:
    secret = get_settings().JWT_SECRET_KEY
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
        raise RuntimeError("MCP cursor signing requires a JWT secret of at least 32 bytes.")
    return secret.encode("utf-8")


def _rule_filter_digest(is_active: bool | None, rule_type: str | None, limit: int) -> str:
    canonical = json.dumps(
        {"is_active": is_active, "rule_type": rule_type, "limit": limit},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _encode_cursor(
    last_rule_id: str,
    snapshot: str,
    filters_digest: str,
) -> str:
    payload = json.dumps(
        {
            "version": 1,
            "last_rule_id": last_rule_id,
            "snapshot": snapshot,
            "filters_digest": filters_digest,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    encoded_payload = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(
        _cursor_signing_key(), encoded_payload.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{encoded_payload}.{signature}"


def _decode_cursor(cursor: str) -> dict[str, Any] | None:
    try:
        encoded_payload, signature = cursor.rsplit(".", 1)
        expected = hmac.new(
            _cursor_signing_key(), encoded_payload.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        padded = encoded_payload + "=" * (-len(encoded_payload) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (ValueError, UnicodeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(payload, dict)
        or payload.get("version") != 1
        or not isinstance(payload.get("last_rule_id"), str)
        or not payload["last_rule_id"]
        or not isinstance(payload.get("snapshot"), str)
        or not isinstance(payload.get("filters_digest"), str)
    ):
        return None
    return payload


def _rule_payload(rule: Any) -> dict[str, Any]:
    # Reuse the public REST serializer so MCP cannot bypass legal-data safeguards.
    payload = _rule_to_response(rule).model_dump(mode="json")
    payload["disclaimer"] = (
        "Stored catalogue metadata is not independent legal verification, "
        "company-specific applicability analysis, or authority to release a score."
    )
    return payload


def _tool_result(value: Any, *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, default=str)}],
        "isError": is_error,
    }


async def _call_tool(name: str, arguments: Any, db: AsyncSession) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        return _tool_result({"error": "Tool arguments must be a JSON object."}, is_error=True)

    service = RulesService(db)
    if name == "nlc.list_rules":
        allowed = {"is_active", "rule_type", "limit", "cursor"}
        if set(arguments) - allowed:
            return _tool_result({"error": "Unsupported argument."}, is_error=True)
        is_active = arguments.get("is_active")
        rule_type = arguments.get("rule_type")
        limit = arguments.get("limit", MAX_RULE_LIMIT)
        if is_active is not None and not isinstance(is_active, bool):
            return _tool_result({"error": "is_active must be boolean."}, is_error=True)
        if rule_type is not None and (
            not isinstance(rule_type, str) or rule_type not in {item.value for item in RuleType}
        ):
            return _tool_result({"error": "rule_type must be a supported catalogue rule type."}, is_error=True)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_RULE_LIMIT:
            return _tool_result({"error": f"limit must be an integer between 1 and {MAX_RULE_LIMIT}."}, is_error=True)
        cursor_value = arguments.get("cursor")
        cursor_data = None
        if cursor_value is not None:
            if not isinstance(cursor_value, str) or not cursor_value or len(cursor_value) > 1024:
                return _tool_result({"error": "cursor must be a non-empty opaque cursor string."}, is_error=True)
            cursor_data = _decode_cursor(cursor_value)
            if cursor_data is None:
                return _tool_result({"error": "Invalid pagination cursor. Restart the rule listing."}, is_error=True)
        filters_digest = _rule_filter_digest(is_active, rule_type, limit)
        if cursor_data is not None and cursor_data["filters_digest"] != filters_digest:
            return _tool_result(
                {"error": "Pagination cursor does not match these filters or page size."},
                is_error=True,
            )
        try:
            rules, total, has_more, snapshot = await service.get_page(
                is_active=is_active,
                rule_type=rule_type,
                limit=limit,
                after_rule_id=cursor_data["last_rule_id"] if cursor_data else None,
                expected_snapshot=cursor_data["snapshot"] if cursor_data else None,
            )
        except ValueError:
            return _tool_result(
                {"error": "The rule catalogue changed during pagination. Restart the rule listing."},
                is_error=True,
            )
        payload = [_rule_payload(rule) for rule in rules]
        next_cursor = _encode_cursor(rules[-1].rule_id, snapshot, filters_digest) if has_more and rules else None
        return _tool_result({
            "items": payload,
            "returned": len(payload),
            "total_matching": total,
            "truncated": has_more,
            "next_cursor": next_cursor,
        })

    if name == "nlc.get_rule":
        if set(arguments) != {"rule_id"}:
            return _tool_result({"error": "Exactly one rule_id argument is required."}, is_error=True)
        rule_id = arguments["rule_id"]
        if not isinstance(rule_id, str) or not rule_id.strip() or len(rule_id) > 80:
            return _tool_result({"error": "rule_id must be a non-empty string of at most 80 characters."}, is_error=True)
        rule = await service.get_by_rule_id(rule_id.strip())
        if rule is None:
            return _tool_result({"error": "Rule not found."}, is_error=True)
        return _tool_result(_rule_payload(rule))

    return _tool_result({"error": "Unknown tool."}, is_error=True)


@router.post("/mcp", include_in_schema=True, tags=["MCP"])
@limiter.limit("30/minute", key_func=_mcp_rate_limit_key)
async def mcp_streamable_http(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_catalog_db),
):
    """Handle stateless JSON-RPC MCP requests over Streamable HTTP."""
    # Enforce HTTP representation negotiation before attempting to parse
    # the body. A transport failure is an HTTP error, not a JSON-RPC response.
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        return JSONResponse(
            {"error": "Content-Type must be application/json."},
            status_code=415,
        )

    def accepts(media_type: str) -> bool:
        matches: list[tuple[int, float]] = []
        for item in request.headers.get("accept", "").split(","):
            parts = [part.strip() for part in item.split(";")]
            media = parts[0].lower()
            quality = 1.0
            for parameter in parts[1:]:
                if parameter.lower().startswith("q="):
                    try:
                        quality = float(parameter[2:])
                    except ValueError:
                        quality = 0.0
            if not 0.0 <= quality <= 1.0:
                quality = 0.0
            if media == media_type:
                matches.append((2, quality))
            elif media.endswith("/*") and media_type.startswith(media[:-1]):
                matches.append((1, quality))
            elif media == "*/*":
                matches.append((0, quality))
        if not matches:
            return False
        specificity = max(level for level, _ in matches)
        return max(q for level, q in matches if level == specificity) > 0.0

    if not (accepts("application/json") and accepts("text/event-stream")):
        return JSONResponse(
            {"error": "Accept must allow application/json and text/event-stream."},
            status_code=406,
        )

    protocol_version_header = request.headers.get("MCP-Protocol-Version")
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_MCP_REQUEST_BODY_BYTES:
                return JSONResponse({"error": "Request body is too large."}, status_code=413)
        except ValueError:
            return JSONResponse({"error": "Invalid Content-Length."}, status_code=400)

    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_MCP_REQUEST_BODY_BYTES:
                return JSONResponse({"error": "Request body is too large."}, status_code=413)
            body.extend(chunk)
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _rpc_error(
            None, -32700, "Parse error.", protocol_version_header, http_status=400
        )

    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return _rpc_error(
            None, -32600, "Invalid Request.", protocol_version_header, http_status=400
        )
    if "id" in payload and payload["id"] is not None and (
        isinstance(payload["id"], bool)
        or not isinstance(payload["id"], (str, int, float))
        or (isinstance(payload["id"], float) and not math.isfinite(payload["id"]))
    ):
        return _rpc_error(None, -32600, "Invalid Request.", protocol_version_header, http_status=400)

    request_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params", {})
    if ("params" in payload and payload["params"] is None) or not isinstance(method, str) or not isinstance(params, dict):
        return _rpc_error(request_id, -32600, "Invalid Request.", protocol_version_header, http_status=400)
    if not method.startswith("notifications/") and (
        "id" not in payload or request_id is None
    ):
        return _rpc_error(None, -32600, "Request methods require a non-null JSON-RPC id.", protocol_version_header, http_status=400)

    if method.startswith("notifications/") and "id" in payload:
        return _rpc_error(
            request_id, -32600, "Notifications must not include a JSON-RPC id.",
            protocol_version_header, http_status=400,
        )

    if method != "initialize":
        protocol_version = protocol_version_header
        if protocol_version not in SUPPORTED_PROTOCOL_VERSIONS:
            return _rpc_error(
                request_id, -32600, "Missing or unsupported MCP-Protocol-Version.",
                protocol_version_header, http_status=400,
            )

    # MCP notifications have no JSON-RPC id and must not receive a response body.
    if method.startswith("notifications/") and "id" not in payload:
        return Response(status_code=202, headers={
            "Cache-Control": "no-store",
            "MCP-Protocol-Version": request.headers["MCP-Protocol-Version"],
        })

    if method == "initialize":
        requested = params.get("protocolVersion")
        capabilities = params.get("capabilities")
        client_info = params.get("clientInfo")
        if (
            not isinstance(requested, str)
            or not isinstance(capabilities, dict)
            or not isinstance(client_info, dict)
            or not isinstance(client_info.get("name"), str)
            or not client_info.get("name")
            or not isinstance(client_info.get("version"), str)
            or not client_info.get("version")
        ):
            return _rpc_error(request_id, -32602, "Invalid initialize parameters.", http_status=400)
        negotiated = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
        result = {
            "protocolVersion": negotiated,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "nlc-legal-engineering", "version": "0.1.0"},
            "instructions": (
                "Read-only NLC legal-rule catalogue access. Do not treat catalogue "
                "metadata as legal verification, applicability or score-release approval."
            ),
        }
        return JSONResponse(
            {"jsonrpc": "2.0", "id": request_id, "result": result},
            headers={"MCP-Protocol-Version": negotiated, "Cache-Control": "no-store"},
        )

    if method == "ping":
        return JSONResponse(
            {"jsonrpc": "2.0", "id": request_id, "result": {}},
            headers={
                "Cache-Control": "no-store",
                "MCP-Protocol-Version": request.headers["MCP-Protocol-Version"],
            },
        )

    if method == "tools/list":
        return JSONResponse(
            {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}},
            headers={
                "Cache-Control": "no-store",
                "MCP-Protocol-Version": request.headers["MCP-Protocol-Version"],
            },
        )

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(name, str):
            return _rpc_error(
                request_id, -32602, "Tool name is required.",
                request.headers.get("MCP-Protocol-Version"),
            )
        try:
            result = await _call_tool(name, arguments, db)
        except Exception as exc:
            await db.rollback()
            logger.error(
                "mcp_tool_failed",
                tool=name,
                user_id=str(getattr(current_user, "id", "unknown")),
                request_id=getattr(request.state, "request_id", None),
                error_type=type(exc).__name__,
            )
            result = _tool_result(
                {"error": "Tool execution failed. Contact NLC support with the request ID."},
                is_error=True,
            )
        logger.info(
            "mcp_tool_called",
            tool=name,
            user_id=str(getattr(current_user, "id", "unknown")),
            request_id=getattr(request.state, "request_id", None),
            outcome="error" if result.get("isError") else "success",
        )
        return JSONResponse(
            {"jsonrpc": "2.0", "id": request_id, "result": result},
            headers={
                "Cache-Control": "no-store",
                "MCP-Protocol-Version": request.headers["MCP-Protocol-Version"],
            },
        )

    if method.startswith("notifications/"):
        return Response(status_code=202, headers={
            "Cache-Control": "no-store",
            "MCP-Protocol-Version": request.headers["MCP-Protocol-Version"],
        })

    return _rpc_error(
        request_id, -32601, "Method not found.",
        request.headers.get("MCP-Protocol-Version"),
    )


@router.get("/mcp", include_in_schema=False)
async def mcp_get_not_supported(
    _: User = Depends(get_current_user),
):
    # This stateless server does not provide server-initiated event streams.
    return Response(status_code=405, headers={"Allow": "POST"})
