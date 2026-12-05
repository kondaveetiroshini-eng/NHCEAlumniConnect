"""Call the running ML service with example data and print the answers.

    .\\.venv\\Scripts\\python.exe -m ml_service.demo_calls          (service must be running on port 8100)
"""

import os

import httpx

BASE_URL = os.environ.get("ML_SERVICE_URL", "http://127.0.0.1:8100")
HEADERS = {"X-API-Key": os.environ["ML_SERVICE_API_KEY"]} if os.environ.get("ML_SERVICE_API_KEY") else {}

STUDENT = {"department": "Computer Science and Engineering", "skills": "Python, SQL, Spark, Airflow",
           "graduation_year": 2027, "cgpa": 8.1, "internships": 1, "projects": 3, "certifications": 1}
CANDIDATES = [
    {"alumni_id": "demo-1", "department": "Computer Science and Engineering", "graduation_year": 2019,
     "skills": "Python, SQL, Spark, AWS", "job_title": "Data Engineer", "open_to_mentoring": True,
     "forum_answers": 5, "prior_answered": 4, "prior_accepted": 4},
    {"alumni_id": "demo-2", "department": "Mechanical Engineering", "graduation_year": 2009, "skills": "CAD",
     "job_title": "Big Data Engineer", "open_to_mentoring": False, "prior_answered": 5, "prior_accepted": 0},
]


def call(path, payload):
    response = httpx.post(f"{BASE_URL}{path}", json=payload, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


def main():
    health = httpx.get(f"{BASE_URL}/health", headers=HEADERS, timeout=10).json()
    print("Models:", {name: info["version"] for name, info in health["models"].items()})

    career = call("/career-path", STUDENT)
    print(f"\nCareer path for skills '{STUDENT['skills']}':")
    for prediction in career["predictions"]:
        print(f"  {prediction['role']:26} {prediction['probability']:.0%}")
    print(f"  Skills to add for {career['target_role']}:")
    for gap in career["skill_gaps"]:
        print(f"    + {gap['skill']:16} -> {gap['new_probability']:.0%} (+{gap['gain']:.0%})")

    mentors = call("/mentors", {"student": STUDENT, "role": career["target_role"], "candidates": CANDIDATES})
    print(f"\nRecommended mentors ({career['target_role']}):")
    for mentor in mentors["mentors"]:
        print(f"  {mentor['alumni_id']}: {mentor['match_probability']:.0%}  - {'; '.join(mentor['reasons'])}")


if __name__ == "__main__":
    main()
