"""`supersedes`: a later recording replaces an entry without hiding it from earlier as-of views (SPEC FR-1.2)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from pv import export
from pv.case import load_case
from pv.drift import diff_ledgers
from pv.ledger import current_records, load_ledger, validate
from pv.results import evaluate
from tests.conftest import rec, src, write_ledger

ROOT = Path(__file__).resolve().parents[2]
OCT, DEC = dt.date(2026, 10, 15), dt.date(2026, 12, 11)


def _pair(tmp: Path, supersedes: str | None = "fed.x") -> Path:
    old = rec("fed.x", 1, recorded_at="2026-09-29")
    new = rec("fed.x", 2, recorded_at="2026-12-11", sources=[src(retrieved="2026-12-11")])
    if supersedes:
        new["supersedes"] = supersedes
    return write_ledger(tmp, [old, new])


def test_view_returns_the_entry_recorded_by_the_view_date(tmp_path: Path) -> None:
    led = load_ledger(_pair(tmp_path))
    assert led.view(OCT).get("fed.x").value == 1  # replacement not yet recorded
    assert led.view(DEC).get("fed.x").value == 2
    assert [r.value for r in current_records(led.records)] == [2]


def test_replaced_entries_skip_overlap_and_freshness(tmp_path: Path) -> None:
    led = load_ledger(_pair(tmp_path))
    late = dt.date(2027, 4, 1)  # past the 180-day statute SLA of the 2026-09-29 entry, not of the replacement
    assert validate(led, late) == []
    q = export.review_queue(led, late, 400)
    assert [r["retrieved"] for r in q] == ["2026-12-11"]
    assert export.sla_history(lambda d: led, late, 1)["met"]


def test_without_supersedes_the_pair_overlaps(tmp_path: Path) -> None:
    errs = validate(load_ledger(_pair(tmp_path, supersedes=None)), DEC)
    assert any("overlapping effective periods" in e for e in errs)


def test_supersedes_must_name_its_own_id(tmp_path: Path) -> None:
    errs = validate(load_ledger(_pair(tmp_path, supersedes="fed.other")), DEC)
    assert any("supersedes must name the entry's own id" in e for e in errs)


def test_drift_compares_current_entries(tmp_path: Path) -> None:
    a = load_ledger(write_ledger(tmp_path / "a", [rec("fed.x", 1, recorded_at="2026-09-29")]))
    b = load_ledger(_pair(tmp_path / "b"))
    (row,) = diff_ledgers(a, b)
    assert [x["value"] for x in row["before"]] == [1] and [x["value"] for x in row["after"]] == [2]


# Base NPVs of the golden cases at their October view date (ledger-v2026.10.2, as_of 2026-10-15).
OCTOBER_NPV = {
    "golden_ab_abatement_ccfd": -2_092_497,
    "golden_hp_bc_covered": 1_216_787,
    "golden_hp_qc": 149_867,
}


@pytest.mark.parametrize("name", sorted(OCTOBER_NPV))
def test_cases_saved_in_october_still_reproduce(name: str) -> None:
    case = load_case(ROOT / "cases" / f"{name}.yaml").model_copy(update={"as_of": OCT})
    res, _, _ = evaluate(case, load_ledger())
    assert res["metrics"]["npv"] == pytest.approx(OCTOBER_NPV[name], abs=1.0)
