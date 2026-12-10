"""Chromium-backed HTML-to-PDF rendering for NLC.

All tenant values must be HTML-escaped by their template builders. The browser
runs with a restrictive Content-Security-Policy and an abort-all request route;
only trusted, bundled brand assets are embedded as data URIs. This prevents
HTML/CSS from reaching the network or reading local files during PDF creation.
"""
from __future__ import annotations

import asyncio
import base64
import html
import mimetypes
import re
from pathlib import Path
from typing import Any

ASSET_DIR = (Path(__file__).resolve().parent.parent / "static" / "brand").resolve()

# This remains false until the required Bangla-font, pagination and fidelity
# parity suite has passed on the production image and its evidence is reviewed.
PDF_RENDERER_PARITY_VERIFIED = False

_RENDER_TIMEOUT_MS = 30_000
_RENDER_CSP = (
    "<meta http-equiv=\"Content-Security-Policy\" "
    "content=\"default-src 'none'; img-src data:; font-src data:; "
    "style-src 'unsafe-inline' data:; script-src 'none'; connect-src 'none'; "
    "frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'\">"
)


def esc(value: Any) -> str:
    """HTML-escape any value. None becomes empty; Enums render by .value."""
    if value is None:
        return ""
    return html.escape(str(getattr(value, "value", value)), quote=True)


def safe_filename_part(value: Any, fallback: str = "company") -> str:
    """Reduce a user-supplied string to characters safe in a filename."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value or "")).strip("._-")
    return cleaned[:60] or fallback


def asset_uri(name: str) -> str | None:
    """Return a data URI for a single trusted asset directly inside ASSET_DIR."""
    if not name or Path(name).name != name or name in {".", ".."}:
        return None
    path = (ASSET_DIR / name).resolve()
    if path.parent != ASSET_DIR or not path.is_file():
        return None
    mime_type, _ = mimetypes.guess_type(path.name)
    if mime_type not in {"image/svg+xml", "image/png", "image/jpeg", "image/webp"}:
        return None
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def require_pdf_renderer_parity() -> None:
    """Fail closed until the renderer's release-parity evidence is accepted."""
    if not PDF_RENDERER_PARITY_VERIFIED:
        raise RuntimeError(
            "PDF generation is disabled until Chromium Bangla-font, pagination, "
            "and document-fidelity parity tests are verified."
        )


def _inject_render_csp(html_content: str) -> str:
    """Apply a restrictive CSP before any template-controlled resources load."""
    match = re.search(r"<head(?:\s[^>]*)?>", html_content, flags=re.IGNORECASE)
    if match:
        return html_content[: match.end()] + _RENDER_CSP + html_content[match.end() :]
    return _RENDER_CSP + html_content


def render_html_to_pdf(html_content: str) -> bytes:
    """Render HTML to an A4 PDF with Chromium; external/local resources are blocked."""
    from playwright.sync_api import sync_playwright

    safe_html = _inject_render_csp(str(html_content))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            args=["--disable-dev-shm-usage"],
        )
        try:
            context = browser.new_context(
                accept_downloads=False,
                color_scheme="light",
                reduced_motion="reduce",
                service_workers="block",
            )
            try:
                page = context.new_page()
                # CSP is the primary control; the route is a second, independent
                # boundary against network and file requests initiated by markup.
                page.route("**/*", lambda route: route.abort())
                page.set_content(
                    safe_html,
                    wait_until="domcontentloaded",
                    timeout=_RENDER_TIMEOUT_MS,
                )
                page.emulate_media(media="print")
                page.evaluate(
                    "() => document.fonts.ready.then(() => true)",
                    timeout=_RENDER_TIMEOUT_MS,
                )
                pdf = page.pdf(
                    format="A4",
                    prefer_css_page_size=True,
                    print_background=True,
                    tagged=True,
                    outline=True,
                )
                if not isinstance(pdf, bytes) or not pdf.startswith(b"%PDF"):
                    raise RuntimeError("Chromium returned an invalid PDF payload")
                return pdf
            finally:
                context.close()
        finally:
            browser.close()


async def render_html_to_pdf_async(html_content: str) -> bytes:
    """Run Chromium rendering off the event loop."""
    return await asyncio.to_thread(render_html_to_pdf, html_content)
