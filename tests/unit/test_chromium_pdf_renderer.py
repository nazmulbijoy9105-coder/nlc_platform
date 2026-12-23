"""Release-blocking Chromium PDF parity tests.

These exercise the actual pinned headless Chromium binary in CI and the
production image. They intentionally fail if the browser, Bengali font,
pagination contract, or text fidelity regresses.
"""
from __future__ import annotations

import subprocess
from io import BytesIO

from pypdf import PdfReader

from app.services import pdf_render


def _reader(html: str) -> PdfReader:
    payload = pdf_render.render_html_to_pdf(html)
    assert payload.startswith(b"%PDF")
    return PdfReader(BytesIO(payload))


def _page_text(reader: PdfReader) -> list[str]:
    return [page.extract_text() or "" for page in reader.pages]


def _poppler_text(payload: bytes) -> str:
    """Use an independent Unicode-aware PDF text extractor for complex scripts."""
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
        handle.write(payload)
        handle.flush()
        result = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", handle.name, "-"],
            check=True,
            capture_output=True,
            text=True,
        )
    return result.stdout


def _normalise_text(value: str) -> str:
    return " ".join(value.split())


def _a4(page) -> None:
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)
    assert abs(width - 595.28) < 1.5
    assert abs(height - 841.89) < 1.5


def test_chromium_has_noto_sans_bengali_and_preserves_bangla_text():
    family = subprocess.run(
        ["fc-match", "-f", "%{family}", "Noto Sans Bengali"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert "Noto Sans Bengali" in family, f"Expected Noto Sans Bengali, got {family!r}"

    bangla = "বাংলাদেশ কোম্পানি আইন, ১৯৯৪"
    html = f"""<!doctype html>
        <html lang="bn"><head><meta charset="utf-8">
        <style>
          @page {{ size: A4; margin: 20mm; }}
          body {{ font-family: "Noto Sans Bengali", sans-serif; font-size: 14pt; }}
        </style></head><body><h1>{bangla}</h1>
        <p>কোম্পানির নাম: নিউম লেক্স কাউন্সেল লিমিটেড</p></body></html>"""
    payload = pdf_render.render_html_to_pdf(html)
    reader = PdfReader(BytesIO(payload))
    extracted = _poppler_text(payload)
    assert bangla in extracted
    assert "নিউম লেক্স কাউন্সেল লিমিটেড" in extracted
    assert len(reader.pages) == 1
    _a4(reader.pages[0])


def test_chromium_preserves_explicit_pagination_and_page_counters():
    reader = _reader(
        """<!doctype html><html><head><meta charset="utf-8"><style>
        @page {
          size: A4;
          margin: 18mm;
          @bottom-center { content: "Page " counter(page) " of " counter(pages); }
        }
        body { font-family: "Noto Sans Bengali", sans-serif; }
        .sheet { break-after: page; min-height: 240mm; }
        .sheet:last-child { break-after: auto; }
        </style></head><body>
        <section class="sheet"><h1>Page-One-Anchor</h1><p>প্রথম পৃষ্ঠা</p></section>
        <section class="sheet"><h1>Page-Two-Anchor</h1><p>দ্বিতীয় পৃষ্ঠা</p></section>
        <section class="sheet"><h1>Page-Three-Anchor</h1><p>তৃতীয় পৃষ্ঠা</p></section>
        </body></html>"""
    )
    assert len(reader.pages) == 3
    texts = [_normalise_text(value) for value in _page_text(reader)]
    for page in reader.pages:
        _a4(page)
    assert "Page-One-Anchor" in texts[0]
    assert "Page-Two-Anchor" in texts[1]
    assert "Page-Three-Anchor" in texts[2]
    assert "Page 1 of 3" in texts[0]
    assert "Page 2 of 3" in texts[1]
    assert "Page 3 of 3" in texts[2]


def test_chromium_repeats_table_headers_and_keeps_each_row_once():
    rows = "".join(
        f"<tr><td>ROW-{index:03d}</td><td>RULE-{index:03d}</td>"
        f"<td>বাংলা প্রমাণের অবস্থা {index}</td></tr>"
        for index in range(1, 91)
    )
    reader = _reader(
        f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
        <style>
          @page {{ size: A4; margin: 16mm; }}
          body {{ font-family: "Noto Sans Bengali", sans-serif; font-size: 10pt; }}
          table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
          thead {{ display: table-header-group; }}
          tr {{ break-inside: avoid; }}
          th, td {{ border: 1px solid #777; padding: 5px; overflow-wrap: anywhere; }}
        </style></head><body><h1>Statutory Evidence Register</h1>
        <table><thead><tr><th>Record ID</th><th>Rule ID</th><th>Evidence Status</th></tr></thead>
        <tbody>{rows}</tbody></table></body></html>"""
    )
    assert len(reader.pages) >= 2
    texts = _page_text(reader)
    assert all("Record ID" in page_text for page_text in texts)
    all_text = "\n".join(texts)
    for index in range(1, 91):
        assert all_text.count(f"ROW-{index:03d}") == 1
        assert all_text.count(f"RULE-{index:03d}") == 1


def test_document_fidelity_preserves_report_sections_tables_and_signature():
    reader = _reader(
        """<!doctype html><html><head><meta charset="utf-8"><style>
        @page { size: A4; margin: 18mm; }
        body { font-family: "Noto Sans Bengali", sans-serif; color: #333; }
        h1 { color: #0f233c; }
        table { width: 100%; border-collapse: collapse; table-layout: fixed; }
        th, td { border: 1px solid #999; padding: 7px; overflow-wrap: anywhere; }
        .signature { break-inside: avoid; border: 1px solid #64748b; padding: 14px; }
        .next { break-before: page; }
        </style></head><body>
        <h1>RJSC Compliance Intelligence Report</h1>
        <p>Registration Number: C-123456/2020</p>
        <p>বাংলাদেশ কোম্পানি আইন, ১৯৯৪</p>
        <table><thead><tr><th>Rule ID</th><th>Legal Basis</th><th>Status</th>
        <th>Evidence</th><th>Deadline</th></tr></thead><tbody>
        <tr><td>AGM-001</td><td>Companies Act 1994 Section 81</td>
        <td>REVIEW REQUIRED</td><td>Verified source record</td><td>31 December 2026</td></tr>
        </tbody></table>
        <section class="next"><h2>Review and Approval</h2>
        <p>Human review remains required before release.</p>
        <div class="signature"><strong>Authorised reviewer</strong>
        <p>Name: ____________________</p><p>Date: ____________________</p></div>
        </section></body></html>"""
    )
    assert len(reader.pages) == 2
    first, second = [_normalise_text(value) for value in _page_text(reader)]
    for page in reader.pages:
        _a4(page)
    for anchor in (
        "RJSC Compliance Intelligence Report",
        "C-123456/2020",
        "AGM-001",
        "Companies Act 1994 Section 81",
        "REVIEW REQUIRED",
        "Verified source record",
        "31 December 2026",
    ):
        assert anchor in first
    for anchor in ("Review and Approval", "Human review remains required", "Authorised reviewer"):
        assert anchor in second


def test_chromium_cannot_embed_local_files_or_fetch_external_resources(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-LOCAL-FILE-CONTENT", encoding="utf-8")
    reader = _reader(
        f"""<!doctype html><html><head><meta charset="utf-8"></head><body>
        <h1>Safe document</h1>
        <img src="{secret.as_uri()}" alt="local secret">
        <link rel="attachment" href="{secret.as_uri()}">
        <img src="http://169.254.169.254/latest/meta-data/" alt="metadata">
        <img src="https://example.invalid/external.png" alt="external">
        </body></html>"""
    )
    extracted = "\n".join(_page_text(reader))
    assert "TOP-SECRET-LOCAL-FILE-CONTENT" not in extracted
    names = reader.trailer["/Root"].get("/Names")
    assert names is None or names.get("/EmbeddedFiles") is None
