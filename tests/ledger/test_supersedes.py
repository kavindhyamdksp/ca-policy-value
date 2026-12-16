"""`supersedes`: a later recording replaces an entry without hiding it from earlier as-of views (SPEC FR-1.2)."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
from pathlib import Path

import pytest

from pv import export
from pv.case import load_case
from pv.drift import diff_ledgers, drift, render
from pv.ledger import Ledger, current_records, due_records, load_ledger, validate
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


def test_supersedes_needs_same_status_and_period(tmp_path: Path) -> None:
    """A repeal or a different period is a new entry, never a supersession (review r2)."""
    old = rec("fed.x", 1, recorded_at="2026-09-29")
    repeal = rec("fed.x", 0, legal_status="repealed", recorded_at="2026-12-11", supersedes="fed.x")
    led = load_ledger(write_ledger(tmp_path, [old, repeal]))
    assert any("supersedes matches no earlier entry" in e for e in validate(led, DEC))
    assert len(current_records(led.records)) == 2  # nothing hidden by a non-matching supersedes


def test_correcting_one_period_keeps_the_others(tmp_path: Path) -> None:
    a = rec(
        "fed.x",
        {"2027": 100},
        effective_from="2027-01-01",
        effective_to="2027-12-31",
        recorded_at="2026-09-29",
    )
    b = rec("fed.x", {"2028": 100}, effective_from="2028-01-01", recorded_at="2026-09-29")
    b2 = rec(
        "fed.x", {"2028": 105}, effective_from="2028-01-01", recorded_at="2026-12-11", supersedes="fed.x"
    )
    led = load_ledger(write_ledger(tmp_path, [a, b, b2]))
    assert validate(led, DEC) == []
    assert led.view(DEC, "announced").series("fed.x") == {2027: 100.0, 2028: 105.0}
    assert led.view(OCT, "announced").series("fed.x") == {2027: 100.0, 2028: 100.0}


def test_replaced_entries_are_still_value_checked(tmp_path: Path) -> None:
    bad = rec("fed.x", {"2027": True}, recorded_at="2026-09-29")
    new = rec("fed.x", {"2027": 1}, recorded_at="2026-12-11", supersedes="fed.x")
    errs = validate(load_ledger(write_ledger(tmp_path, [bad, new])), DEC)
    assert any("is boolean" in e for e in errs)


def _observations(tmp: Path) -> Path:
    kw = {"legal_status": "observation", "freshness": "market_observation"}
    aug = rec("qc.x", {"settlement": 45}, effective_from="2026-08-19", recorded_at="2026-09-29", **kw)
    nov = rec(
        "qc.x",
        {"settlement": 47},
        effective_from="2026-11-18",
        recorded_at="2026-12-11",
        sources=[src(retrieved="2026-12-11")],
        **kw,
    )
    return write_ledger(tmp, [aug, nov])


def test_earlier_observations_are_history_for_freshness(tmp_path: Path) -> None:
    led = load_ledger(_observations(tmp_path))
    jan = dt.date(2027, 1, 8)  # the August entry is past its 100-day SLA, the November one is not
    assert validate(led, jan) == []
    assert [r.effective_from for r in due_records(led.records)] == [dt.date(2026, 11, 18)]
    assert led.view(DEC).get("qc.x").value == {"settlement": 47}


def test_review_queue_only_sees_entries_recorded_by_its_date(tmp_path: Path) -> None:
    led = load_ledger(_observations(tmp_path))
    (row,) = export.review_queue(led, OCT, 100)
    assert row["effective_from"] == "2026-08-19" and row["days_left"] == 84
    (row,) = export.review_queue(led, DEC, 400)
    assert row["effective_from"] == "2026-11-18"


def test_export_marks_history(tmp_path: Path) -> None:
    led = load_ledger(_observations(tmp_path))
    jan = dt.date(2027, 1, 8)
    rows = json.loads(export.ledger_json(led, jan))["records"]
    assert [(r["effective_from"], r["current"]) for r in rows] == [
        ("2026-08-19", False),
        ("2026-11-18", True),
    ]
    html = export.ledger_html(led, jan)
    assert 'class="history"' in html and "stale (" not in html
    assert export.ledger_csv(led, jan).splitlines()[1].endswith(",no")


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


def test_same_day_duplicates_are_rejected(tmp_path: Path) -> None:
    """Resolution must not depend on file order (review r3)."""
    a = rec("fed.x", 1, recorded_at="2026-12-11", supersedes="fed.x")
    b = rec("fed.x", 2, recorded_at="2026-12-11", supersedes="fed.x")
    old = rec("fed.x", 0, recorded_at="2026-09-29")
    errs = validate(load_ledger(write_ledger(tmp_path, [old, a, b])), DEC)
    assert any("duplicate entry" in e for e in errs)


def test_historical_export_ignores_later_recordings(tmp_path: Path) -> None:
    led = load_ledger(_observations(tmp_path))
    rows = json.loads(export.ledger_json(led, OCT))["records"]
    aug = rows[0]
    assert (aug["effective_from"], aug["current"], aug["days_left"]) == ("2026-08-19", True, 84)
    assert rows[1]["current"] is False
    assert "recorded after 2026-10-15" in export.ledger_html(led, OCT)


@pytest.mark.parametrize("order", [1, -1])
def test_same_period_twice_needs_supersedes(tmp_path: Path, order: int) -> None:
    """A correction of the same observation date must supersede the earlier one (reviews r4, r5)."""
    kw = {"legal_status": "observation", "freshness": "market_observation", "effective_from": "2026-11-18"}
    first = rec(
        "qc.x", {"settlement": 45}, recorded_at="2026-12-12", sources=[src(retrieved="2026-12-12")], **kw
    )
    second = rec(
        "qc.x", {"settlement": 49}, recorded_at="2026-12-13", sources=[src(retrieved="2026-12-13")], **kw
    )
    led = load_ledger(write_ledger(tmp_path / "plain", [first, second][::order]))
    assert any("recorded twice; use supersedes" in e for e in validate(led, dt.date(2026, 12, 13)))
    led = load_ledger(write_ledger(tmp_path / "sup", [first, {**second, "supersedes": "qc.x"}][::order]))
    assert validate(led, dt.date(2026, 12, 13)) == []
    assert led.view(dt.date(2026, 12, 13)).get("qc.x").value == {"settlement": 49}
    assert led.view(dt.date(2026, 12, 12)).get("qc.x").value == {"settlement": 45}
    assert [r.recorded_at for r in due_records(led.records)] == [dt.date(2026, 12, 13)]
    a = load_ledger(write_ledger(tmp_path / "a", [first]))
    (row,) = diff_ledgers(a, led)
    assert [x["value"] for x in row["after"]] == [{"settlement": 49}]


def test_unmarked_duplicate_is_rejected_even_after_a_later_correction(tmp_path: Path) -> None:
    """Uniqueness holds on every recording date, not only after the last one (review r6)."""
    kw = {"legal_status": "observation", "freshness": "market_observation", "effective_from": "2026-11-18"}
    days = ("2026-12-12", "2026-12-13", "2026-12-14")
    a, b, c = (
        rec("qc.x", {"settlement": v}, recorded_at=d, sources=[src(retrieved=d)], **kw)
        for v, d in zip((45, 49, 47), days, strict=True)
    )
    led = load_ledger(write_ledger(tmp_path, [a, b, {**c, "supersedes": "qc.x"}]))
    assert any("recorded twice; use supersedes" in e for e in validate(led, dt.date(2026, 12, 14)))


def test_observation_cannot_be_dated_after_its_recording(tmp_path: Path) -> None:
    kw = {"legal_status": "observation", "freshness": "market_observation"}
    obs = rec("qc.x", {"settlement": 49}, effective_from="2026-12-20", recorded_at="2026-12-13", **kw)
    errs = validate(load_ledger(write_ledger(tmp_path, [obs])), dt.date(2026, 12, 21))
    assert any("observation dated after it was recorded" in e for e in errs)


def test_drift_sees_corrections_to_any_current_entry(tmp_path: Path) -> None:
    kw = {"legal_status": "observation", "freshness": "market_observation"}
    aug = rec("qc.x", {"settlement": 45}, effective_from="2026-08-19", recorded_at="2026-09-29", **kw)
    nov = rec("qc.x", {"settlement": 47}, effective_from="2026-11-18", recorded_at="2026-12-11", **kw)
    aug2 = {**aug, "value": {"settlement": 46}, "recorded_at": "2026-12-12", "supersedes": "qc.x"}
    a = load_ledger(write_ledger(tmp_path / "a", [aug, nov]))
    b = load_ledger(write_ledger(tmp_path / "b", [aug, nov, aug2]))
    (row,) = diff_ledgers(a, b)
    assert {"settlement": 46} in [x["value"] for x in row["after"]]


def test_overlap_is_rejected_on_every_recording_date(tmp_path: Path) -> None:
    """A later correction cannot hide an overlap that an earlier view still shows (review r7)."""
    old = rec("fed.x", 15, recorded_at="2026-09-29", effective_from="2026-01-01", effective_to="2034-12-31")
    late = rec("fed.x", 10, recorded_at="2026-12-12", effective_from="2034-01-01", effective_to="2034-12-31")
    fix = {**old, "effective_to": "2033-12-31", "recorded_at": "2026-12-13", "supersedes": "fed.x"}
    errs = validate(load_ledger(write_ledger(tmp_path / "hidden", [old, late, fix])), dt.date(2026, 12, 13))
    assert [e for e in errs if "overlapping effective periods" in e and "2026-12-12" in e]
    # the same correction recorded with (or before) the new period leaves no overlapping view
    ok = [old, {**late, "recorded_at": "2026-12-13"}, fix]
    assert validate(load_ledger(write_ledger(tmp_path / "ok", ok)), dt.date(2026, 12, 13)) == []


def test_drift_sees_an_end_date_correction(tmp_path: Path) -> None:
    """effective_to decides whether a rate applies, so it is part of the record diff (review r7)."""
    old = rec("fed.x", 15, recorded_at="2026-09-29", effective_from="2026-01-01", effective_to="2034-12-31")
    fix = {**old, "effective_to": "2033-12-31", "recorded_at": "2026-12-11", "supersedes": "fed.x"}
    a = load_ledger(write_ledger(tmp_path / "a", [old]))
    b = load_ledger(write_ledger(tmp_path / "b", [old, fix]))
    (row,) = diff_ledgers(a, b)
    assert (row["change"], row["after"][0]["effective_to"]) == ("changed", "2033-12-31")
    text = render({"from": "a", "to": "b", "record_changes": [row], "cases": [], "flips": []})
    assert "to 2034-12-31" in text and "to 2033-12-31" in text


def _with(led: Ledger, rid: str, eff: str, **change: object) -> Ledger:
    """The ledger plus one correction, recorded a day after its last recording, of the entry (rid, eff)."""
    day = max(r.recorded_at for r in led.records) + dt.timedelta(days=1)
    (r,) = (x for x in current_records(led.records) if x.id == rid and x.effective_from.isoformat() == eff)
    fixed = r.model_copy(update={**change, "recorded_at": day, "supersedes": rid})
    return dataclasses.replace(led, records=(*led.records, fixed))


def test_drift_lists_a_changed_record_only_for_cases_that_used_that_entry() -> None:
    """The golden Quebec case uses the November auction; correcting August does not concern it (review r7)."""
    led, case = load_ledger(), [ROOT / "cases" / "golden_hp_qc.yaml"]
    rid = "qc.spede.auction_obs"
    obs = {r.effective_from.isoformat(): r for r in current_records(led.records) if r.id == rid}
    used = {eff: {**r.value, "settlement": r.value["settlement"] + 1} for eff, r in obs.items()}
    aug = drift(case, led, _with(led, rid, "2026-08-19", value=used["2026-08-19"]))
    assert [c["id"] for c in aug["record_changes"]] == [rid]
    assert (aug["cases"][0]["npv_delta"], aug["cases"][0]["changed_records_used"]) == (0, [])
    nov = drift(case, led, _with(led, rid, "2026-11-18", value=used["2026-11-18"]))
    assert nov["cases"][0]["npv_delta"] != 0 and nov["cases"][0]["changed_records_used"] == [rid]
