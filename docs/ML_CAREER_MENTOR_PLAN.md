# Career Path & Mentor Finder – ML Feature Plan

New AI feature for AlumniConnect, built as the college MLOps mini project.

| Model | Question it answers | ML type |
|---|---|---|
| **Model A – Career Path Predictor** | "What should I become?" | Multi-class classification |
| **Model B – Mentor Recommender** | "Who can help me get there?" | Binary classification → ranking |

Both models are trained from scratch with scikit-learn on AlumniConnect data (synthetic data until real usage grows), tracked in MLflow, served through FastAPI, and monitored for drift with automatic retraining.

---

## 1. What the user sees (UI)

### 1.1 Student profile – Career Path updates when skills change

Page: `/profile` (`alumni_connect/profile.py → edit()`, template `profile.html`).

When a student adds or edits skills (and CGPA / internships / projects), a **"Your Career Path"** card shows the predicted roles with percentages.

```
┌───────────────────────────── My Profile ─────────────────────────────┐
│ Skills:  [ Python ] [ SQL ] [ Machine Learning ] [ + add skill ]     │
│ CGPA: 8.1   Internships: 1   Projects: 3                             │
├────────────────────────── Your Career Path ──────────────────────────┤
│ Data Engineer        ███████████████░░░░░  62%                       │
│ ML Engineer          ██████░░░░░░░░░░░░░░  24%                       │
│ Backend Developer    ██░░░░░░░░░░░░░░░░░░   9%                       │
│                                                                      │
│ Improve your chances for Data Engineer:                              │
│   + Docker        62% → 70%                                          │
│   + Apache Spark  70% → 77%                                          │
│                                                                      │
│ [ Find mentors for Data Engineer → ]                                 │
└──────────────────────────────────────────────────────────────────────┘
```

How it works:

1. Student types skills. After a short pause (debounce ~500 ms) the page sends the current form values to a Flask endpoint `POST /career/preview`.
2. Flask (server-side, logged-in student only) calls FastAPI `POST /career-path`.
3. FastAPI runs Model A and returns the top 3 roles + probabilities, plus a "skill gap" list (what-if: re-score with each candidate skill added and rank by improvement).
4. The card re-renders with the new percentages. On **Save**, the same prediction is stored and logged.
5. If the ML service is down, the card shows "Career suggestions are temporarily unavailable" – the profile still saves normally.

> The browser never calls FastAPI directly. Flask calls it server-side, so login/role checks stay in one place and the ML service is not exposed publicly.

### 1.2 Find mentors – ranked alumni for the chosen role

Page: new section on `/directory` (`alumni_connect/directory.py → index()`), opened from "Find mentors for Data Engineer".

```
┌──────────────── Recommended mentors for: Data Engineer ───────────────┐
│ 1. Priya R.  CSE 2019 · Data Engineer @ Infosys      Match 91%  🟢    │
│    Same department · 3 shared skills (Python, SQL, ML) · Open to      │
│    mentoring                                          [ Connect ]     │
│ 2. Arun K.   IT 2020  · Data Engineer @ Zoho         Match 84%  🟢    │
│ 3. Meena S.  CSE 2015 · Sr Data Engineer @ TCS       Match 67%  🟡    │
└───────────────────────────────────────────────────────────────────────┘
```

Flask calls FastAPI `POST /mentors` with the student id + role; Model B scores every alumnus in that role and returns the top 5 with match % and the main reasons (top contributing features).

### 1.3 When the student clicks "Connect" on an alumnus

Pages: alumni detail `/directory/<user_id>` (`directory.detail`) → request form (`connections.request_connection`).

Before sending the request, the student sees a **match card** for that specific alumnus:

```
┌──────────────────── Connect with Rahul M. ────────────────────┐
│ Mentor match: 41%  🟡  Moderate                               │
│ ✔ 1 shared skill (Python)                                     │
│ ✖ Different department (ECE)                                  │
│ ✖ Not marked as open to mentoring                             │
│                                                               │
│ Tip: mention your Python project in your note.                │
│ Better matches for your goal (Data Engineer):                 │
│   Priya R. 91% · Arun K. 84%                    [ View ]      │
│                                                               │
│ Your note: [______________________________]  [ Send request ] │
└───────────────────────────────────────────────────────────────┘
```

- The score is **advice only** – the student can always send the request.
- After the alumnus accepts/declines, the outcome is stored in `connections.status`. That real outcome becomes new training data for Model B (feedback loop for retraining).

---

## 2. Requirement → where it fits

| # | Requirement | Model A – Career Path | Model B – Mentor Recommender | Files |
|---|---|---|---|---|
| 1 | Data collection & preprocessing | Alumni profiles → job role | Connection requests → accepted / declined | `ml/synth.py`, `ml/data.py` |
| 2 | Model training & evaluation | Multi-class, stratified split + 5-fold CV | Binary, time-based split, ranking metrics | `ml/train_career.py`, `ml/train_mentor.py` |
| 3 | Feature engineering & model comparison | Skills TF-IDF, dept, year, CGPA, internships | Skill overlap, same dept, mentoring flag, acceptance history | `ml/features.py` |
| 4 | Experiment tracking (MLflow) | Experiment `career-path` | Experiment `mentor-match` | MLflow UI + model registry |
| 5 | Deployment (FastAPI) | `POST /career-path` | `POST /mentors`, `POST /match` | `ml_service/main.py` |
| 6 | Monitoring, drift, retraining | Full demo | Same job, basic checks | `ml/drift.py`, `ml/retrain.py` |

### 2.1 Data collection & preprocessing

**Collection**
- Model A: `profiles` (department, skills, graduation year, job title) + new fields CGPA, internships, projects, certifications.
- Model B: `connections` (student, alumnus, status, created/responded time) joined with both profiles, plus `answers` count for forum activity.
- `ml/synth.py` generates realistic synthetic data (2,000 alumni, 500 students, 3,000 connection requests) as CSV files in `ml/data/raw/` - kept out of the app tables so the Find alumni page is not flooded with fictional people. `--drift` writes a later, shifted batch (`*_drift.csv`) for the drift demo. Real rows from MySQL are added on top in Step 1.

**Preprocessing**
- Normalise skills: lowercase, trim, merge aliases (`py`, `Python3` → `python`).
- Map free-text job titles to ~8 role classes (`SDE-2`, `Software Engineer` → Backend Developer).
- Missing values: CGPA → median, empty skills → `none`.
- Remove invalid rows (future graduation year, empty profile).
- Check class balance; use class weights if a role is rare.

### 2.2 Model training & evaluation

| | Model A | Model B |
|---|---|---|
| Split | Stratified 80/20 + 5-fold cross-validation | Time-based: older requests train, newer test |
| Metrics | Accuracy, macro F1, confusion matrix, **top-3 accuracy** | ROC-AUC, F1, **Precision@5** |

### 2.3 Feature engineering & model comparison

| Model A features | Model B features |
|---|---|
| Skills → TF-IDF / one-hot | `skill_overlap` = shared ÷ total skills |
| Department (one-hot) | `same_dept` (0/1) |
| Graduation year, CGPA band | `year_gap` |
| Internships, projects, certifications | `open_to_mentoring` |
| Skill count | `alumni_accept_rate` (past requests only – no leakage) |
| | `alumni_forum_answers`, `note_length` |

Comparison for both models:
- Logistic Regression vs Random Forest vs Gradient Boosting.
- Each with **basic vs engineered features** → proves feature engineering helped.
- Feature-importance chart per model.

### 2.4 Experiment tracking – MLflow

- Experiments: `career-path`, `mentor-match`.
- Each run logs params, metrics, confusion matrix + feature-importance images, and the model.
- Best run registered as `career-path-model@champion` / `mentor-match-model@champion`.
- Demo: MLflow UI → select runs → **Compare**.

### 2.5 Deployment – FastAPI (`ml_service/main.py`)

| Endpoint | Purpose |
|---|---|
| `POST /career-path` | Student features → top 3 roles + probabilities + skill gaps |
| `POST /mentors` | Student id + role → top 5 alumni with match % and reasons |
| `POST /match` | Student id + alumnus id → single match % and reasons (Connect screen) |
| `GET /health`, `GET /model-info` | Status and running model versions |
| `POST /reload` | Load newly promoted champion without restart |

Flask integration: new routes `POST /career/preview`, mentor section in directory, match card on the connect screen. All calls have a short timeout and a graceful fallback.

### 2.6 Monitoring, drift detection & retraining

- **Monitoring:** every prediction stored in a new `prediction_log` table (time, model, version, input features, output).
- **Drift** (`ml/drift.py`): compare recent inputs vs training data with PSI and KS-test; HTML report. Rule: PSI > 0.2 on an important feature = drift.
  - Model A demo: new batch with a surge in GenAI/LLM skills.
  - Model B: changes in `open_to_mentoring` rate and acceptance rate.
- **Retraining** (`ml/retrain.py`): drift → retrain on old + new data → challenger vs champion on recent data → promote only if better → FastAPI `/reload` → UI shows updated predictions. Decision logged in MLflow either way.

---

## 3. Architecture

```
            ┌──────────── Flask app (AlumniConnect) ────────────┐
Student ───►│ /profile  → Career Path card                      │
            │ /directory → Recommended mentors                  │
            │ /connect   → Match card                           │
            └───────────────┬───────────────────────────────────┘
                            │ HTTP (server-side, timeout + fallback)
                            ▼
            ┌──────────── FastAPI ml_service ───────────────────┐
            │ /career-path  /mentors  /match  /reload           │
            │ loads champion models from MLflow registry        │
            └───────┬───────────────────────────┬───────────────┘
                    │ logs predictions          │ loads models
                    ▼                           ▼
              MySQL prediction_log        MLflow (runs + registry)
                    │                           ▲
                    ▼                           │ register / promote
              ml/drift.py ── drift? ──► ml/retrain.py
```

---

## 4. Build order

| Step | Work |
|---|---|
| 0 | ✅ DB migration (CGPA, internships, projects, certifications, `prediction_log`) + `ml/synth.py` |
| 1 | ✅ `ml/data.py` + `ml/features.py` (preprocessing + feature engineering) |
| 2 | ✅ `ml/train_career.py` + MLflow (Model A) |
| 3 | ✅ `ml/train_mentor.py` + MLflow (Model B) |
| 4 | ✅ `ml_service/` FastAPI (port 8100) |
| 5 | Flask UI: Career Path card, Recommended mentors, Match card |
| 6 | `ml/drift.py` + `ml/retrain.py` |
| 7 | Tests + demo script |

## 5. Viva demo order

1. Synthetic data + preprocessing summary.
2. MLflow comparison screen (both experiments).
3. Basic vs engineered features + feature importance.
4. FastAPI `/docs` – live calls.
5. App: add a skill on profile → Career Path % changes → Find mentors → Connect shows match %.
6. `synth.py --drift` → `drift.py` → red drift report.
7. `retrain.py` → v2 promoted in MLflow → updated predictions in the app.

## 6. How to run

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt   # once
.\.venv\Scripts\python.exe -m ml.synth --drift                       # synthetic data
.\.venv\Scripts\python.exe -m ml.train_career                        # train + compare Model A
.\.venv\Scripts\python.exe -m ml.train_mentor                        # train + compare Model B
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///ml/mlflow.db --port 5001
.\.venv\Scripts\uvicorn.exe ml_service.main:app --host 127.0.0.1 --port 8100   # ML service (keep running)
.\.venv\Scripts\python.exe -m ml_service.demo_calls                 # example calls
```

API docs (Swagger): http://127.0.0.1:8100/docs

Open http://127.0.0.1:5001 → experiment **career-path** → tick runs → **Compare**. Charts (confusion matrix, feature importance) are under each run's **Artifacts**; the champion is under **Models → career-path-model**.

## 7. Notes

- Synthetic data is stated openly in the report; the same pipeline retrains on real data as usage grows.
- Predictions are guidance only – they never block a student from connecting.
- No personal data leaves the app; the ML service is internal and only called by Flask.
