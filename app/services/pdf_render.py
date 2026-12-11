"""Sandboxed Chromium HTML-to-PDF rendering shared by NLC document services.

All browser requests are intercepted. Only files directly inside the bundled
app/static/brand directory are served through the synthetic nlc-assets.invalid
origin; file://, data:, HTTP(S), metadata endpoints and every other origin are
aborted. JavaScript, service workers and downloads are disabled.
"""
from __future__ import annotations

import asyncio
import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

ASSET_DIR = (Path(__file__).resolve().parent.parent / "static" / "brand").resolve()
ASSET_ORIGIN = "https://nlc-assets.invalid"


def esc(value: Any) -> str:
    """HTML-escape any value. None becomes '', Enums are rendered by .value."""
    import html

    if value is None:
        return ""
    return html.escape(str(getattr(value, "value", value)), quote=True)


def safe_filename_part(value: Any, fallback: str = "company") -> str:
    """Reduce a user-supplied string to characters that are safe in a filename."""
    import re

    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value or "")).strip("._-")
    return cleaned[:60] or fallback


def asset_uri(name: str) -> str | None:
    """Return a synthetic origin URL for a bundled brand asset only."""
    path = (ASSET_DIR / name).resolve()
    if path.parent != ASSET_DIR or not path.is_file():
        return None
    return f"{ASSET_ORIGIN}/{quote(path.name)}"


def make_safe_route_handler():
    """Create a Playwright route callback that serves bundled brand assets only.

    The browser never receives a filesystem path. A URL is fulfilled from the
    exact, allowlisted asset directory; all external, local-file, data and
    malformed requests are aborted before network or filesystem access.
    """
    def handle(route) -> None:
        try:
            parts = urlsplit(route.request.url)
            if (
                parts.scheme != "https"
                or parts.netloc != "nlc-assets.invalid"
                or parts.query
                or parts.fragment
            ):
                route.abort()
                return
            name = unquote(parts.path.lstrip("/"))
            if not name or "/" in name or "\\" in name or name in {".", ".."}:
                route.abort()
                return
            path = (ASSET_DIR / name).resolve()
            if path.parent != ASSET_DIR or not path.is_file():
                route.abort()
                return
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            route.fulfill(
                status=200,
                content_type=content_type,
                body=path.read_bytes(),
                headers={"X-Content-Type-Options": "nosniff"},
            )
        except Exception:
            # A malformed resource must not fail open or trigger a browser
            # fallback to the network.
            route.abort()

    return handle


def _sync_playwright():
    from playwright.sync_api import sync_playwright

    return sync_playwright()


def _apply_resource_csp(html_content: str) -> str:
    """Add a restrictive CSP so even non-interceptable file URLs cannot load."""
    import re

    meta = (
        '<meta http-equiv="Content-Security-Policy" content="'
        "default-src 'none'; "
        "img-src https://nlc-assets.invalid; "
        "style-src 'unsafe-inline'; "
        "font-src 'none'; script-src 'none'; object-src 'none'; "
        "base-uri 'none'; form-action 'none'; frame-src 'none'; "
        "connect-src 'none'; media-src 'none'; worker-src 'none'"
        '">'
    )
    head = re.search(r"<head\\b[^>]*>", html_content, flags=re.IGNORECASE)
    if head:
        return html_content[:head.end()] + meta + html_content[head.end():]
    html = re.search(r"<html\\b[^>]*>", html_content, flags=re.IGNORECASE)
    if html:
        return (
            html_content[:html.end()]
            + "<head>" + meta + "</head>"
            + html_content[html.end():]
        )
    return "<!doctype html><html><head>" + meta + "</head><body>" + html_content + "</body></html>"


def render_html_to_pdf(html_content: str) -> bytes:
    """Render HTML to a tagged A4 PDF using a request-isolated Chromium page."""
    if not isinstance(html_content, str):
        raise TypeError("PDF HTML content must be a string")
    if not html_content.strip():
        raise ValueError("PDF HTML content cannot be empty")
    secured_html = _apply_resource_csp(html_content)

    with _sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            args=["--disable-dev-shm-usage"],
        )
        try:
            context = browser.new_context(
                java_script_enabled=False,
                service_workers="block",
                accept_downloads=False,
                ignore_https_errors=False,
            )
            try:
                context.route("**/*", make_safe_route_handler())
                page = context.new_page()
                page.set_default_timeout(30_000)
                page.set_default_navigation_timeout(30_000)
                page.set_content(secured_html, wait_until="load", timeout=30_000)
                page.emulate_media(media="print")
                pdf = page.pdf(
                    format="A4",
                    print_background=True,
                    prefer_css_page_size=True,
                    tagged=True,
                )
                if not isinstance(pdf, bytes) or not pdf.startswith(b"%PDF"):
                    raise RuntimeError("Chromium returned an invalid PDF payload")
                return pdf
            finally:
                context.close()
        finally:
            browser.close()


async def render_html_to_pdf_async(html_content: str) -> bytes:
    """Run the CPU-bound Chromium render in a worker thread."""
    return await asyncio.to_thread(render_html_to_pdf, html_content)
