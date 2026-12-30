from datetime import date
from types import SimpleNamespace

from app.services.company_service import _agm_rows_as_of


def test_historical_agm_snapshot_excludes_future_events():
    assessment_date = date(2025, 6, 30)
    rows = [
        SimpleNamespace(agm_date=date(2025, 5, 1), marker="past"),
        SimpleNamespace(agm_date=date(2025, 9, 1), marker="future"),
        SimpleNamespace(agm_date=None, marker="unknown"),
    ]

    selected = _agm_rows_as_of(rows, assessment_date)

    assert [row.marker for row in selected] == ["past", "unknown"]
