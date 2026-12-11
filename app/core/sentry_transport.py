"""Minimal privacy-safe Sentry envelope transport using system CA trust.

This replaces sentry-sdk's Certifi dependency. It sends exception type and
request correlation metadata only; exception messages, locals, headers, cookies,
tokens and request bodies are deliberately excluded.
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
from typing import Any

from app.core.http_transport import create_http_session
from app.core.sentry import sentry_before_send

logger = logging.getLogger(__name__)
_TIMEOUT_SECONDS = 1.0


def parse_sentry_dsn(dsn: str) -> tuple[str, str, str]:
    """Return (envelope endpoint, public DSN, public key); reject unsafe DSNs."""
    if not isinstance(dsn, str) or not dsn.strip():
        raise ValueError("Sentry DSN is empty")
    try:
        parts = urlsplit(dsn.strip())
        hostname = parts.hostname
        port = parts.port
    except ValueError as exc:
        raise ValueError("Sentry DSN is malformed") from exc

    if (
        parts.scheme.lower() != "https"
        or not hostname
        or not parts.username
        or parts.password
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Sentry DSN must be an HTTPS URL with a public key and project")

    segments = [segment for segment in parts.path.split("/") if segment]
    if not segments or any(segment in {".", ".."} for segment in segments):
        raise ValueError("Sentry DSN must include a project identifier")
    project_id = segments[-1]
    prefix = "/" + "/".join(segments[:-1]) if len(segments) > 1 else ""
    host = hostname if port is None else f"{hostname}:{port}"
    endpoint_path = f"{prefix}/api/{project_id}/envelope/"
    endpoint = urlunsplit(("https", host, endpoint_path, "", ""))
    public_dsn = urlunsplit(("https", f"{parts.username}@{host}", parts.path, "", ""))
    return endpoint, public_dsn, parts.username


async def capture_exception(
    exc: BaseException,
    *,
    request_id: str | None = None,
    method: str | None = None,
    path: str | None = None,
) -> bool:
    """Send a bounded, redacted exception event. Never raises into API handling."""
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return False

    try:
        endpoint, public_dsn, public_key = parse_sentry_dsn(dsn)
        event_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        event: dict[str, Any] = {
            "event_id": event_id,
            "timestamp": now.timestamp(),
            "platform": "python",
            "level": "error",
            "logger": "nlc.api",
            "environment": os.environ.get("ENVIRONMENT", "production"),
            "message": "Unhandled server exception (details withheld)",
            "exception": {
                "values": [
                    {
                        "type": type(exc).__name__,
                        "value": "Unhandled server exception (details withheld)",
                    }
                ]
            },
            "extra": {
                "request_id": request_id,
                "method": method,
                "path": path,
            },
        }
        filtered = sentry_before_send(event, {})
        if filtered is None:
            return False

        envelope_header = {
            "event_id": event_id,
            "sent_at": now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "dsn": public_dsn,
            "sdk": {"name": "nlc-aiohttp", "version": "1.0.0"},
        }
        body = (
            json.dumps(envelope_header, separators=(",", ":"))
            + "\n"
            + json.dumps({"type": "event"}, separators=(",", ":"))
            + "\n"
            + json.dumps(filtered, separators=(",", ":"), ensure_ascii=False)
            + "\n"
        )
        headers = {
            "Content-Type": "application/x-sentry-envelope",
            "X-Sentry-Auth": (
                "Sentry sentry_version=7, sentry_client=nlc-aiohttp/1.0.0, "
                f"sentry_key={public_key}"
            ),
        }
        async with create_http_session(_TIMEOUT_SECONDS) as session:
            async with session.post(
                endpoint,
                data=body.encode("utf-8"),
                headers=headers,
                allow_redirects=False,
            ) as response:
                if 200 <= response.status < 300:
                    return True
                logger.warning(
                    "sentry_event_delivery_rejected",
                    extra={"status_code": response.status},
                )
                return False
    except Exception as error:
        # Do not log DSN, response body, exception message or request payload.
        logger.warning(
            "sentry_event_delivery_failed",
            extra={"error_type": type(error).__name__},
        )
        return False
