"""Monitoring: has the data the models see changed since they were trained? (data drift)

    python -m ml.drift                     check both models
    python -m ml.drift --retrain-if-drift  ...and retrain any model whose data drifted

"Now" = the most recent inputs the ML service logged in prediction_log (what students actually
send). "Then" = the data the models were built from. Each feature is compared with:
  PSI (Population Stability Index): < 0.1 stable, 0.1-0.2 watch, > 0.2 drift
  KS test p-value (numeric features): small value = the two distributions differ
Results go to ml/reports/ (JSON for the admin page, HTML report) and to MLflow ("monitoring").
"""

import argparse
import html
import math

import mlflow
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
from sqlalchemy import create_engine, select

from alumni_connect.models import PredictionLog
from ml import status, tracking
from ml.data import clean_students, read_csv
from ml.export_app_data import APP_DIR
from ml.features import career_features
from ml.synth import RAW_DIR

PSI_DRIFT = 0.2
PSI_WATCH = 0.1
ACCEPTANCE_CHANGE = 0.10
MIN_ROWS = 100
RECENT_ROWS = 200
RARE_SHARE = 0.02
CAREER_COLUMNS = ["department", "cgpa", "internships", "projects", "certifications", "skill_count",
                  "genai_skill_count"]
# Mentor: watch how alumni behave (pairs are not compared: ranking every alumnus naturally
# produces different pairs than the requests the model learned from).
MENTOR_COLUMNS = ["open_to_mentoring", "alumni_forum_answers"]
MODELS = {"career": "career-path-model", "mentor": "mentor-match-model"}


def psi(reference, current, bins=5):
    """Population Stability Index between two samples of one feature.

    Few buckets and grouping rare categories into "other" keep it from flagging random noise
    in small samples (one unusual skill must not look like drift).
    """
    reference, current = pd.Series(reference).dropna(), pd.Series(current).dropna()
    if reference.empty or current.empty:
        return float("nan")
    if not pd.api.types.is_numeric_dtype(reference) or reference.nunique() <= 12:
        shares = reference.value_counts(normalize=True)
        common = set(shares[shares >= RARE_SHARE].index)
        reference = reference.where(reference.isin(common), "other")
        current = current.where(current.isin(common), "other")
        categories = sorted(set(reference) | set(current), key=str)
        expected = reference.value_counts(normalize=True).reindex(categories, fill_value=0).to_numpy()
        actual = current.value_counts(normalize=True).reindex(categories, fill_value=0).to_numpy()
    else:
        edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
        edges[0], edges[-1] = -np.inf, np.inf
        expected = np.histogram(reference, edges)[0] / len(reference)
        actual = np.histogram(current, edges)[0] / len(current)
    expected, actual = np.clip(expected, 1e-4, None), np.clip(actual, 1e-4, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def level(value):
    if value is None or math.isnan(value):
        return "unknown"
    return "drift" if value > PSI_DRIFT else "watch" if value > PSI_WATCH else "stable"


def compare(reference, current, columns):
    """Per-feature drift table for two feature frames with the same columns."""
    rows = []
    for column in columns:
        ref, cur = reference[column], current[column]
        value = psi(ref, cur)
        row = {"feature": column, "psi": round(value, 4), "status": level(value)}
        if pd.api.types.is_numeric_dtype(ref):
            row["reference_mean"] = round(float(ref.mean()), 3)
            row["current_mean"] = round(float(cur.mean()), 3)
            if ref.nunique() > 12:
                row["ks_pvalue"] = round(float(ks_2samp(ref.dropna(), cur.dropna()).pvalue), 4)
        rows.append(row)
    return rows


def skill_shift(reference_skills, current_skills, top=5):
    """Skills whose share of profiles changed most, e.g. llm 2% -> 41%."""
    def share(lists):
        counts = pd.Series([skill for items in lists for skill in set(items)]).value_counts()
        return counts / max(len(lists), 1)
    before, after = share(reference_skills), share(current_skills)
    skills = before.index.union(after.index)
    change = (after.reindex(skills, fill_value=0) - before.reindex(skills, fill_value=0)).sort_values(key=abs)
    return [{"skill": skill, "reference_share": round(float(before.get(skill, 0)), 3),
             "current_share": round(float(after.get(skill, 0)), 3)} for skill in change.index[::-1][:top]]


def logged_features(model_name, database_uri, limit=RECENT_ROWS):
    """The most recent inputs the ML service saw for one model."""
    engine = create_engine(database_uri)
    table = PredictionLog.__table__
    with engine.connect() as connection:
        rows = connection.execute(select(table.c.features).where(table.c.model_name == model_name)
                                  .order_by(table.c.id.desc()).limit(limit)).scalars().all()
    engine.dispose()
    return pd.DataFrame(list(rows))


def career_reference(data_folder=RAW_DIR, app_folder=APP_DIR):
    """Student profiles from the period the model was built for (synthetic base + exported app students)."""
    students, _ = clean_students(read_csv("students", data_folder, app_folder=app_folder))
    return career_features(students), students["skill_list"]


def mentor_reference(data_folder=RAW_DIR, app_folder=APP_DIR):
    """Alumni as they were when the model was built."""
    alumni = read_csv("alumni", data_folder, app_folder=app_folder)
    return pd.DataFrame({"open_to_mentoring": pd.to_numeric(alumni["open_to_mentoring"], errors="coerce"),
                         "alumni_forum_answers": pd.to_numeric(alumni["forum_answers"], errors="coerce")})


def acceptance_shift(data_folder=RAW_DIR, app_folder=APP_DIR):
    """Outcome drift: share of requests accepted before vs in newer data (new batch + live app)."""
    connections = read_csv("connections", data_folder, include_drift=True, app_folder=app_folder)
    answered = connections[connections["status"].isin(["accepted", "declined"])]
    accepted = answered["status"] == "accepted"
    base, recent = accepted[answered["batch"] == "base"], accepted[answered["batch"] != "base"]
    result = {"reference_acceptance_rate": round(float(base.mean()), 3), "recent_answered": int(len(recent))}
    if len(recent) >= MIN_ROWS:
        change = float(recent.mean() - base.mean())
        result |= {"recent_acceptance_rate": round(float(recent.mean()), 3), "change": round(change, 3),
                   "status": "drift" if abs(change) > ACCEPTANCE_CHANGE else "stable"}
    return result


def check_career(current, data_folder=RAW_DIR, app_folder=APP_DIR):
    reference, reference_skills = career_reference(data_folder, app_folder)
    current = current.copy()
    for column in CAREER_COLUMNS[1:]:
        current[column] = pd.to_numeric(current[column], errors="coerce")
    current_skills = current["skills_text"].fillna("").map(lambda text: [s for s in text.split("|") if s])
    features = compare(reference, current, CAREER_COLUMNS)
    skills_value = psi(pd.Series([s for items in reference_skills for s in items]),
                       pd.Series([s for items in current_skills for s in items]))
    features.append({"feature": "skills (which skills students list)", "psi": round(skills_value, 4),
                     "status": level(skills_value)})
    return {"reference_rows": len(reference), "features": features,
            "skill_changes": skill_shift(reference_skills, current_skills)}


def check_mentor(current, data_folder=RAW_DIR, app_folder=APP_DIR):
    reference = mentor_reference(data_folder, app_folder)
    current = current.copy()
    for column in MENTOR_COLUMNS:
        current[column] = pd.to_numeric(current[column], errors="coerce")
    features = compare(reference, current, MENTOR_COLUMNS)
    outcome = acceptance_shift(data_folder, app_folder)
    if "status" in outcome:
        features.append({"feature": "acceptance rate (accepted / answered)", "psi": None,
                         "status": outcome["status"], "reference_mean": outcome["reference_acceptance_rate"],
                         "current_mean": outcome["recent_acceptance_rate"]})
    return {"reference_rows": len(reference), "features": features, "acceptance": outcome}


def check(model_key, database_uri, data_folder=RAW_DIR, app_folder=APP_DIR):
    model_name = MODELS[model_key]
    current = logged_features(model_name, database_uri)
    result = {"model": model_name, "checked_at": status.now_text(), "current_rows": len(current),
              "psi_drift_threshold": PSI_DRIFT}
    if len(current) < MIN_ROWS:
        return result | {"state": "not_enough_data", "drift_detected": False,
                         "message": f"Only {len(current)} recent predictions; need at least {MIN_ROWS}."}
    detail = check_career(current, data_folder, app_folder) if model_key == "career" else check_mentor(
        current, data_folder, app_folder)
    drifted = [row["feature"] for row in detail["features"] if row["status"] == "drift"]
    return result | detail | {"state": "drift" if drifted else "stable", "drift_detected": bool(drifted),
                              "drifted_features": drifted}


def html_report(result):
    rows = "".join(
        f"<tr class='{row['status']}'><td>{html.escape(row['feature'])}</td><td>{row['psi'] if row['psi'] is not None else '-'}</td>"
        f"<td>{row['status']}</td><td>{row.get('reference_mean', '')}</td><td>{row.get('current_mean', '')}</td>"
        f"<td>{row.get('ks_pvalue', '')}</td></tr>" for row in result.get("features", []))
    skills = "".join(f"<li>{html.escape(item['skill'])}: {item['reference_share']:.0%} &rarr; "
                     f"{item['current_share']:.0%}</li>" for item in result.get("skill_changes", []))
    return (f"<!doctype html><meta charset='utf-8'><title>Drift report - {result['model']}</title>"
            "<style>body{font-family:sans-serif;margin:2rem}td,th{padding:.3rem .8rem;border-bottom:1px solid #ddd}"
            ".drift{background:#fee2e2}.watch{background:#fef3c7}.stable{background:#dcfce7}</style>"
            f"<h1>Drift report: {result['model']}</h1><p>Checked {result['checked_at']} &middot; "
            f"{result['current_rows']} recent predictions vs {result.get('reference_rows', '-')} reference rows "
            f"&middot; <b>{result['state'].upper()}</b></p><table><tr><th>Feature</th><th>PSI</th><th>Status</th>"
            f"<th>Reference mean</th><th>Current mean</th><th>KS p-value</th></tr>{rows}</table>"
            + (f"<h2>Biggest skill changes</h2><ul>{skills}</ul>" if skills else ""))


def save(results, tracking_uri=None):
    latest = status.read_json(status.DRIFT_FILE, {})
    for key, result in results.items():
        latest[key] = result
        report = status.reports_dir() / f"drift_{key}.html"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(html_report(result), encoding="utf-8")
        if result["state"] in ("drift", "stable"):
            tracking.use_experiment("monitoring", tracking_uri)
            with mlflow.start_run(run_name=f"drift-{key}"):
                mlflow.set_tags({"model": result["model"], "state": result["state"]})
                mlflow.log_metrics({f"psi_{row['feature'].split(' ')[0]}": row["psi"] for row in result["features"]
                                    if row["psi"] is not None and not math.isnan(row["psi"])}
                                   | {"drift_detected": int(result["drift_detected"])})
                mlflow.log_artifact(str(report))
    status.write_json(status.DRIFT_FILE, latest)


def default_database_uri():
    from alumni_connect.config import load_config
    return load_config()["SQLALCHEMY_DATABASE_URI"]


def run(models=("career", "mentor"), database_uri=None, retrain_if_drift=False, data_folder=RAW_DIR):
    database_uri = database_uri or default_database_uri()
    results = {key: check(key, database_uri, data_folder) for key in models}
    save(results)
    for key, result in results.items():
        print(f"{result['model']}: {result['state'].upper()} ({result['current_rows']} recent predictions)")
        for row in result.get("features", []):
            value = "   -   " if row["psi"] is None else f"{row['psi']:7.3f}"
            print(f"   {row['feature']:38} PSI {value}  {row['status']}")
        for item in result.get("skill_changes", []):
            print(f"   skill {item['skill']:20} {item['reference_share']:.0%} -> {item['current_share']:.0%}")
    drifted = [key for key, result in results.items() if result["drift_detected"]]
    if retrain_if_drift and drifted:
        from ml import retrain
        retrain.run(models=drifted, reason="drift detected")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", choices=["career", "mentor", "all"], default="all")
    parser.add_argument("--retrain-if-drift", action="store_true")
    args = parser.parse_args()
    models = ("career", "mentor") if args.model == "all" else (args.model,)
    with status.job_lock("drift check"):
        run(models, retrain_if_drift=args.retrain_if_drift)


if __name__ == "__main__":
    main()
