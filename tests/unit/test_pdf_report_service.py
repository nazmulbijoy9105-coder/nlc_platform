"""Unit tests for the compliance report PDF service (no database required)."""
import asyncio
import re
import zlib
from datetime import datetime
from enum import Enum
from types import SimpleNamespace
from uuid import uuid4

import pytest
import app.rule_engine.engine as engine_module
from fastapi import HTTPException, Response

from app.compliance.evaluation_integrity import calculate_evaluation_score_hash
from app.compliance.rule_outcome_ledger import hash_rule_outcomes_snapshot
from app.services import pdf_render, pdf_report_service as report_module
from app.services.pdf_report_service import (
    LOGO_FILE,
    PDFReportService,
    build_compliance_report_html,
)


class Severity(Enum):
    RED = "RED"


MALICIOUS_NAME = (
    '<img src="file:///etc/hostname">'
    '<link rel="attachment" href="file:///etc/passwd">Acme & Sons "Ltd"'
)
COMPANY = SimpleNamespace(
    id="00000000-0000-4000-8000-000000000001",
    company_name=MALICIOUS_NAME,
    registration_number="C-1\r\nX-Evil: 1/2020",
    current_compliance_score=85,
    current_risk_band="GREEN",
    last_evaluated_at=datetime(2026, 10, 20, 1, 0),
    updated_at=datetime(2026, 10, 20, 1, 0),
)
FLAGS = [
    SimpleNamespace(
        rule_id="AGM-001",
        severity=Severity.RED,
        description="<script>alert(1)</script> AGM overdue",
        score_impact=15,
    )
]
WHEN = datetime(2026, 10, 20, 1, 0)


def _require_playwright_chromium():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        pytest.skip(f"Playwright is not installed here: {exc}")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            browser.close()
    except Exception as exc:
        pytest.skip(f"Playwright Chromium browser is not installed here: {exc}")


def _require_logo():
    if pdf_render.asset_uri(LOGO_FILE) is None:
        pytest.skip(f"app/static/brand/{LOGO_FILE} is not present")


def _pdf_decompressed_streams(pdf: bytes) -> list[bytes]:
    """Return all zlib-compressed PDF stream payloads for structural assertions."""
    streams = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.S):
        try:
            streams.append(zlib.decompress(match.group(1)))
        except zlib.error:
            continue
    return streams


def _pdf_contains(pdf: bytes, marker: bytes) -> bool:
    """True if marker appears in the raw PDF or in any zlib-compressed stream."""
    return marker in pdf or any(
        marker in stream for stream in _pdf_decompressed_streams(pdf)
    )


def _patch_services(monkeypatch, company=COMPANY, flags=FLAGS):
    class FakeCompanyService:
        def __init__(self, db):
            pass

        async def get_by_id_or_404(self, company_id):
            return company

    monkeypatch.setattr(report_module, "CompanyService", FakeCompanyService)

    async def no_previous_chain_problem(db, run):
        return None

    monkeypatch.setattr(
        report_module, "evaluation_run_chain_problem", no_previous_chain_problem
    )


# --------------------------------------------------------------------------- endpoint


def test_endpoint_returns_pdf_response_with_safe_headers_and_escaped_html(monkeypatch):
    _patch_services(monkeypatch)
    # This endpoint fixture represents an explicitly approved, released
    # assessment so the PDF must reconcile its single approved finding.
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"})
    )
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS",
        frozenset({"AGM-001"}),
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"})
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS",
        frozenset({"AGM-001"}),
    )
    captured = {}

    async def fake_render(html_content):
        captured["html"] = html_content
        return b"%PDF-1.7 stub"

    monkeypatch.setattr(report_module, "render_html_to_pdf_async", fake_render)

    # Mock the COM-007 snapshot lookup: this test does not need a real database.
    rule_outcomes = [{
        "rule_id": "AGM-001",
        "rule_version": "2.2",
        "statutory_basis": "Companies Act 1994 s.81",
        "verification_status": "PENDING",
        "verified_by": None,
        "verified_at": None,
        "outcome_state": "NON_COMPLIANT",
        "assessment_source": "ENGINE_FINDING",
        "findings": [{
            "flag_code": "AGM-001",
            "outcome_state": "NON_COMPLIANT",
            "evaluation_state": "VERIFIED_ABSENT",
            "severity": "RED",
            "description": "AGM missing",
            "statutory_basis": "Companies Act 1994 s.81",
        }],
    }]
    snapshot = SimpleNamespace(
        company_id=COMPANY.id,
        previous_hash=None,
        score=85,
        risk_band="GREEN",
        calculated_at=WHEN,
        evaluation_status="COMPLETED",
        score_hash="",
        engine_version=report_module.RULE_ENGINE_VERSION,
        trigger_source="UNIT_TEST",
        fact_provenance_snapshot=[],
        score_breakdown_snapshot={
            "scoring_spec_version": report_module.SCORING_SPEC_VERSION,
            "score_reconciles": True,
            "final_score": 85,
        },
        flags_snapshot=[{
            "rule_id": "AGM-001",
            "severity": "RED",
            "category": "AGM",
            "score_impact": 15,
            "score_impact_applied": 15,
            "description": "AGM missing",
            "detail": None,
            "statutory_basis": "Companies Act 1994 s.81",
        }],
        rule_outcomes_snapshot=rule_outcomes,
        rule_outcomes_hash=hash_rule_outcomes_snapshot(rule_outcomes),
        rule_catalogue_count=1,
    )
    snapshot.score_hash = calculate_evaluation_score_hash(
        previous_hash=snapshot.previous_hash,
        company_id=snapshot.company_id,
        score=snapshot.score,
        risk_band=snapshot.risk_band,
        calculated_at=snapshot.calculated_at,
        engine_version=snapshot.engine_version,
        trigger_source=snapshot.trigger_source,
        flags_snapshot=snapshot.flags_snapshot,
        fact_provenance_snapshot=snapshot.fact_provenance_snapshot,
        score_breakdown_snapshot=snapshot.score_breakdown_snapshot,
        rule_outcomes_hash=snapshot.rule_outcomes_hash,
        rule_outcomes_snapshot=snapshot.rule_outcomes_snapshot,
    )

    class FakeDB:
        async def execute(self, statement):
            sql = str(statement).strip().lower()
            if sql.startswith("select compliance_evaluation_runs.id, compliance_evaluation_runs.score_hash"):
                return SimpleNamespace(one_or_none=lambda: None)
            if "compliance_evaluation_runs" in sql:
                captured["snapshot_query"] = str(statement)
                return SimpleNamespace(scalar_one_or_none=lambda: snapshot)
            return SimpleNamespace(scalar_one_or_none=lambda: None)

    response = asyncio.run(
        PDFReportService(db=FakeDB()).generate_company_compliance_pdf(str(uuid4()))
    )

    assert isinstance(response, Response)
    assert response.status_code == 200
    assert response.media_type == "application/pdf"
    assert response.body == b"%PDF-1.7 stub"
    assert "ORDER BY compliance_evaluation_runs.calculated_at DESC" in captured["snapshot_query"]
    assert response.headers["x-snapshot-hash"] == snapshot.score_hash
    assert response.headers["x-engine-version"] == report_module.RULE_ENGINE_VERSION
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="compliance_report_C-1_X-Evil_1_2020.pdf"'
    )

    page = captured["html"]
    assert 'src="file:///etc/hostname"' not in page  # injected <img> was escaped
    assert "<link" not in page
    assert "<script" not in page
    assert "&lt;img" in page
    assert "Acme &amp; Sons &quot;Ltd&quot;" in page
    assert "AGM-001" in page and "RED" in page and "-15 pts" in page


def test_endpoint_withholds_pdf_when_legal_score_release_is_disabled(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(PDFReportService(db=None).generate_company_compliance_pdf("00000000-0000-4000-8000-000000000001"))

    assert exc.value.status_code == 409
    assert "statutory score release is disabled" in exc.value.detail


# --------------------------------------------------------------------------- HTML builder


def test_html_builder_handles_empty_flags_and_missing_values():
    company = SimpleNamespace(
        company_name="Acme",
        registration_number=None,
        current_compliance_score=None,
        current_risk_band=None,
    )
    page = build_compliance_report_html(company, [], WHEN)
    assert "No active compliance flags." in page
    assert "NOT EVALUATED" in page
    assert "0 / 100" not in page
    assert "NOT_EVALUATED" in page
    assert "20 October 2026" in page
    assert "score-warn" in page
    assert "<img" not in page  # no logo_uri given -> no logo markup


def test_html_builder_suppresses_stale_score_flags_and_rescue_while_release_closed(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    stale_rescue = SimpleNamespace(steps=[SimpleNamespace(title="Sensitive rescue step")])

    page = build_compliance_report_html(
        COMPANY, FLAGS, WHEN, rescue_plan=stale_rescue
    )

    assert "NOT EVALUATED" in page
    assert "85 / 100" not in page
    assert "AGM-001" not in page
    assert "AGM overdue" not in page
    assert "Sensitive rescue step" not in page
    assert "Score reconciliation" not in page


def test_html_builder_includes_logo_only_when_given():
    page = build_compliance_report_html(COMPANY, FLAGS, WHEN, logo_uri="file:///x/logo.png")
    assert '<img class="logo" src="file:///x/logo.png"' in page


@pytest.mark.parametrize(
    ("initial_score", "expected"),
    [
        (None, "NOT EVALUATED"),
        (0, "0/100"),
        (87, "87/100"),
        ("absent", "NOT EVALUATED"),
    ],
)
def test_rescue_section_initial_score_label(initial_score, expected):
    plan = SimpleNamespace(
        steps=[],
        started_at=None,
        target_completion_date=None,
        completed_steps=0,
        total_steps=0,
        blocked_steps=0,
        completion_percentage=0,
        plan_name="Plan",
        initial_risk_band="NOT_EVALUATED",
    )
    if initial_score != "absent":
        plan.initial_score = initial_score

    html = report_module._render_rescue_section(plan)

    assert f"<strong>Initial score:</strong> {expected}" in html
    if expected == "NOT EVALUATED":
        assert "/100" not in html


def test_asset_uri_rejects_missing_and_traversal():
    assert pdf_render.asset_uri("does-not-exist.png") is None
    assert pdf_render.asset_uri("../services/pdf_render.py") is None


# --------------------------------------------------------------------------- Chromium request sandbox


class _FakeRoute:
    def __init__(self, url):
        self.request = SimpleNamespace(url=url)
        self.aborted = False
        self.fulfilled = None

    def abort(self):
        self.aborted = True

    def fulfill(self, **kwargs):
        self.fulfilled = kwargs


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "file:///proc/self/environ",
        "http://169.254.169.254/latest/meta-data/",
        "https://example.com/logo.png",
        "data:text/plain,secret",
        "https://nlc-assets.invalid/%2e%2e/etc/passwd",
        "https://nlc-assets.invalid/sub/logo.svg",
        "https://nlc-assets.invalid/nlc_logo.svg?download=1",
    ],
)
def test_safe_route_handler_aborts_everything_outside_the_brand_asset_allowlist(url):
    route = _FakeRoute(url)
    pdf_render.make_safe_route_handler()(route)
    assert route.aborted is True
    assert route.fulfilled is None


def test_safe_route_handler_serves_only_the_bundled_logo():
    _require_logo()
    route = _FakeRoute(pdf_render.asset_uri(LOGO_FILE))
    pdf_render.make_safe_route_handler()(route)
    assert route.aborted is False
    assert route.fulfilled["status"] == 200
    assert route.fulfilled["content_type"] == "image/svg+xml"
    assert route.fulfilled["body"].lstrip().startswith(b"<svg")
    assert b"Neum Lex Counsel" in route.fulfilled["body"]


def test_renderer_uses_a_javascript_disabled_context_and_safe_route_handler(monkeypatch):
    seen = {}

    class FakePage:
        def set_default_timeout(self, timeout):
            seen["timeout"] = timeout

        def set_default_navigation_timeout(self, timeout):
            seen["navigation_timeout"] = timeout

        def set_content(self, content, **kwargs):
            seen["html"] = content
            seen["set_content"] = kwargs

        def emulate_media(self, **kwargs):
            seen["media"] = kwargs

        def pdf(self, **kwargs):
            seen["pdf_options"] = kwargs
            return b"%PDF-fake"

    class FakeContext:
        def __init__(self, **kwargs):
            seen["context_options"] = kwargs

        def route(self, pattern, handler):
            seen["route_pattern"] = pattern
            seen["route_handler"] = handler

        def new_page(self):
            return FakePage()

        def close(self):
            seen["context_closed"] = True

    class FakeBrowser:
        def new_context(self, **kwargs):
            return FakeContext(**kwargs)

        def close(self):
            seen["browser_closed"] = True

    class FakeChromium:
        def launch(self, **kwargs):
            seen["launch_options"] = kwargs
            return FakeBrowser()

    class FakePlaywright:
        chromium = FakeChromium()

    class FakeManager:
        def __enter__(self):
            return FakePlaywright()

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(pdf_render, "_sync_playwright", lambda: FakeManager())

    assert pdf_render.render_html_to_pdf("<p>x</p>") == b"%PDF-fake"
    assert "<p>x</p>" in seen["html"]
    assert "default-src 'none'" in seen["html"]
    assert "img-src https://nlc-assets.invalid" in seen["html"]
    assert seen["context_options"]["java_script_enabled"] is False
    assert seen["context_options"]["service_workers"] == "block"
    assert seen["context_options"]["accept_downloads"] is False
    assert seen["route_pattern"] == "**/*"
    assert seen["media"] == {"media": "print"}
    assert seen["pdf_options"]["tagged"] is True
    assert seen["pdf_options"]["prefer_css_page_size"] is True
    assert seen["context_closed"] is True
    assert seen["browser_closed"] is True
    denied = _FakeRoute("file:///etc/passwd")
    seen["route_handler"](denied)
    assert denied.aborted is True


# --------------------------------------------------------------------------- real renders


def test_real_render_does_not_embed_local_files(tmp_path):
    _require_playwright_chromium()
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-MARKER-12345")
    uri = secret.as_uri()
    html_doc = (
        f'<html><body><p>hello</p><img src="{uri}">'
        f'<link rel="attachment" href="{uri}"></body></html>'
    )

    pdf = pdf_render.render_html_to_pdf(html_doc)

    assert pdf.startswith(b"%PDF")
    assert b"EmbeddedFile" not in pdf
    assert not _pdf_contains(pdf, b"TOP-SECRET-MARKER-12345")
    assert b"/Subtype /Image" not in pdf


def test_real_render_of_branded_report_includes_the_logo():
    _require_playwright_chromium()
    _require_logo()
    logo_uri = pdf_render.asset_uri(LOGO_FILE)
    branded_page = build_compliance_report_html(
        COMPANY, [], WHEN, logo_uri=logo_uri
    )
    unbranded_page = build_compliance_report_html(COMPANY, [], WHEN)

    branded_pdf = pdf_render.render_html_to_pdf(branded_page)
    unbranded_pdf = pdf_render.render_html_to_pdf(unbranded_page)

    assert branded_pdf.startswith(b"%PDF")
    assert unbranded_pdf.startswith(b"%PDF")
    assert b"EmbeddedFile" not in branded_pdf

    # SVG is emitted as vector drawing operators, not necessarily as an
    # /Image XObject. Its rendered paths must add substantial page-stream
    # content relative to the identical report with branding omitted.
    branded_streams = _pdf_decompressed_streams(branded_pdf)
    unbranded_streams = _pdf_decompressed_streams(unbranded_pdf)
    assert branded_streams
    assert sum(map(len, branded_streams)) > sum(map(len, unbranded_streams)) + 100
    assert branded_streams != unbranded_streams


def test_real_render_with_logo_still_blocks_injected_markup(tmp_path):
    _require_playwright_chromium()
    _require_logo()
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-MARKER-12345")
    company = SimpleNamespace(
        company_name=f'<link rel="attachment" href="{secret.as_uri()}">',
        registration_number="X-1",
        current_compliance_score=50,
        current_risk_band="AMBER",
    )
    page = build_compliance_report_html(
        company, [], WHEN, logo_uri=pdf_render.asset_uri(LOGO_FILE)
    )
    pdf = pdf_render.render_html_to_pdf(page)
    assert b"EmbeddedFile" not in pdf
    assert not _pdf_contains(pdf, b"TOP-SECRET-MARKER-12345")


def test_real_render_of_report_with_bengali_text():
    _require_playwright_chromium()
    company = SimpleNamespace(
        company_name="নিউম লেক্স কাউন্সেল লিমিটেড",
        registration_number="C-123456/2020",
        current_compliance_score=82,
        current_risk_band="GREEN",
    )
    pdf = pdf_render.render_html_to_pdf(build_compliance_report_html(company, [], WHEN))
    assert pdf.startswith(b"%PDF")


def test_html_builder_never_displays_placeholder_100_as_a_legal_score():
    company = SimpleNamespace(
        company_name="Unreleased Co",
        registration_number="U-1",
        current_compliance_score=100,
        current_risk_band="NOT_EVALUATED",
    )
    page = build_compliance_report_html(company, FLAGS, WHEN)
    assert "NOT EVALUATED" in page
    assert "100 / 100" not in page
    assert "Score reconciliation" not in page


def test_endpoint_rejects_score_snapshot_mismatch(monkeypatch):
    _patch_services(monkeypatch)
    company = SimpleNamespace(
        id="test-company-id",
        company_name="Test Co",
        registration_number="T-1",
        current_compliance_score=85,
        current_risk_band="GREEN",
        last_evaluated_at=WHEN,
    )
    _patch_services(monkeypatch, company=company, flags=FLAGS)
    snapshot = SimpleNamespace(
        score=84,
        risk_band="GREEN",
        calculated_at=WHEN,
        evaluation_status="COMPLETED",
        score_hash="hash",
        engine_version="engine-v1",
        flags_snapshot=[],
    )

    class FakeDB:
        async def execute(self, statement):
            if str(statement).strip().lower().startswith("select compliance_evaluation_runs.id, compliance_evaluation_runs.score_hash"):
                return SimpleNamespace(one_or_none=lambda: None)
            return SimpleNamespace(scalar_one_or_none=lambda: snapshot)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(PDFReportService(db=FakeDB()).generate_company_compliance_pdf("00000000-0000-4000-8000-000000000001"))
    assert exc.value.status_code == 409


def test_endpoint_rejects_missing_snapshot(monkeypatch):
    _patch_services(monkeypatch)

    class FakeDB:
        async def execute(self, statement):
            return SimpleNamespace(scalar_one_or_none=lambda: None)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(PDFReportService(db=FakeDB()).generate_company_compliance_pdf("00000000-0000-4000-8000-000000000001"))
    assert exc.value.status_code == 409



def test_pdf_product_black_override_uses_product_authorization_after_source_verification(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"INC-003"}))
    black = SimpleNamespace(
        rule_id="INC-003",
        state="NON_COMPLIANT",
        eval_state="VIOLATION",
        severity="BLACK",
        is_black_override=True,
        score_impact=0,
        resolved=False,
        conditional_applies=True,
    )

    assert report_module._legal_score_is_released() is True
    assert report_module._verified_flag_score([black]) == (0, True)



def test_pdf_separates_unverified_findings_from_verified_score_report(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS",
        frozenset({"AGM-001"}),
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"})
    )
    verified = SimpleNamespace(
        rule_id="AGM-001",
        severity="RED",
        description="Verified AGM review item",
        score_impact=10,
        resolved=False,
        conditional_applies=True,
        state="NON_COMPLIANT",
        eval_state="VIOLATION",
        detail={},
    )
    unverified = SimpleNamespace(
        rule_id="MEM-001",
        severity="BLACK",
        description="UNVERIFIED_SECRET_DESC",
        score_impact=0,
        resolved=False,
        conditional_applies=True,
        state="NON_COMPLIANT",
        eval_state="VIOLATION",
        detail={},
    )
    company = SimpleNamespace(
        company_name="Partial Review Ltd",
        registration_number="P-1",
        current_compliance_score=90,
        current_risk_band="GREEN",
        last_evaluated_at=WHEN,
        updated_at=WHEN,
    )

    page = build_compliance_report_html(
        company, [verified, unverified], WHEN
    )

    assert "Verified AGM review item" in page
    assert "MEM-001" in page
    assert "Rule-specific primary-source verification and product-owner legal disposition remain pending" in page
    assert "UNVERIFIED_SECRET_DESC" not in page
    assert "BLACK-severity compliance breach" not in page

def test_endpoint_withholds_pdf_when_evaluation_score_hash_is_tampered(monkeypatch):
    _patch_services(monkeypatch)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS",
        frozenset({"AGM-001"}),
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS",
        frozenset({"AGM-001"}),
    )
    rule_outcomes = [{
        "rule_id": "AGM-001",
        "rule_version": "2.2",
        "statutory_basis": "Companies Act 1994 s.81",
        "verification_status": "PENDING",
        "verified_by": None,
        "verified_at": None,
        "outcome_state": "NON_COMPLIANT",
        "assessment_source": "ENGINE_FINDING",
        "findings": [{
            "flag_code": "AGM-001",
            "outcome_state": "NON_COMPLIANT",
            "evaluation_state": "VERIFIED_ABSENT",
            "severity": "RED",
            "description": "AGM missing",
            "statutory_basis": "Companies Act 1994 s.81",
        }],
    }]
    snapshot = SimpleNamespace(
        company_id=COMPANY.id,
        previous_hash=None,
        score=85,
        risk_band="GREEN",
        calculated_at=WHEN,
        evaluation_status="COMPLETED",
        score_hash="f" * 64,
        engine_version=report_module.RULE_ENGINE_VERSION,
        trigger_source="UNIT_TEST",
        fact_provenance_snapshot=[],
        score_breakdown_snapshot={
            "scoring_spec_version": report_module.SCORING_SPEC_VERSION,
            "score_reconciles": True,
            "final_score": 85,
        },
        flags_snapshot=[{
            "rule_id": "AGM-001",
            "severity": "RED",
            "category": "AGM",
            "score_impact": 15,
            "score_impact_applied": 15,
            "description": "AGM missing",
            "detail": None,
            "statutory_basis": "Companies Act 1994 s.81",
        }],
        rule_outcomes_snapshot=rule_outcomes,
        rule_outcomes_hash=hash_rule_outcomes_snapshot(rule_outcomes),
        rule_catalogue_count=1,
    )

    class FakeDB:
        async def execute(self, statement):
            if str(statement).strip().lower().startswith("select compliance_evaluation_runs.id, compliance_evaluation_runs.score_hash"):
                return SimpleNamespace(one_or_none=lambda: None)
            return SimpleNamespace(scalar_one_or_none=lambda: snapshot)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            PDFReportService(db=FakeDB()).generate_company_compliance_pdf(str(uuid4()))
        )

    assert exc.value.status_code == 409
    assert "SCORE_HASH_MISMATCH" in exc.value.detail


def test_html_builder_withholds_score_when_company_data_changed_after_evaluation(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    stale_company = SimpleNamespace(
        **{
            **COMPANY.__dict__,
            "updated_at": datetime(2026, 10, 20, 1, 0, 1),
        }
    )

    page = build_compliance_report_html(stale_company, FLAGS, WHEN)

    assert "NOT EVALUATED" in page
    assert "85 / 100" not in page
    assert "AGM overdue" not in page


def test_endpoint_withholds_pdf_when_latest_run_is_pending_even_if_old_score_is_cached(monkeypatch):
    _patch_services(monkeypatch)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))

    pending_latest_run = SimpleNamespace(
        evaluation_status="PENDING",
        score_hash=None,
        engine_version=None,
        flags_snapshot=[],
        rule_outcomes_snapshot=None,
        rule_catalogue_count=0,
        calculated_at=datetime(2026, 10, 21, 1, 0),
    )

    class FakeDB:
        async def execute(self, statement):
            if "compliance_evaluation_runs" in str(statement).lower():
                return SimpleNamespace(scalar_one_or_none=lambda: pending_latest_run)
            return SimpleNamespace(scalar_one_or_none=lambda: None)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            PDFReportService(db=FakeDB()).generate_company_compliance_pdf(str(uuid4()))
        )

    assert exc.value.status_code == 409
    assert "latest evaluation run is incomplete" in exc.value.detail



def test_out_of_scope_flag_cannot_contribute_to_pdf_rjsc_score(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001", "TAX-001"})
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001", "TAX-001"})
    )
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001", "TAX-001"})
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001", "TAX-001"})
    )
    monkeypatch.setattr(
        report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001", "TAX-001"})
    )
    monkeypatch.setattr(report_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset())

    tax_flag = SimpleNamespace(
        rule_id="TAX-001",
        state="NON_COMPLIANT",
        eval_state="VIOLATION",
        flag_status="ACTIVE",
        resolved=False,
        conditional_applies=True,
        severity="BLACK",
        score_impact=100,
        score_impact_applied=100,
    )
    assert report_module._verified_flag_score([tax_flag]) == (100, False)


def test_pdf_score_release_is_withheld_when_source_verification_is_empty(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())

    assert report_module._legal_score_is_released() is False
    assert report_module._verified_flag_score(FLAGS) == (0, False)


def test_resource_csp_is_injected_into_existing_head_and_wrapped_fragment():
    existing = pdf_render._apply_resource_csp("<html><head></head><body>x</body></html>")
    fragment = pdf_render._apply_resource_csp("<p>x</p>")

    assert existing.index("Content-Security-Policy") < existing.index("<body>")
    assert "default-src 'none'" in existing
    assert "file:" not in existing
    assert fragment.startswith("<!doctype html><html><head>")
    assert "img-src https://nlc-assets.invalid" in fragment
