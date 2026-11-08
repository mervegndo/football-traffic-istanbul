"""Match each home fixture to eligible same-weekday control dates (guide section 4).

Run: python src/control_days.py
Outputs control_days.csv, control_days_audit.csv and control_candidates.csv under data/interim.
The audit keeps overlap matches available for sensitivity analysis; eligible_h1 excludes them.
"""

from __future__ import annotations

import argparse
import csv
from functools import lru_cache

import pandas as pd

from build_dataset import INTERIM, MIN_WINDOW_COVERAGE, load_stadium_hourly, window_coverage, window_hours
from collect_calendar import curfew_mask, general_intervals, write_csv

STADIUMS = {"FB", "BJK", "GS", "IBFK", "KAS"}
CONTROL_FIELDS = ("match_id", "control_date", "week_offset")
AUDIT_FIELDS = ("match_id", "stadium_id", "kickoff_local", "match_coverage", "n_controls",
                "overlap_same_day", "retained", "eligible_h1", "exclusion_reason")
CANDIDATE_FIELDS = ("match_id", "control_date", "week_offset", "coverage", "rejection_reason")


def select_controls(matches: pd.DataFrame, sh: pd.DataFrame, calendar: pd.DataFrame,
                    curfews: list[dict], weeks: int = 4, *, blackout_dates=None):
    if matches.match_id.duplicated().any():
        raise ValueError("matches.csv has duplicate match_id values")
    if sh.duplicated(["stadium_id", "datetime_local"]).any():
        raise ValueError("stadium_hourly.parquet has duplicate stadium-hour keys")
    if sh.datetime_local.dt.tz is not None or matches.kickoff_local.dt.tz is not None:
        raise ValueError("Inputs must use naive Istanbul local timestamps")
    if calendar.date.duplicated().any():
        raise ValueError("calendar.csv has duplicate dates")
    if not calendar.is_public_holiday.isin([0, 1]).all() or not calendar.is_arife.isin([0, 1]).all():
        raise ValueError("Calendar flags must be 0 or 1")
    for _, group in sh.groupby("stadium_id"):
        if group.n_panel_cells.nunique() != 1 or (group.n_panel_cells <= 0).any():
            raise ValueError("Each stadium needs a constant, positive panel size")
        if ((group.n_cells_present < 0) | (group.n_cells_present > group.n_panel_cells)).any():
            raise ValueError("Invalid n_cells_present values")

    matches = matches[matches.stadium_id.isin(STADIUMS)].copy()
    missing_stadiums = set(matches.stadium_id) - set(sh.stadium_id)
    if missing_stadiums:
        raise ValueError(f"Missing stadium coverage: {sorted(missing_stadiums)}")
    # Placebo fixtures move; the dates excluded for real games must stay fixed.
    match_dates = set(matches.kickoff_local.dt.date) if blackout_dates is None else set(blackout_dates)
    calendar_dates = set(pd.to_datetime(calendar.date).dt.date)
    holiday_dates = set(pd.to_datetime(
        calendar.loc[(calendar.is_public_holiday == 1) | (calendar.is_arife == 1), "date"]
    ).dt.date)
    intervals = general_intervals(curfews)
    stadium_tables = {sid: group for sid, group in sh.groupby("stadium_id")}

    @lru_cache(maxsize=None)
    def coverage(stadium_id, kickoff):
        return window_coverage(stadium_tables[stadium_id], stadium_id, kickoff)

    controls, audits, candidates = [], [], []
    offsets = [w for w in range(-weeks, weeks + 1) if w]
    for match in matches.sort_values(["kickoff_local", "match_id"]).itertuples(index=False):
        kickoff = match.kickoff_local
        match_coverage = coverage(match.stadium_id, kickoff.floor("h"))
        match_restrictions = curfew_mask(window_hours(kickoff), intervals)
        eligible = []
        for offset in offsets:
            candidate = kickoff + pd.Timedelta(weeks=offset)
            dates = {hour.date() for hour in window_hours(candidate)}
            candidate_coverage = coverage(match.stadium_id, candidate.floor("h"))
            if not dates.issubset(calendar_dates):
                reason = "outside_calendar"
            elif dates & match_dates:
                reason = "stadium_match_day"
            elif dates & holiday_dates:
                reason = "holiday_or_arife"
            elif candidate_coverage < MIN_WINDOW_COVERAGE:
                reason = "window_coverage"
            elif curfew_mask(window_hours(candidate), intervals) != match_restrictions:
                reason = "curfew_mismatch"
            else:
                reason = ""
                eligible.append({"match_id": match.match_id, "control_date": candidate.date().isoformat(),
                                 "week_offset": offset})
            candidates.append({"match_id": match.match_id, "control_date": candidate.date().isoformat(),
                               "week_offset": offset, "coverage": round(candidate_coverage, 6),
                               "rejection_reason": reason})

        reasons = []
        if match_coverage < MIN_WINDOW_COVERAGE:
            reasons.append("match_window_coverage")
        if len(eligible) < 3:
            reasons.append("fewer_than_3_controls")
        retained = not reasons
        overlap = int(match.overlap_same_day)
        if retained:
            controls.extend(eligible)
        audits.append({"match_id": match.match_id, "stadium_id": match.stadium_id,
                       "kickoff_local": kickoff.strftime("%Y-%m-%d %H:%M:%S"),
                       "match_coverage": round(match_coverage, 6), "n_controls": len(eligible),
                       "overlap_same_day": overlap, "retained": int(retained),
                       "eligible_h1": int(retained and not overlap),
                       "exclusion_reason": ";".join(reasons)})
    return controls, audits, candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weeks", type=int, choices=(2, 4), default=4,
                        help="4 = primary rule; 2 = +/-7 and +/-14 day sensitivity")
    args = parser.parse_args()
    matches = pd.read_csv(INTERIM / "matches.csv", dtype={"match_id": str}, parse_dates=["kickoff_local"])
    if "overlap_same_day" not in matches:
        parser.error("Regenerate matches.csv with src/collect_fixtures.py first")
    calendar = pd.read_csv(INTERIM / "calendar.csv", dtype={"date": str})
    with (INTERIM / "curfews.csv").open(encoding="utf-8", newline="") as file:
        curfews = list(csv.DictReader(file))
    controls, audits, candidates = select_controls(matches, load_stadium_hourly(), calendar, curfews, args.weeks)
    suffix = "" if args.weeks == 4 else "_2weeks"
    for stem, rows, fields in (
        ("control_days", controls, CONTROL_FIELDS), ("control_days_audit", audits, AUDIT_FIELDS),
        ("control_candidates", candidates, CANDIDATE_FIELDS),
    ):
        write_csv(INTERIM / f"{stem}{suffix}.csv", rows, fields)
    audit = pd.DataFrame(audits)
    print(f"Home matches: {len(audits)}; retained for matching: {int(audit.retained.sum())}; "
          f"eligible for primary H1: {int(audit.eligible_h1.sum())}")
    print(f"Control-day links: {len(controls)}")
    print(audit.groupby("stadium_id")[["retained", "eligible_h1"]].sum().to_string())
    print("Excluded matches:")
    print(audit.loc[audit.retained == 0, "exclusion_reason"].value_counts().to_string())


if __name__ == "__main__":
    main()
