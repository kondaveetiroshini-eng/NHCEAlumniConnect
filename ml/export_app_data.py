"""Batch job: copy live app data from MySQL into CSV files shaped like the synthetic data.

    python -m ml.export_app_data      -> ml/data/app/{alumni,students,connections}.csv

Training reads these files together with ml/data/raw/, so every retrain learns from real
profiles and real accept/decline decisions. Ids are prefixed "app-" so they never clash
with synthetic ids. Run it before retraining (ml.retrain does this automatically).
"""

import argparse

from ml.status import ML_DIR
from ml.synth import ALUMNI_FIELDS, CONNECTION_FIELDS, STUDENT_FIELDS, write_csv

APP_DIR = ML_DIR / "data" / "app"


def app_id(value):
    return f"app-{value}"


def iso(value):
    return value.isoformat(timespec="seconds") if value else ""


def export(app=None, out_dir=APP_DIR):
    """Write the three CSV files and return {file name: row count}."""
    from alumni_connect import create_app
    from alumni_connect.extensions import db
    from alumni_connect.models import Answer, Connection, Department, Profile, User

    app = app or create_app()
    with app.app_context():
        answers = (db.select(Answer.author_id, db.func.count(Answer.id).label("forum_answers"))
                   .where(Answer.is_hidden.is_(False)).group_by(Answer.author_id).subquery())
        people = db.session.execute(
            db.select(User.id, User.role, Department.name.label("department"), Profile.graduation_year,
                      Profile.cgpa, Profile.internships, Profile.projects, Profile.certifications, Profile.skills,
                      Profile.job_title, Profile.open_to_mentoring,
                      db.func.coalesce(answers.c.forum_answers, 0).label("forum_answers"))
            .join(Profile, Profile.user_id == User.id)
            .outerjoin(Department, Department.id == Profile.department_id)
            .outerjoin(answers, answers.c.author_id == User.id)
            .where(User.role.in_(("alumni", "student")), User.is_approved.is_(True), User.is_active.is_(True))
        ).mappings().all()
        requests = db.session.scalars(db.select(Connection).order_by(Connection.created_at)).all()

        alumni, students = [], []
        for person in people:
            common = {"department": person["department"] or "", "graduation_year": person["graduation_year"] or "",
                      "cgpa": "" if person["cgpa"] is None else person["cgpa"],
                      "internships": person["internships"] or 0, "projects": person["projects"] or 0,
                      "certifications": person["certifications"] or 0, "skills": person["skills"] or "",
                      "batch": "app"}
            if person["role"] == "alumni":
                alumni.append({"alumni_id": app_id(person["id"]), **common, "job_title": person["job_title"] or "",
                               "open_to_mentoring": int(person["open_to_mentoring"]),
                               "forum_answers": person["forum_answers"]})
            else:
                students.append({"student_id": app_id(person["id"]), **common})
        connections = [{"request_id": app_id(item.id), "student_id": app_id(item.student_id),
                        "alumni_id": app_id(item.alumni_id), "note": item.note, "status": item.status,
                        "created_at": iso(item.created_at), "responded_at": iso(item.responded_at), "batch": "app"}
                       for item in requests]

    for name, rows, fields in (("alumni.csv", alumni, ALUMNI_FIELDS), ("students.csv", students, STUDENT_FIELDS),
                               ("connections.csv", connections, CONNECTION_FIELDS)):
        write_csv(out_dir / name, rows, fields)
    return {"alumni.csv": len(alumni), "students.csv": len(students), "connections.csv": len(connections)}


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    counts = export()
    print("Exported app data to", APP_DIR)
    for name, count in counts.items():
        print(f"  {name:16} {count} rows")


if __name__ == "__main__":
    main()
