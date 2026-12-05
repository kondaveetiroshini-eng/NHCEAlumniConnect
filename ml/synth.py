"""Generate fictional training data for the career-path and mentor-match models.

The app has no real history yet, so these CSV files stand in for collected data. Hidden
patterns (skills -> role; mentoring, department and shared skills -> acceptance) are what
the models must discover. A few rows are deliberately messy so preprocessing has real work.

    python -m ml.synth            base data   -> ml/data/raw/{alumni,students,connections}.csv
    python -m ml.synth --drift    plus a later, shifted batch -> *_drift.csv
"""

import argparse
import csv
import math
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from ml.catalog import (ALL_SKILLS, DEPARTMENT_ROLE_WEIGHTS, DEPARTMENTS, GENAI_SKILLS, ROLE_SKILLS,
                        ROLE_TITLES, ROLES, SKILL_VARIANTS)

RAW_DIR = Path(__file__).resolve().parent / "data" / "raw"

ALUMNI_FIELDS = ("alumni_id", "department", "graduation_year", "cgpa", "internships", "projects",
                 "certifications", "skills", "job_title", "open_to_mentoring", "forum_answers", "batch")
STUDENT_FIELDS = ("student_id", "department", "graduation_year", "cgpa", "internships", "projects",
                  "certifications", "skills", "batch")
CONNECTION_FIELDS = ("request_id", "student_id", "alumni_id", "note", "status", "created_at",
                     "responded_at", "batch")

BASE_SIZES = {"alumni": 2000, "students": 500, "connections": 3000}
DRIFT_SIZES = {"alumni": 400, "students": 300, "connections": 1000}
BASE_PERIOD = (datetime(2024, 7, 1), datetime(2026, 6, 30))
DRIFT_PERIOD = (datetime(2026, 7, 1), datetime(2026, 10, 31))

DEPARTMENT_WEIGHTS = (3, 2, 2, 1.5, 1.5)
GENAI_ROLES = ("ML Engineer", "Data Scientist", "Backend Developer")
CGPA_SHIFT = {"ML Engineer": 0.4, "Data Scientist": 0.3, "Mechanical Design Engineer": -0.2}
SHORT_NOTES = ("Hi, can we connect?", "Hello, I would like to connect with you.",
               "Hi, please accept my request.")
DETAILED_NOTE = ("Hello, I am a student interested in {topic}. I read your profile and would value your "
                 "guidance on building the right skills and preparing for interviews in this area.")


def pick_role(rng, department, drift):
    weights = dict(DEPARTMENT_ROLE_WEIGHTS[department])
    if drift:
        for role in ("ML Engineer", "Data Scientist"):
            if role in weights:
                weights[role] *= 2
    roles = list(weights)
    return rng.choices(roles, weights=[weights[role] for role in roles])[0]


def pick_skills(rng, role, core_chance, genai_chance):
    core = ROLE_SKILLS[role]
    skills = [skill for skill in core if rng.random() < core_chance] or rng.sample(core, 2)
    skills += rng.sample(ALL_SKILLS, rng.randint(0, 2))
    if rng.random() < genai_chance:
        skills += rng.sample(GENAI_SKILLS, rng.randint(1, 3))
    return list(dict.fromkeys(skills))


def skills_text(rng, skills):
    """Spell skills the way people type them: mixed case and common alternative names."""
    written = []
    for skill in skills:
        if skill in SKILL_VARIANTS and rng.random() < 0.35:
            written.append(rng.choice(SKILL_VARIANTS[skill]))
        else:
            written.append(skill.title() if rng.random() < 0.5 else skill)
    return ", ".join(written)


def genai_chance(role, drift, high, low):
    if not drift:
        return 0.03
    return high if role in GENAI_ROLES else low


def make_alumni(rng, count, first_id, drift):
    rows = []
    for alumni_id in range(first_id, first_id + count):
        department = rng.choices(DEPARTMENTS, weights=DEPARTMENT_WEIGHTS)[0]
        role = pick_role(rng, department, drift)
        # About 8% work in a role their skills do not suggest (realistic label noise).
        skill_role = rng.choice(ROLES) if rng.random() < 0.08 else role
        skills = pick_skills(rng, skill_role, 0.6, genai_chance(role, drift, 0.7, 0.3))
        year = rng.randint(2024, 2026) if drift else rng.randint(2008, 2024)
        cgpa = round(min(10.0, max(5.0, rng.gauss(7.3 + CGPA_SHIFT.get(role, 0), 0.8))), 1)
        row = {
            "alumni_id": alumni_id, "department": department, "graduation_year": year,
            "cgpa": "" if rng.random() < 0.06 else cgpa,
            "internships": rng.choices(range(4), weights=(35, 40, 18, 7))[0],
            "projects": rng.randint(1, 6),
            "certifications": rng.choices(range(5), weights=(30, 30, 20, 12, 8))[0],
            "skills": skills_text(rng, skills), "job_title": rng.choice(ROLE_TITLES[role]),
            "open_to_mentoring": int(rng.random() < (0.2 if drift else 0.45)),
            "forum_answers": min(40, int(rng.expovariate(1 / 3))),
            "batch": "drift" if drift else "base",
            "_year": year, "_skills": set(skills), "_responsiveness": rng.gauss(0, 0.6),
        }
        mess = rng.random()
        if mess < 0.01:
            row["graduation_year"] = rng.randint(2030, 2035)
        elif mess < 0.02:
            row["skills"] = ""
        rows.append(row)
    return rows


def make_students(rng, count, first_id, drift):
    rows = []
    for student_id in range(first_id, first_id + count):
        department = rng.choices(DEPARTMENTS, weights=DEPARTMENT_WEIGHTS)[0]
        interest = pick_role(rng, department, drift)
        skills = pick_skills(rng, interest, 0.45, genai_chance(interest, drift, 0.6, 0.25))
        year = rng.randint(2026, 2029) if drift else rng.randint(2025, 2028)
        cgpa = round(min(10.0, max(5.0, rng.gauss(7.4, 0.9))), 1)
        rows.append({
            "student_id": student_id, "department": department, "graduation_year": year,
            "cgpa": "" if rng.random() < 0.04 else cgpa,
            "internships": rng.choices(range(3), weights=(55, 35, 10))[0],
            "projects": rng.randint(0, 5),
            "certifications": rng.choices(range(4), weights=(40, 30, 20, 10))[0],
            "skills": skills_text(rng, skills), "batch": "drift" if drift else "base",
            "_year": year, "_skills": set(skills),
        })
    return rows


def acceptance_logit(rng, student, alumnus, shared, detailed_note, drift):
    """The hidden rule the mentor-match model has to discover from outcomes alone."""
    year_gap = student["_year"] - alumnus["_year"]
    return (-1.4
            + 1.4 * alumnus["open_to_mentoring"]
            + 0.7 * (student["department"] == alumnus["department"])
            + 0.45 * min(len(shared), 4)
            - 0.05 * max(0, year_gap - 5)
            + 0.5 * detailed_note
            + alumnus["_responsiveness"]
            + rng.gauss(0, 0.5)
            - (0.9 if drift else 0.0))


def make_connections(rng, students, alumni, count, first_id, period, drift, taken):
    start, end = period
    span = (end - start).total_seconds()
    by_department = {}
    for alumnus in alumni:
        by_department.setdefault(alumnus["department"], []).append(alumnus)
    rows = []
    while len(rows) < count:
        student = rng.choice(students)
        same_department_pool = by_department.get(student["department"]) if rng.random() < 0.6 else None
        alumnus = rng.choice(same_department_pool or alumni)
        pair = (student["student_id"], alumnus["alumni_id"])
        if pair in taken:
            continue
        taken.add(pair)
        shared = student["_skills"] & alumnus["_skills"]
        if rng.random() < 0.5:
            topic = rng.choice(sorted(shared)) if shared and rng.random() < 0.7 else "your field of work"
            note = DETAILED_NOTE.format(topic=topic)
        else:
            note = rng.choice(SHORT_NOTES)
        created = start + timedelta(seconds=span * len(rows) / count + rng.uniform(0, 3600))
        status, responded = "pending", ""
        if len(rows) < count * 0.96:
            z = acceptance_logit(rng, student, alumnus, shared, len(note) > 80, drift)
            accepted = rng.random() < 1 / (1 + math.exp(-z))
            status = "accepted" if accepted else "declined"
            responded = created + timedelta(hours=rng.uniform(1, 48 if accepted else 120))
        rows.append({
            "request_id": first_id + len(rows), "student_id": student["student_id"],
            "alumni_id": alumnus["alumni_id"], "note": note, "status": status,
            "created_at": created.isoformat(timespec="seconds"),
            "responded_at": responded.isoformat(timespec="seconds") if responded else "",
            "batch": "drift" if drift else "base",
        })
    return rows


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def generate(seed=42, drift=False, out_dir=RAW_DIR):
    """Write the CSV files and return {file name: rows}. Same seed -> identical data."""
    rng = random.Random(seed)
    alumni = make_alumni(rng, BASE_SIZES["alumni"], 1, drift=False)
    students = make_students(rng, BASE_SIZES["students"], 1, drift=False)
    taken = set()
    connections = make_connections(rng, students, alumni, BASE_SIZES["connections"], 1,
                                   BASE_PERIOD, False, taken)
    batches = {"alumni.csv": (alumni, ALUMNI_FIELDS), "students.csv": (students, STUDENT_FIELDS),
               "connections.csv": (connections, CONNECTION_FIELDS)}
    if drift:
        later = random.Random(seed + 1)
        new_alumni = make_alumni(later, DRIFT_SIZES["alumni"], len(alumni) + 1, drift=True)
        new_students = make_students(later, DRIFT_SIZES["students"], len(students) + 1, drift=True)
        new_connections = make_connections(later, students + new_students, alumni + new_alumni,
                                           DRIFT_SIZES["connections"], len(connections) + 1,
                                           DRIFT_PERIOD, True, taken)
        batches.update({"alumni_drift.csv": (new_alumni, ALUMNI_FIELDS),
                        "students_drift.csv": (new_students, STUDENT_FIELDS),
                        "connections_drift.csv": (new_connections, CONNECTION_FIELDS)})
    for name, (rows, fields) in batches.items():
        write_csv(Path(out_dir) / name, rows, fields)
    return {name: rows for name, (rows, _) in batches.items()}


def summary(name, rows):
    line = f"{name:24} {len(rows):5} rows"
    if name.startswith("connections"):
        statuses = Counter(row["status"] for row in rows)
        answered = statuses["accepted"] + statuses["declined"]
        line += (f" | accepted {statuses['accepted']}, declined {statuses['declined']}, "
                 f"pending {statuses['pending']} | acceptance rate {statuses['accepted'] / answered:.0%}")
    elif name.startswith("alumni"):
        mentoring = sum(row["open_to_mentoring"] for row in rows) / len(rows)
        line += f" | open to mentoring {mentoring:.0%}"
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--drift", action="store_true", help="also write a later batch with shifted behaviour")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    for name, rows in generate(args.seed, args.drift, args.out).items():
        print(summary(name, rows))
    print(f"Saved to {args.out}")


if __name__ == "__main__":
    main()
