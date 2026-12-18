"""The old production restore rehearsal is intentionally retired.

It references an obsolete Neon project and must never connect after the
replacement nlc_platform2 project was selected.
"""

from __future__ import annotations

import ast
import asyncio
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "rehearse_production_0112_to_0128.py"
SPEC = importlib.util.spec_from_file_location("retired_legacy_rehearsal", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
rehearsal = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rehearsal)


def test_legacy_rehearsal_parses_and_is_explicitly_disabled():
    assert SCRIPT.is_file()
    ast.parse(SCRIPT.read_text(encoding="utf-8"), filename=str(SCRIPT))
    assert callable(rehearsal.main)
    assert rehearsal.LEGACY_REHEARSAL_DISABLED is True
    assert rehearsal.HEAD_REVISION == "0151_first_annual_list_provenance"


def test_legacy_rehearsal_refuses_before_any_database_or_source_access(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("retired legacy rehearsal attempted external access")

    monkeypatch.setattr(rehearsal, "_connect", forbidden)
    monkeypatch.setattr(rehearsal, "_source_provenance", forbidden)

    with pytest.raises(RuntimeError, match="Retired legacy rehearsal"):
        asyncio.run(rehearsal.main())
