"""Generate synthetic HR data for Semantic Studio (11 CSV tables).

Run:  python scripts/generate_data.py [--seed 2026] [--employees 1800] [--out data]
Standard library only. The same seed and Python version give the same data. All names are fictional.
"""
import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

START, END = date(2024, 1, 1), date(2026, 12, 31)
FOREVER = date(9999, 12, 31)
ONE_DAY = timedelta(days=1)

SURNAMES = ["Smith", "Jones", "Taylor", "Brown", "Wilson", "Evans", "Walker", "Wright", "Hall", "Green", "Baker", "Cooper", "Ward", "Reed"]
SURNAME_WEIGHTS = [38, 11, 9, 7, 5, 5, 4, 3, 3, 3, 2, 2, 2, 1]
GIVEN_NAMES = {
    "MALE": (["James", "Lee", "John", "Mark", "Paul", "Scott"],
             ["Adam", "Ben", "Chris", "Daniel", "Edward", "Frank", "George", "Henry", "Jack", "Luke", "Oliver", "Peter", "Simon", "Thomas"]),
    "FEMALE": (["Ann", "Grace", "Jane", "Marie", "Rose", "Louise"],
               ["Alice", "Beth", "Clara", "Diana", "Emma", "Fiona", "Hannah", "Julia", "Karen", "Laura", "Megan", "Nora", "Olivia", "Sarah"]),
}


def full_name(r, middle, given):
    surname, second, first = r.choices(SURNAMES, SURNAME_WEIGHTS)[0], r.choice(middle), r.choice(given)
    return f"{first} {second} {surname}"


# (code, center, share of workforce, share of women, departments)
CENTERS = [
    ("SW", "Software Center", 1.7, .28, ["Web Development", "Mobile Development", "Quality Assurance", "Product Design"]),
    ("DA", "Data Center", 1.1, .34, ["Data Engineering", "Data Analytics", "Artificial Intelligence"]),
    ("IN", "Infrastructure Center", 1.2, .15, ["Cloud Computing", "Networking", "System Operations"]),
    ("IS", "Information Security Center", .7, .20, ["Security Monitoring", "Security Assessment", "Incident Response"]),
    ("SA", "Sales Center", 1.4, .52, ["Enterprise Accounts", "Public Sector Accounts", "Partnerships", "Sales Support"]),
    ("DE", "Delivery Center", 1.5, .25, ["Northern Region Delivery", "Central Region Delivery", "Southern Region Delivery", "Warranty"]),
    ("CC", "Customer Care Center", 1.3, .68, ["Call Center", "Technical Support", "Service Quality"]),
    ("FI", "Finance Division", .6, .75, ["Accounting", "Financial Planning", "Procurement"]),
    ("HR", "HR and Administration Division", .6, .66, ["Recruitment", "Learning and Development", "Administration"]),
]
JOB_TITLES = [("Associate", 1), ("Specialist", 2), ("Engineer", 2), ("Senior Specialist", 3), ("Senior Engineer", 3),
              ("Team Lead", 4), ("Deputy Department Head", 5), ("Department Head", 6), ("Deputy Center Director", 7),
              ("Center Director", 8)]
JT = {name: f"JT{i:02d}" for i, (name, _) in enumerate(JOB_TITLES, 1)}
GRADE = {JT[name]: grade for name, grade in JOB_TITLES}
PROMOTION = {JT["Associate"]: JT["Specialist"], JT["Specialist"]: JT["Senior Specialist"],
             JT["Engineer"]: JT["Senior Engineer"], JT["Senior Specialist"]: JT["Team Lead"], JT["Senior Engineer"]: JT["Team Lead"]}
MANAGERS = {JT[t] for t in ("Deputy Department Head", "Department Head", "Deputy Center Director", "Center Director")}
CONTRACTS = [("CT01", "Probation", 2), ("CT02", "Fixed-term", 36), ("CT03", "Permanent", ""), ("CT04", "Task-based", 12)]
EDUCATION = ["Vocational", "College", "Bachelor", "Master", "Doctorate"]
ONBOARDING = "New Employee Onboarding"
COURSES = {
    "Technical": ["Python Basics", "Advanced SQL", "Software Architecture", "Cloud Computing", "Test Automation",
                  "Data Analysis", "Applied Machine Learning", "Network Administration"],
    "Soft skills": ["Effective Communication", "Presentation Skills", "Time Management", "Negotiation", "Technical Writing", "Teamwork"],
    "Management": ["Project Management", "Team Leadership", "Risk Management", "Financial Management"],
    "Mandatory": [ONBOARDING, "Information Security", "Fire Safety", "Code of Conduct"],
}
# Seasonal factors for months 1..12
HIRING_SEASON = [.7, .5, 1.6, 1.5, 1.2, 1.1, 1.2, 1.1, 1.0, .9, .7, .5]
DEPARTURE_SEASON = [.6, 1.1, 1.9, 1.6, 1.1, .9, .9, .9, .8, .8, .7, .7]
LEAVE_SEASON = [.7, 1.4, .6, .9, 1.0, 1.4, 1.6, 1.3, .7, .7, .7, 1.0]
TRAINING_SEASON = [.4, .4, 1.1, 1.3, 1.3, 1.1, .9, 1.0, 1.4, 1.4, 1.1, .6]


def days_between(a, b):
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


# Approximate public holidays in Vietnam, good enough for synthetic data
HOLIDAYS = {d for a, b in [
    ((2024, 1, 1), (2024, 1, 1)), ((2024, 2, 8), (2024, 2, 14)), ((2024, 4, 18), (2024, 4, 18)), ((2024, 4, 30), (2024, 5, 1)), ((2024, 9, 2), (2024, 9, 3)),
    ((2025, 1, 1), (2025, 1, 1)), ((2025, 1, 27), (2025, 1, 31)), ((2025, 4, 7), (2025, 4, 7)), ((2025, 4, 30), (2025, 5, 1)), ((2025, 9, 1), (2025, 9, 2)),
    ((2026, 1, 1), (2026, 1, 1)), ((2026, 2, 16), (2026, 2, 20)), ((2026, 4, 27), (2026, 4, 27)), ((2026, 4, 30), (2026, 5, 1)), ((2026, 9, 1), (2026, 9, 2)),
] for d in days_between(date(*a), date(*b))}


def is_workday(d):
    return d.weekday() < 5 and d not in HOLIDAYS


def workdays(a, b):
    return sum(is_workday(d) for d in days_between(a, b))


def full_months(a, b):
    return (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day)


def month_end(year, month):
    return date(year + month // 12, month % 12 + 1, 1) - ONE_DAY


class Simulation:
    def __init__(self, seed, employee_count):
        self.r = random.Random(seed)
        self.employees, self.versions, self.positions = {}, [], []
        self.movements, self.headcount, self.attendance, self.training = [], [], [], []
        self.build_org_units()
        self.build_courses()
        self.seed_workforce(employee_count)

    # ---------- reference data ----------
    def build_org_units(self):
        self.org_units = [dict(org_unit_id="OU01", org_unit_code="CORP", org_unit_name="Sample Corporation", unit_level=1,
                               parent_org_unit_id="", center_name="")]
        self.departments, self.centers = [], []
        for code, name, share, women, departments in CENTERS:
            center_id = f"OU{len(self.org_units) + 1:02d}"
            self.org_units.append(dict(org_unit_id=center_id, org_unit_code=code, org_unit_name=name, unit_level=2,
                                       parent_org_unit_id="OU01", center_name=name))
            self.centers.append((center_id, women))
            for i, department in enumerate(departments, 1):
                unit_id = f"OU{len(self.org_units) + 1:02d}"
                self.org_units.append(dict(org_unit_id=unit_id, org_unit_code=f"{code}{i:02d}", org_unit_name=f"{department} Department",
                                           unit_level=3, parent_org_unit_id=center_id, center_name=name))
                self.departments.append((unit_id, share / len(departments) * self.r.uniform(.8, 1.2), women, center_id, code))
        self.women_share = {d[0]: d[2] for d in self.departments} | dict(self.centers)
        self.center_code = {d[0]: d[4] for d in self.departments}
        self.parent = {u["org_unit_id"]: u["parent_org_unit_id"] for u in self.org_units}

    def build_courses(self):
        self.courses = []
        for group, names in COURSES.items():
            for name in names:
                hours = self.r.choice([4, 8]) if group == "Mandatory" else self.r.choice([8, 16, 24, 40])
                self.courses.append(dict(course_id=f"CR{len(self.courses) + 1:02d}", course_name=name, course_group=group, course_hours=hours,
                                         delivery_mode="Online" if self.r.random() < .55 else "In person"))

    # ---------- employees ----------
    def pick_department(self):
        return self.r.choices(self.departments, [d[1] for d in self.departments])[0][0]

    def add_employee(self, org_unit, job_title, hired, age):
        r = self.r
        gender = "FEMALE" if r.random() < self.women_share[org_unit] else "MALE"
        middle, given = GIVEN_NAMES[gender]
        grade = GRADE[job_title]
        code = f"EMP{len(self.employees) + 1:05d}"
        e = dict(employee_code=code, full_name=full_name(r, middle, given), gender=gender,
                 birth_date=hired - timedelta(days=int(age * 365.25) + r.randrange(365)), hire_date=hired,
                 education_level=r.choices(EDUCATION, [5, 12, 66, 16, 1] if grade < 5 else [0, 0, 45, 48, 7])[0],
                 org_unit_id=org_unit, job_title_id=job_title, task_based=grade == 1 and r.random() < .2, left=None)
        self.employees[code] = e
        self.open_version(e, hired)
        self.open_position(e, hired)
        return e

    def open_version(self, e, day):
        previous = e.get("version")
        if previous:
            previous["valid_to"], previous["is_current"] = day - ONE_DAY, 0
        e["version"] = dict(employee_sk=len(self.versions) + 1, employee_code=e["employee_code"], full_name=e["full_name"], gender=e["gender"],
                            birth_date=e["birth_date"], education_level=e["education_level"], hire_date=e["hire_date"],
                            org_unit_id=e["org_unit_id"], job_title_id=e["job_title_id"], valid_from=day, valid_to=FOREVER, is_current=1)
        self.versions.append(e["version"])

    def open_position(self, e, day, concurrent=False):
        if not concurrent and e.get("primary"):
            e["primary"]["to_date"] = day - ONE_DAY
        row = dict(history_id=f"PH{len(self.positions) + 1:06d}", employee_code=e["employee_code"],
                   job_title_id=JT["Team Lead"] if concurrent else e["job_title_id"],
                   position_role="Concurrent" if concurrent else "Primary", from_date=day, to_date=FOREVER)
        self.positions.append(row)
        e["concurrent" if concurrent else "primary"] = row

    def pick_job_title(self, org_unit, new_hire):
        technical = self.center_code[org_unit] in ("SW", "DA", "IN", "IS", "DE")
        a, b = ("Engineer", "Senior Engineer") if technical else ("Specialist", "Senior Specialist")
        return JT[self.r.choices(["Associate", a, b, "Team Lead"], [38, 52, 9, 1] if new_hire else [20, 48, 22, 10])[0]]

    def seed_workforce(self, n):
        r = self.r

        def hired(average_years):
            return START - timedelta(days=int(30 + r.expovariate(1 / (average_years * 365))) % 7300 + 1)
        for center, _ in self.centers:
            for t in ("Center Director", "Deputy Center Director"):
                self.add_employee(center, JT[t], hired(9), r.uniform(30, 38))
        for d in self.departments:
            for t in ("Department Head", "Deputy Department Head"):
                self.add_employee(d[0], JT[t], hired(7), r.uniform(26, 34))
        while len(self.employees) < n:
            d = self.pick_department()
            self.add_employee(d, self.pick_job_title(d, False), hired(4), 22 + min(r.expovariate(1 / 5), 25))
        for e in list(self.employees.values()):
            if e["job_title_id"] not in MANAGERS and r.random() < .06:
                self.open_position(e, max(e["hire_date"], START - timedelta(days=r.randrange(400))), concurrent=True)

    # ---------- month by month ----------
    def record_movement(self, e, day, kind, origin, destination, reason=""):
        self.movements.append(dict(movement_id="", effective_date=day, employee_code=e["employee_code"], employee_sk=e["version"]["employee_sk"],
                                   movement_type=kind, from_org_unit_id=origin, to_org_unit_id=destination, current_org_unit_id="", reason=reason))

    def change_job_title(self, e, day, job_title):
        e["job_title_id"] = job_title
        self.open_version(e, day)
        self.open_position(e, day)

    def run(self):
        for year in (2024, 2025, 2026):
            for month in range(1, 13):
                self.run_month(date(year, month, 1), month_end(year, month))
        self.movements.sort(key=lambda x: (x["effective_date"], x["employee_code"], x["movement_type"]))
        for i, x in enumerate(self.movements, 1):
            x["movement_id"] = f"MV{i:06d}"
        # Reports count past months for the org unit each employee is in now (the last one, for people who left)
        for x in self.headcount + self.attendance + self.training + self.movements:
            x["current_org_unit_id"] = self.employees[x["employee_code"]]["org_unit_id"]

    def run_month(self, first, last):
        r, m = self.r, first.month - 1
        working = [d for d in days_between(first, last) if is_workday(d)]
        active = [e for e in self.employees.values() if e["left"] is None]
        changed, vacancies = set(), []
        for e in active:
            tenure, code, manager = full_months(e["hire_date"], first), e["employee_code"], e["job_title_id"] in MANAGERS
            p = .0085 * DEPARTURE_SEASON[m] * (2.6 if tenure < 12 else 1.2 if tenure < 36 else .55) * (.35 if manager else 1)
            p *= 1.4 if self.center_code.get(e["org_unit_id"]) in ("CC", "SA") else 1
            if tenure >= 0 and r.random() < p:
                day = r.choice(working)
                self.record_movement(e, day, "DEPARTURE", e["org_unit_id"], "",
                                     r.choices(["Other opportunity", "Personal reasons", "Contract ended", "Performance"], [50, 28, 14, 8])[0])
                e["left"] = day
                e["version"]["valid_to"], e["version"]["is_current"], e["primary"]["to_date"] = day, 0, day
                if e.get("concurrent"):
                    e["concurrent"]["to_date"] = day
                changed.add(code)
                if manager:
                    vacancies.append((e["org_unit_id"], e["job_title_id"], day))
            elif not manager and tenure >= 6 and r.random() < .0045:
                old, new, day = e["org_unit_id"], self.pick_department(), r.choice(working)
                if new != old:
                    e["org_unit_id"] = new
                    self.open_version(e, day)
                    self.record_movement(e, day, "TRANSFER", old, new, "Organizational need")
                    changed.add(code)
            elif tenure >= 18 and first.month in (1, 7) and e["job_title_id"] in PROMOTION and r.random() < .055:
                self.change_job_title(e, r.choice(working), PROMOTION[e["job_title_id"]])
                changed.add(code)
            elif tenure >= 24 and e["education_level"] == "Bachelor" and r.random() < .0012:
                e["education_level"] = "Master"
                self.open_version(e, r.choice(working))
                changed.add(code)
        # Appoint a replacement for each manager who left, so every department keeps its leaders
        for org_unit, job_title, day in vacancies:
            candidates = [e for e in active if e["employee_code"] not in changed and e["job_title_id"] not in MANAGERS
                          and full_months(e["hire_date"], first) >= 12
                          and (e["org_unit_id"] == org_unit or self.parent[e["org_unit_id"]] == org_unit)]
            if candidates:
                e = max(candidates, key=lambda x: (x["job_title_id"], x["employee_code"]))
                changed.add(e["employee_code"])
                effective, old = min(day + ONE_DAY, last), e["org_unit_id"]
                e["org_unit_id"] = org_unit
                self.change_job_title(e, effective, job_title)
                if old != org_unit:
                    self.record_movement(e, effective, "TRANSFER", old, org_unit, "Appointment")
        # New hires cover departures and growth, following the season
        for _ in range(max(0, round(r.gauss(len(active) * .0152 * HIRING_SEASON[m], 2.5)))):
            d, day = self.pick_department(), r.choice(working)
            e = self.add_employee(d, self.pick_job_title(d, True), day, 22 + min(r.expovariate(1 / 4.5), 25))
            self.record_movement(e, day, "HIRE", "", d, "Recruitment")
        for e in self.employees.values():
            if e["left"] is None:
                self.snapshot(e, first, last)

    def snapshot(self, e, first, last):
        r, m, hired = self.r, first.month - 1, e["hire_date"]
        tenure = full_months(hired, last)
        contract = "CT04" if e["task_based"] else "CT01" if tenure < 2 else "CT02" if tenure < 38 else "CT03"
        keys = dict(report_date=last, employee_sk=e["version"]["employee_sk"], employee_code=e["employee_code"], org_unit_id=e["org_unit_id"],
                    current_org_unit_id="")
        self.headcount.append(keys | dict(job_title_id=e["job_title_id"], contract_type_id=contract, gender=e["gender"],
                                          age=full_months(e["birth_date"], last) // 12, tenure_months=tenure))
        standard = workdays(max(first, hired), last)
        leave = min(standard, sum(r.random() < .05 * LEAVE_SEASON[m] for _ in range(standard))) if tenure >= 2 else 0
        absence = min(standard - leave, sum(r.random() < .012 for _ in range(standard)))
        overtime = max(0, r.gauss(7 if self.center_code.get(e["org_unit_id"]) in ("SW", "DE", "IN", "IS") else 3.5, 4)) * (1.6 if first.month % 3 == 0 else 1)
        self.attendance.append(keys | dict(standard_workdays=standard, actual_workdays=standard - leave - absence, leave_days=leave,
                                           absence_days=absence, overtime_hours=round(overtime * standard / 22 * 2) / 2))
        # Training: onboarding in the hiring month, other courses follow the season
        picked = []
        if hired >= first:
            picked.append(next(c for c in self.courses if c["course_name"] == ONBOARDING))
        elif r.random() < .1 * TRAINING_SEASON[m]:
            manager = e["job_title_id"] in MANAGERS
            picked.append(r.choice([c for c in self.courses if c["course_name"] != ONBOARDING and (manager or c["course_group"] != "Management")]))
        for c in picked:
            day = r.choice(days_between(max(first, hired, e["version"]["valid_from"]), last))
            chance = .97 if c["course_group"] == "Mandatory" else .78 if c["delivery_mode"] == "Online" else .9
            done = r.random() < chance
            self.training.append(dict(enrollment_id=f"EN{len(self.training) + 1:06d}", start_date=day, employee_code=e["employee_code"],
                                      employee_sk=e["version"]["employee_sk"], org_unit_id=e["org_unit_id"], current_org_unit_id="", course_id=c["course_id"],
                                      status="COMPLETED" if done else "DROPPED",
                                      hours_attended=c["course_hours"] if done else round(c["course_hours"] * r.uniform(.1, .6)),
                                      score=round(min(10, max(5, r.gauss(7.8, 1))), 1) if done else ""))

    # ---------- output ----------
    def tables(self):
        weekday = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        return {
            "dim_date": [dict(calendar_date=d, year=d.year, quarter=(d.month + 2) // 3, month=d.month, year_month=f"{d:%Y-%m}", weekday=weekday[d.weekday()],
                              weekday_number=d.weekday() + 1, is_holiday=int(d in HOLIDAYS), is_workday=int(is_workday(d)),
                              is_month_end=int((d + ONE_DAY).day == 1)) for d in days_between(START, END)],
            "dim_org_unit": self.org_units,
            "dim_job_title": [dict(job_title_id=JT[t], job_title_name=t, grade_level=g, is_manager=int(JT[t] in MANAGERS)) for t, g in JOB_TITLES],
            "dim_contract_type": [dict(contract_type_id=a, contract_type_name=b, max_term_months=c) for a, b, c in CONTRACTS],
            "dim_course": self.courses,
            "dim_employee": self.versions,
            "position_history": self.positions,
            "fact_headcount": self.headcount,
            "fact_workforce_movement": self.movements,
            "fact_attendance": self.attendance,
            "fact_training": self.training,
        }


def main():
    p = argparse.ArgumentParser(description="Generate synthetic HR data")
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--employees", type=int, default=1800, help="employees on 2024-01-01 (at least 200)")
    p.add_argument("--out", type=Path, default=Path("data"))
    a = p.parse_args()
    if a.employees < 200:
        p.error("--employees must be 200 or more")
    simulation = Simulation(a.seed, a.employees)
    simulation.run()
    a.out.mkdir(parents=True, exist_ok=True)
    for name, rows in simulation.tables().items():
        with open(a.out / f"{name}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"{name:26s}{len(rows):>8,} rows")


if __name__ == "__main__":
    main()
