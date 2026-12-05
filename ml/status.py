"""Status files shared by the ML jobs and the admin "ML health" page.

Kept free of pandas/MLflow imports so the web app can read job results cheaply.
Files live in ml/reports/ (or ML_REPORTS_DIR): latest_drift.json, retrain_history.json,
job.lock.json while a job runs, and <job>.log with the job's output.
"""

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
PROJECT_DIR = ML_DIR.parent
LOCK_FILE = "job.lock.json"
LOCK_MAX_AGE_SECONDS = 30 * 60
HISTORY_FILE = "retrain_history.json"
DRIFT_FILE = "latest_drift.json"


def reports_dir():
    return Path(os.environ.get("ML_REPORTS_DIR", ML_DIR / "reports"))


def now_text():
    return datetime.now().isoformat(timespec="seconds")


def utc_now():
    """UTC without timezone info, the same convention as the app's database timestamps."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def read_json(name, default=None):
    try:
        return json.loads((reports_dir() / name).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return default


def write_json(name, data):
    folder = reports_dir()
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / f"{name}.tmp"
    temporary.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    temporary.replace(folder / name)


def append_history(entry, keep=50):
    history = read_json(HISTORY_FILE, [])
    history.append(entry)
    write_json(HISTORY_FILE, history[-keep:])


def running_job():
    """The job currently running, or None. Stale locks (crashed jobs) expire after 30 minutes."""
    lock = read_json(LOCK_FILE)
    if lock and time.time() - lock.get("started", 0) < LOCK_MAX_AGE_SECONDS:
        return lock
    return None


def claim_lock(job):
    write_json(LOCK_FILE, {"job": job, "started": time.time(), "started_at": now_text(), "pid": os.getpid()})


def release_lock():
    (reports_dir() / LOCK_FILE).unlink(missing_ok=True)


@contextmanager
def job_lock(job):
    claim_lock(job)
    try:
        yield
    finally:
        release_lock()
