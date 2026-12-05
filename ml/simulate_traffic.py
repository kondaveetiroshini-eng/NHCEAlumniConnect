"""Demo helper: send example student traffic to the running ML service (fills prediction_log).

    python -m ml.simulate_traffic --batch base  --count 150   students like the training data
    python -m ml.simulate_traffic --batch drift --count 150   the newer batch (GenAI skills, busier alumni)

Each simulated student asks for a career path and for mentor suggestions, exactly as the
website does, so ml.drift then has real-looking recent predictions to check.
"""

import argparse
import os
import random

import httpx
import pandas as pd

from ml.synth import RAW_DIR

SERVICE_URL = os.environ.get("ML_SERVICE_URL", "http://127.0.0.1:8100").rstrip("/")


def value(row, column, cast):
    text = str(row.get(column, "")).strip()
    return cast(float(text)) if text else None


def student_payload(row):
    year = value(row, "graduation_year", int)
    return {"department": row["department"], "skills": row["skills"],
            "graduation_year": year if year and 1950 <= year <= 2100 else None,
            "cgpa": value(row, "cgpa", float), "internships": value(row, "internships", int) or 0,
            "projects": value(row, "projects", int) or 0, "certifications": value(row, "certifications", int) or 0}


def alumni_payload(row):
    year = value(row, "graduation_year", int)
    return {"alumni_id": f"sim-{row['alumni_id']}", "department": row["department"], "skills": row["skills"],
            "graduation_year": year if year and 1950 <= year <= 2100 else None, "job_title": row["job_title"],
            "open_to_mentoring": row["open_to_mentoring"] == "1", "forum_answers": value(row, "forum_answers", int) or 0}


def simulate(batch="base", count=150, seed=1, folder=RAW_DIR, base_url=SERVICE_URL):
    suffix = "" if batch == "base" else "_drift"
    read = {"keep_default_na": False, "dtype": str}
    students = pd.read_csv(folder / f"students{suffix}.csv", **read)
    alumni = pd.read_csv(folder / f"alumni{suffix}.csv", **read)
    students = students[students["skills"] != ""].sample(n=min(count, len(students)), random_state=seed)
    rng = random.Random(seed)
    headers = {"X-API-Key": os.environ["ML_SERVICE_API_KEY"]} if os.environ.get("ML_SERVICE_API_KEY") else {}
    sent = 0
    with httpx.Client(base_url=base_url, headers=headers, timeout=30) as client:
        for _, row in students.iterrows():
            student = student_payload(row)
            if client.post("/career-path", json=student).status_code != 200:
                continue
            candidates = [alumni_payload(alumni.iloc[index]) for index in rng.sample(range(len(alumni)), 10)]
            client.post("/mentors", json={"student": student, "candidates": candidates, "limit": 5})
            sent += 1
    return sent


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--batch", choices=["base", "drift"], default="base")
    parser.add_argument("--count", type=int, default=150)
    args = parser.parse_args()
    sent = simulate(args.batch, args.count)
    print(f"Sent {sent} simulated '{args.batch}' students to {SERVICE_URL} (career path + mentor suggestions).")


if __name__ == "__main__":
    main()
