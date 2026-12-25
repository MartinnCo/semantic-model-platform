"""Check the synthetic data and compute 20 baseline KPIs.

Run:  python scripts/validate_data.py [--data data] [--date 2026-12-31] [--json kpi_baseline.json]
Exits with code 1 on any error. Period KPIs run from 1 January of the year to the report date.
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

PRIMARY_KEYS = {
    "dim_date": ["calendar_date"], "dim_org_unit": ["org_unit_id"], "dim_job_title": ["job_title_id"], "dim_contract_type": ["contract_type_id"],
    "dim_course": ["course_id"], "dim_employee": ["employee_sk"], "position_history": ["history_id"],
    "fact_headcount": ["report_date", "employee_code"], "fact_workforce_movement": ["movement_id"],
    "fact_attendance": ["report_date", "employee_code"], "fact_training": ["enrollment_id"],
}
FOREIGN_KEYS = [
    ("fact_headcount", "report_date", "dim_date", "calendar_date"), ("fact_attendance", "report_date", "dim_date", "calendar_date"),
    ("fact_workforce_movement", "effective_date", "dim_date", "calendar_date"), ("fact_training", "start_date", "dim_date", "calendar_date"),
    ("fact_workforce_movement", "from_org_unit_id", "dim_org_unit", "org_unit_id"), ("fact_workforce_movement", "to_org_unit_id", "dim_org_unit", "org_unit_id"),
    ("dim_org_unit", "parent_org_unit_id", "dim_org_unit", "org_unit_id"), ("fact_headcount", "contract_type_id", "dim_contract_type", "contract_type_id"),
    ("fact_training", "course_id", "dim_course", "course_id"),
    *[(t, "employee_sk", "dim_employee", "employee_sk") for t in ("fact_headcount", "fact_workforce_movement", "fact_attendance", "fact_training")],
    *[(t, "org_unit_id", "dim_org_unit", "org_unit_id") for t in ("fact_headcount", "fact_attendance", "fact_training", "dim_employee")],
    *[(t, "current_org_unit_id", "dim_org_unit", "org_unit_id") for t in ("fact_headcount", "fact_workforce_movement", "fact_attendance", "fact_training")],
    *[(t, "job_title_id", "dim_job_title", "job_title_id") for t in ("fact_headcount", "dim_employee", "position_history")],
]
MAY_BE_EMPTY = {("fact_workforce_movement", "from_org_unit_id"), ("fact_workforce_movement", "to_org_unit_id"), ("dim_org_unit", "parent_org_unit_id"),
                ("dim_org_unit", "center_name"), ("fact_training", "score"), ("dim_contract_type", "max_term_months")}
DATE_COLUMN = {"fact_headcount": "report_date", "fact_attendance": "report_date", "fact_workforce_movement": "effective_date", "fact_training": "start_date"}


def load(folder):
    tables = {}
    for name in PRIMARY_KEYS:
        with open(folder / f"{name}.csv", encoding="utf-8-sig", newline="") as f:
            tables[name] = list(csv.DictReader(f))
    return tables


def run_checks(t):
    """Return a list of (check name, number of failing rows)."""
    results = []

    def add(name, failures):
        results.append((name, failures if isinstance(failures, int) else sum(1 for _ in failures)))
    for name, rows in t.items():
        add(f"{name}: has data", int(not rows))
        keys = Counter(tuple(r[k] for k in PRIMARY_KEYS[name]) for r in rows)
        add(f"{name}: primary key is unique", (k for k, n in keys.items() if n > 1))
        add(f"{name}: no unexpected empty values", (1 for r in rows for c, v in r.items() if v == "" and (name, c) not in MAY_BE_EMPTY))
    for name, column, target, target_column in FOREIGN_KEYS:
        known = {r[target_column] for r in t[target]}
        add(f"{name}.{column} exists in {target}", (1 for r in t[name] if r[column] and r[column] not in known))

    employee = {r["employee_sk"]: r for r in t["dim_employee"]}
    versions = defaultdict(list)
    for r in t["dim_employee"]:
        versions[r["employee_code"]].append(r)
    add("dim_employee: versions are contiguous, no gaps or overlaps", (
        1 for rows in versions.values() for a, b in zip(rows, rows[1:])
        if date.fromisoformat(a["valid_to"]) + timedelta(days=1) != date.fromisoformat(b["valid_from"])))
    add("dim_employee: valid_from is not after valid_to", (1 for r in t["dim_employee"] if r["valid_from"] > r["valid_to"]))
    add("position_history: from_date is not after to_date", (1 for r in t["position_history"] if r["from_date"] > r["to_date"]))
    for name, column in DATE_COLUMN.items():
        add(f"{name}: points to the right employee version for the date", (
            1 for r in t[name] if (v := employee.get(r["employee_sk"])) is None or v["employee_code"] != r["employee_code"]
            or not v["valid_from"] <= r[column] <= v["valid_to"]))
    add("fact_headcount: org unit, job title and gender match the version", (
        1 for r in t["fact_headcount"] if (v := employee.get(r["employee_sk"])) and any(v[c] != r[c] for c in ("org_unit_id", "job_title_id", "gender"))))

    latest = {code: rows[-1]["org_unit_id"] for code, rows in versions.items()}
    for name in DATE_COLUMN:
        add(f"{name}: current org unit is the employee's latest one", (1 for r in t[name] if r["current_org_unit_id"] != latest.get(r["employee_code"])))

    headcount = Counter(r["report_date"] for r in t["fact_headcount"])
    periods = sorted(headcount)
    add("fact_headcount: has all 36 month ends", int(periods != [r["calendar_date"] for r in t["dim_date"] if r["is_month_end"] == "1"]))
    mismatches = 0
    for a, b in zip(periods, periods[1:]):
        moves = Counter(r["movement_type"] for r in t["fact_workforce_movement"] if a < r["effective_date"] <= b)
        mismatches += headcount[a] + moves["HIRE"] - moves["DEPARTURE"] != headcount[b]
    add("Closing headcount = opening + hires - departures", mismatches)
    add("fact_attendance matches fact_headcount row by row", len(
        {(r["report_date"], r["employee_code"]) for r in t["fact_headcount"]} ^ {(r["report_date"], r["employee_code"]) for r in t["fact_attendance"]}))
    add("fact_attendance: actual + leave + absence = standard, none negative", (
        1 for r in t["fact_attendance"] if (v := [int(r[c]) for c in ("actual_workdays", "leave_days", "absence_days")])
        and (sum(v) != int(r["standard_workdays"]) or min(v) < 0 or float(r["overtime_hours"]) < 0)))
    hours = {r["course_id"]: float(r["course_hours"]) for r in t["dim_course"]}
    add("fact_training: hours attended do not exceed course hours", (
        1 for r in t["fact_training"] if not 0 <= float(r["hours_attended"]) <= hours.get(r["course_id"], 0)))
    add("fact_training: has a score if and only if completed", (1 for r in t["fact_training"] if (r["score"] != "") != (r["status"] == "COMPLETED")))
    add("fact_headcount: age is between 18 and 65", (1 for r in t["fact_headcount"] if not 18 <= int(r["age"]) <= 65))
    return results


def compute_kpis(t, day):
    year_start = day[:4] + "-01-01"

    def mean(values):
        return sum(values) / len(values) if values else None

    def ratio(a, b):
        return a / b if b else None
    snapshot = [r for r in t["fact_headcount"] if r["report_date"] == day]
    employee = {r["employee_sk"]: r for r in t["dim_employee"]}
    n, women = len(snapshot), sum(r["gender"] == "FEMALE" for r in snapshot)
    monthly = Counter(r["report_date"] for r in t["fact_headcount"] if year_start <= r["report_date"] <= day)
    average_headcount = mean(list(monthly.values()))
    movements = [r for r in t["fact_workforce_movement"] if year_start <= r["effective_date"] <= day]
    kind = Counter(r["movement_type"] for r in movements)

    def in_first_year(r):
        hired, left = date.fromisoformat(employee[r["employee_sk"]]["hire_date"]), date.fromisoformat(r["effective_date"])
        return (left.year - hired.year) * 12 + left.month - hired.month - (left.day < hired.day) < 12
    attendance = [r for r in t["fact_attendance"] if year_start <= r["report_date"] <= day]

    def total(column):
        return sum(float(r[column]) for r in attendance)
    training = [r for r in t["fact_training"] if year_start <= r["start_date"] <= day]
    return {
        "headcount": n, "female_headcount": women, "female_ratio": ratio(women, n),
        "average_age": mean([int(r["age"]) for r in snapshot]), "average_tenure_years": mean([int(r["tenure_months"]) / 12 for r in snapshot]),
        "postgraduate_ratio": ratio(sum(employee[r["employee_sk"]]["education_level"] in ("Master", "Doctorate") for r in snapshot), n),
        "new_hires": kind["HIRE"], "departures": kind["DEPARTURE"], "transfers": kind["TRANSFER"],
        "net_growth": kind["HIRE"] - kind["DEPARTURE"], "turnover_rate": ratio(kind["DEPARTURE"], average_headcount),
        "first_year_departure_ratio": ratio(sum(r["movement_type"] == "DEPARTURE" and in_first_year(r) for r in movements), kind["DEPARTURE"]),
        "days_worked": total("actual_workdays"), "leave_days": total("leave_days"),
        "average_monthly_overtime_hours": ratio(total("overtime_hours"), len(attendance)), "absence_rate": ratio(total("absence_days"), total("standard_workdays")),
        "training_enrollments": len(training), "employees_trained": len({r["employee_code"] for r in training}),
        "average_training_hours": ratio(sum(float(r["hours_attended"]) for r in training), average_headcount),
        "training_completion_rate": ratio(sum(r["status"] == "COMPLETED" for r in training), len(training)),
    }


def main():
    p = argparse.ArgumentParser(description="Check the data and compute baseline KPIs")
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--date", default="2026-12-31", help="report date, must be a month end")
    p.add_argument("--json", type=Path)
    a = p.parse_args()
    try:
        t = load(a.data)
    except OSError as e:
        print(f"Cannot read the data: {e}")
        return 1
    if not any(r["report_date"] == a.date for r in t["fact_headcount"]):
        print(f"No report period {a.date}")
        return 1
    results = run_checks(t)
    errors = [(name, n) for name, n in results if n]
    for name, n in errors:
        print(f"ERROR  {name}: {n} rows")
    print(f"{len(results) - len(errors)}/{len(results)} checks passed")
    if errors:
        return 1
    kpis = {k: round(v, 4) if isinstance(v, float) else v for k, v in compute_kpis(t, a.date).items()}
    print(f"\n20 baseline KPIs on {a.date}")
    for k, v in kpis.items():
        print(f"  {k:32s}{v}")
    codes = [r["employee_code"] for r in t["fact_headcount"] if r["report_date"] == a.date]
    history = Counter(r["employee_code"] for r in t["position_history"])
    print(f"\nDouble counting test: {len(codes)} employees, joining position_history directly returns {sum(history[c] for c in codes)} rows")
    if a.json:
        a.json.write_text(json.dumps({"report_date": a.date, "kpis": kpis}, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
