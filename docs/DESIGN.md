# NHCE Alumni Connect - High-Level Design and Architecture

> **Living document.** Update this file in the same change as any design, page, data or
> scope change, and add a row to the Change Log.

| Item | Value |
| --- | --- |
| Status | Working prototype - simplified version running on local MySQL |
| Last updated | 2026-10-20 |
| Type | Independent academic prototype, local Windows installation |

---

## 1. Objective

Help New Horizon College of Engineering (NHCE):

- organize alumni information;
- let students discover alumni;
- support professional networking and mentorship;
- let administrators manage alumni records.

**Constraints**

- Independent academic prototype, not an official NHCE service.
- No access to NHCE's internal databases or official records is assumed.
- Demonstration data is fictional, marked "(Sample)", and never presented as real people.
- We do not claim to be the first platform of its kind (see Section 9).
- Keep it simple: few pages, each easy to explain, all working end to end.

---

## 2. Users and Roles

| Role | How the account is created | What they do |
| --- | --- | --- |
| Student | Signs up at `/student/register`, then admin approves | Ask questions, find alumni, connect on LinkedIn |
| Alumni | Signs up at `/alumni/register`, then admin approves | Answer questions, keep a professional profile, offer mentoring |
| Admin | `flask create-admin` command (no public sign-up) | Approve sign-ups, manage records, moderate the forum |

Each role has its own sign-in page (`/alumni/login`, `/student/login`, `/admin/login`).
The page decides the role; a student cannot sign in on the alumni page.

---

## 3. Pages

### 3.1 Public

| Page | Route |
| --- | --- |
| Welcome | `/` |
| Alumni sign in / create account | `/alumni/login`, `/alumni/register` |
| Student sign in / create account | `/student/login`, `/student/register` |
| Admin sign in | `/admin/login` (small link in the welcome page footer) |

### 3.2 After sign-in

| Page | Route | Student | Alumni | Admin |
| --- | --- | --- | --- | --- |
| Forum (question list, filter by topic, "unanswered") | `/forum/` | Yes | Yes (opens on unanswered) | Yes |
| Ask a question | `/forum/ask` | Yes | - | - |
| Question with conversation | `/forum/<id>` | Read; reply on **own** questions only | Read and answer any question | Read, hide or show posts |
| Find alumni (search by name, company, job, skill, department, year, mentoring) | `/alumni-directory/` | Yes | Yes | Yes |
| Alumni profile with **Connect on LinkedIn** | `/alumni-directory/<id>` | Yes | Yes | Yes |
| Connections: requests and private conversations | `/connections/` | Send requests, message after acceptance | Accept or decline, message | - |
| Private conversation | `/connections/<id>` | Only the two people in it | Only the two people in it | No access |
| My profile | `/profile` | Yes | Yes | - |
| Dashboard (counts, pending sign-ups, approve/reject) | `/admin/` | - | - | Yes |
| Members (list, edit record, activate/deactivate) | `/admin/members` | - | - | Yes |
| Departments | `/admin/departments` | - | - | Yes |

**Rules**

- New accounts must be approved by an admin. Until then, the member can only edit "My profile".
- Students see alumni profiles only; student profiles are visible only to admins.
- Only approved, active alumni appear in Find alumni.
- Email addresses are never shown to other members.
- Alumni decide whether students can reach them on LinkedIn: the **Connect on LinkedIn** button
  appears only if the alumni has added a link **and** ticked "Let students connect with me on LinkedIn".
- Mentorship happens through forum conversations, private connections, the "Open to mentoring" badge and LinkedIn.
- **Connect with alumni:** on an alumni profile a student writes a short introduction and sends a
  request. The alumni sees it under Connections (with a "new" badge) and accepts or declines.
  After acceptance a private message box opens for just those two people. A student can send one
  request per alumni; a declined request cannot be re-sent.
- All dates and times are stored in UTC and shown in India Standard Time.
- A question counts as "unanswered" until an alumni replies; the student's own follow-ups do not count.
- Replies are labelled "Alumni" (name links to their profile) or "Student who asked".

Forum topics: Careers, Higher studies, Internships, Placements, Projects, Other.

---

## 4. Architecture

```mermaid
flowchart LR
    Browser["Web browser<br/>HTML pages and forms"] -->|HTTP, 127.0.0.1:5000| App
    subgraph App["Flask application (alumni_connect)"]
        Pages["Page modules<br/>auth, forum, directory, connections, profile, admin"] --> Models["models.py<br/>SQLAlchemy tables"]
        Pages --> Templates["Jinja templates + CSS"]
        Access["access.py<br/>who can open which page"] --> Pages
    end
    Models -->|PyMySQL| MySQL[("MySQL 8.4<br/>nhce_alumni_connect")]
    CLI["Flask commands<br/>create-admin, seed-sample"] --> Models
```

- **One server-rendered Flask app.** No separate frontend, JavaScript framework, cloud
  service or Docker.
- **One file per area.** Each page module holds its routes and the small amount of logic
  they need, so each file can be explained on its own.
- `create_app()` in `alumni_connect/__init__.py` wires everything together.

### 4.1 Technology

| Layer | Technology |
| --- | --- |
| Language | Python 3.12 |
| Web framework | Flask, Jinja2 templates |
| Forms and CSRF protection | Flask-WTF / WTForms |
| Sign-in | Flask-Login; passwords hashed with Werkzeug |
| Database access | Flask-SQLAlchemy with PyMySQL |
| Schema migrations | Flask-Migrate (Alembic) |
| Database | MySQL Community Server 8.4 (local Windows service) |
| Tests | pytest, using a temporary in-memory database |

### 4.2 Source layout

```text
alumni_connect/
  __init__.py     create_app(): settings, extensions, pages, error pages, security headers
  config.py       reads database settings and SECRET_KEY from .env
  extensions.py   database, migrations, sign-in manager, CSRF protection
  models.py       User, Profile, Department, Question, Answer
  forms.py        all forms, including LinkedIn link validation
  access.py       member_required, role_required, admin_required
  auth.py         sign in, create account, sign out
  forum.py        questions, answers, hide/show
  connections.py  connection requests, accept/decline, private messages
  directory.py    find alumni, alumni profile
  profile.py      my profile
  admin.py        dashboard, approvals, members, departments
  cli.py          check-db, create-admin, reset-password, seed-sample
  main/           welcome page
  templates/      one template per page
  static/css/     site.css (welcome), work.css (all other pages)
  static/images/  students.jpg, alumni.jpg, admin.jpg (free-licence stock photos, see Change Log)
ml/               career-path and mentor-match ML feature (see docs/ML_CAREER_MENTOR_PLAN.md)
  catalog.py      departments, career roles, skills and their alternative spellings
  synth.py        fictional training data -> ml/data/raw/*.csv (git-ignored)
  data.py         data collection (CSV + app alumni from MySQL) and cleaning
  features.py     feature engineering (basic vs engineered feature sets)
  tracking.py     MLflow setup: ml/mlflow.db + ml/mlartifacts/ (git-ignored), champion alias
  train_career.py career-path model: 3 algorithms x 2 feature sets, logged to MLflow
  train_mentor.py mentor-match model: same comparison, time-based split, ROC-AUC
  reporting.py    charts (confusion matrix, ROC, feature importance) and model logging
ml_service/       FastAPI prediction service (port 8100): /career-path, /mentors, /match, /health, /reload
  schemas.py      request/response models with validation limits
  demo_calls.py   example client that calls the running service
requirements-ml.txt  extra packages for ml/ (pandas, scikit-learn, mlflow, matplotlib)
migrations/       database schema history
scripts/          setup_database.py (one-time MySQL setup), db_backup.py (backup/restore)
backups/          database backup files (.sql)
tests/            91 automated tests
docs/DESIGN.md    this document
docs/GUIDE.md     accounts, database access, backup and restore
```

---

## 5. Data Model

```mermaid
erDiagram
    USERS ||--|| PROFILES : has
    DEPARTMENTS ||--o{ PROFILES : groups
    USERS ||--o{ QUESTIONS : asks
    QUESTIONS ||--o{ ANSWERS : receives
    USERS ||--o{ ANSWERS : writes
    USERS ||--o{ CONNECTIONS : "requests (student) / accepts (alumni)"
    CONNECTIONS ||--o{ MESSAGES : contains
    USERS ||--o{ MESSAGES : sends
```

| Table | Columns |
| --- | --- |
| `users` | id, email (unique), password_hash, role, is_approved, is_active, is_sample, created_at |
| `profiles` | id, user_id, full_name, department_id, graduation_year, company, job_title, skills, bio, linkedin_url, show_linkedin, open_to_mentoring, cgpa, internships, projects, certifications |
| `departments` | id, name (unique) |
| `questions` | id, author_id, title, body, topic, is_hidden, created_at |
| `answers` | id, question_id, author_id, body, is_hidden, created_at |
| `connections` | id, student_id, alumni_id (pair is unique), note, status (pending/accepted/declined), created_at, responded_at |
| `messages` | id, connection_id, sender_id, body, created_at |
| `prediction_log` | id, created_at, model_name, model_version, user_id, features (JSON), output (JSON) - every ML prediction, used for drift monitoring |

Admins have a `users` row but no profile. Company, job title, LinkedIn and mentoring are
filled in by alumni only.

---

## 6. Key Flows

### 6.1 Sign-up and approval

```mermaid
sequenceDiagram
    actor M as Student or Alumni
    participant App
    actor A as Admin
    M->>App: Create account (name, email, password)
    App-->>M: Account saved, waiting for approval
    M->>App: Sign in, complete My profile
    A->>App: Approve (or reject, which removes the sign-up)
    M->>App: Use forum and Find alumni
```

### 6.2 Question, answer, connect

```mermaid
sequenceDiagram
    actor S as Student
    actor Al as Alumni
    participant App
    S->>App: Ask question (topic, title, details)
    Al->>App: Open forum - sees unanswered questions first
    Al->>App: Post answer
    S->>App: Reply with a follow-up question or thanks
    Al->>App: Reply again
    S->>App: Open alumni profile
    S->>App: Click "Connect", write an introduction
    Al->>App: Sees "1 new" under Connections, clicks Accept
    S-->>Al: Private messages (only these two can see them)
    S->>S: Optionally "Connect on LinkedIn" if the alumni shared it
```

---

## 7. Security

| Protection | How |
| --- | --- |
| Passwords | Hashed with Werkzeug; never stored or shown in plain text. Minimum 8 characters |
| Forms | CSRF token on every form; nothing changes through a simple link click |
| Page access | Checked on the server for every request (`access.py`), not just hidden menus |
| Wrong-role sign-in | Rejected with the same message as a wrong password |
| User text | Shown as plain text; HTML is escaped by Jinja |
| LinkedIn links | Only `https://...linkedin.com/in/...`; shown only when the alumni opts in (`show_linkedin`, off by default); opened with `rel="noopener noreferrer"`; the server never fetches them |
| Redirects after sign-in | Only to pages on this site |
| Private messages | Only the student and alumni in an accepted connection can read or send; everyone else, including admins, gets "not found" |
| Browser headers | Content Security Policy, no framing, no MIME sniffing |
| Secrets | Database password and `SECRET_KEY` only in the private `.env` file (ignored by git) |
| Database account | `alumni_app` can only access the `nhce_alumni_connect` database |

---

## 8. Sample (Fictional) Data

- Loaded only with `flask seed-sample`; never by migrations or on start-up.
- 5 alumni, 3 students, 4 departments and 5 questions: 3 with two-way conversations
  (alumni answers plus student follow-ups) and 2 left unanswered for the alumni queue.
- 1 accepted private conversation and 1 connection request waiting for the alumni.
- Every name ends with "(Sample)"; companies are named "Sample ..."; emails follow
  `sample.<role><number>@example.com`, skipping any address already in use.
- No LinkedIn links, so nothing points to a real person.
- The command asks for one password for all sample accounts (typed privately).
- Runs only once and never deletes or changes existing records.

---

## 9. Possible Improvements Over Typical Alumni Portals

What this prototype does:

- Questions organised by topic, with an "unanswered" view so alumni see where help is needed.
- "Open to mentoring" filter so students find willing alumni quickly.
- Admin approval of sign-ups to reduce fake profiles.
- Connection requests that the alumni must accept before private messaging opens, so alumni control who contacts them.

Future improvements (not built, to keep the prototype simple):

- Limit repeated failed sign-in attempts.
- Password reset by email (today an admin runs `flask reset-password`).
- Audit log of admin actions.
- Email notifications when a question is answered or a connection request arrives.
- Let users report or block a private conversation (admins cannot read private messages today).
- Upvotes or "accepted answer" on forum answers.

---

## 10. Running the App

See README.md for step-by-step commands. Summary:

1. MySQL 8.4 running locally (service `MySQL84`, port 3306, not exposed through the firewall).
2. `python scripts/setup_database.py` once - creates the database, the `alumni_app` account and `.env`.
3. `flask db upgrade` - creates the tables.
4. `flask create-admin` and, optionally, `flask seed-sample`.
5. `flask run --host 127.0.0.1 --port 5000`.

---

## 11. Current Status (2026-10-20)

| Area | Status |
| --- | --- |
| Welcome, sign-in and sign-up pages | Done |
| Forum: ask, answer, student follow-ups, topics, unanswered view, admin hide/show | Done |
| Connect with alumni: request, accept/decline, private messages | Done |
| Find alumni and alumni profile with LinkedIn | Done |
| My profile (alumni and student versions) | Done |
| Admin: approvals, members, edit record, deactivate, departments | Done |
| MySQL database and tables | Done (migration `4db19f7303c5` applied) |
| Automated tests | 57 passed |
| End-to-end check on MySQL (sign up, approval gate, sign in, ask, find alumni) | Passed; test records removed |
| Admin account | Created: `admin@example.com` (change its password with `flask reset-password`) |
| Sample data | Loaded: 5 alumni (`sample.alumni1`-`5`), 3 students (`sample.student2`-`4`), 5 questions with conversations, 1 accepted private conversation (Karthik - Asha) and 1 pending request (Sneha - Vikram) |
| App running | http://127.0.0.1:5000 |

---

## 12. Decisions

| # | Question | Decision |
| --- | --- | --- |
| 1 | Keep events, jobs, announcements, resources, connection map, analytics? | Removed (2026-10-19) |
| 2 | Do sign-ups need admin approval? | Yes (2026-10-19) |
| 3 | Can students see other students' profiles? | No, alumni profiles only (2026-10-19) |
| 4 | Local MySQL or Supabase? | Local MySQL 8.4 (2026-10-20) |
| 5 | How complex should the code be? | Simplified: no review states, version locking, audit log or session tables (2026-10-20) |
| 6 | Should Find alumni require alumni to opt in? | No - every approved alumni is listed; email stays hidden (2026-10-20) |
| 7 | Can students reply in the forum? | Yes, but only on their own question, for follow-ups (2026-10-20) |
| 8 | Who decides whether students can connect on LinkedIn? | The alumni, with a profile tick box; off by default (2026-10-20) |
| 9 | How do students contact an alumni directly? | "Connect" request with an introduction; private messages open only after the alumni accepts (2026-10-20) |

---

## Change Log

| Date | Change |
| --- | --- |
| 2026-10-19 | Created document: simplified forum-based design, architecture, data model, security, sample-data rules, status and open decisions. |
| 2026-10-20 | Applied decisions 1-3. Deleted removed-feature code; kept "Open to mentoring". |
| 2026-10-20 | Chose local MySQL 8.4.13. Added `scripts/setup_database.py`; database, app account and `.env` created; connection check passed. |
| 2026-10-20 | Rewrote the app in simplified form (one file per area, ~5 tables). Built the forum, alumni search with LinkedIn, profiles, admin pages, sample-data command and 46 tests. Created tables with migration `4db19f7303c5`. Passed an end-to-end check on MySQL. Removed the read-only preview mode. |
| 2026-10-20 | Clarified the "waiting for approval" message on My profile: explains that Forum and Find alumni open after approval and how to sign out. |
| 2026-10-20 | Added an "Admin sign in" link to the welcome page footer. Created the first admin account (`admin@example.com`) on request. |
| 2026-10-20 | Forum became two-way: students can post follow-ups on their own questions; replies are labelled by role; "unanswered" means no alumni reply. Sample data expanded to 3 students and 5 questions with conversations; sample emails skip addresses already in use. Loaded sample data into MySQL. 48 tests pass. |
| 2026-10-20 | Added `profiles.show_linkedin` (migration `046bb19cdda9`): alumni choose whether students see their LinkedIn link. Browser-checked the full student journey. Removed the "You have signed out" message that appeared late on the next page. 49 tests. |
| 2026-10-20 | Added Connect with alumni: `connections` and `messages` tables (migration `230154df0ee0`), request/accept/decline, private message box, "new" badge for alumni. Added sample connections. Times now shown in India Standard Time. Browser-checked request, accept and two-way messaging. 57 tests. |
| 2026-10-20 | Added `scripts/db_backup.py` (backup/restore with mysqldump; password kept off the command line). Took backup `backups/nhce_alumni_connect_20261020_1844.sql` and verified restore. Added `docs/GUIDE.md` (accounts, database access, backup/restore). Welcome page: large orange ALUMNI and teal STUDENTS labels; more colour across the site (layout unchanged). Deleted the browser-check test question. |
| 2026-10-20 | Brand mark changed from "ac." to "AC" (Alumni Connect); welcome tagline changed from "THE ALUMNI COMMUNITY" to "WHERE STUDENTS MEET ALUMNI". |
| 2026-10-20 | Welcome tagline replaced with an italic quote in normal case: “Every alumnus was once a student. Every student has one to learn from.” |
| 2026-10-20 | Added `docs/RUN_ON_ANOTHER_COMPUTER.md`: how to zip the project, prerequisites (Python 3.12, MySQL 8.4), installation steps, data restore and the run command for a new computer. |
| 2026-10-20 | Removed the "AC" mark from the welcome page. Switched to a vibrant colour scheme (purple-pink-orange brand gradient, yellow highlights, orange alumni, teal students) on all pages; layout unchanged. |
| 2026-10-20 | Replaced the multicolour scheme with a bright blue scheme on all pages (navy-to-cyan brand panel, cyan highlights, royal blue for alumni, ocean blue for students, blue menu bar, blue buttons and cards). Removed the "AC" mark from the signed-in header too. |
| 2026-10-20 | Added stock photos (no NHCE images, no real students): welcome page Alumni/Students cards and the sign-in side panels. `students.jpg` - Pexels photo 15598638 by Sanket Mishra (Pexels Licence); `alumni.jpg` - Pexels photo 37410978, graduates from behind (Pexels Licence); `admin.jpg` - "Person writing in notebook while using laptop at a modern workspace" by Shixart1985, Wikimedia Commons, CC BY 2.0 (credited on the admin sign-in page). Stored locally; the site loads no outside images. 58 tests. |
| 2026-10-20 | Admin picture changed to a chess king standing between rows of pawns (Pexels photo 4038395, Pexels Licence, no credit required) on the admin sign-in page and as a small round icon beside "Admin sign in" on the welcome page. Removed the old CC BY office photo and its credit line. |
| 2026-11-13 | ML feature Step 0 (plan: `docs/ML_CAREER_MENTOR_PLAN.md`). Migration `7c3f9a1d5e2b`: `profiles.cgpa`, `internships`, `projects`, `certifications` (career-path model inputs, not yet on the profile form) and new `prediction_log` table. Added `ml/catalog.py` and `ml/synth.py`: fictional training data written to git-ignored CSV files in `ml/data/raw/` (2,000 alumni, 500 students, 3,000 connection requests, plus a shifted "drift" batch), so the app's own tables and the Find alumni page are not flooded. Backup `nhce_alumni_connect_20261113_2131.sql` taken before applying the migration to MySQL. 66 tests. |
| 2026-11-13 | ML feature Steps 1-2. Installed `requirements-ml.txt` (pandas 3.1, scikit-learn 1.9, MLflow 3.18, matplotlib; app package versions unchanged). Added `ml/data.py` (collects synthetic CSV + real approved alumni from MySQL; normalises skill spellings, maps job titles to 9 roles, drops impossible years/empty profiles/unknown titles), `ml/features.py`, `ml/tracking.py` and `ml/train_career.py`. First run: 1,969 clean rows; macro F1 basic features ~0.24 vs engineered ~0.90-0.92; Random Forest registered as `career-path-model` v1 (champion). Models saved with MLflow's skops format; only our own reviewed types are trusted. 76 tests. |
| 2026-11-14 | ML feature Step 3: `ml/train_mentor.py` (mentor-match model) and shared `ml/reporting.py`. `ml/data.py` joins answered connection requests with both profiles and adds each alumnus's acceptance history counted only from answers given before the request (no future leakage). Time-based split (older 80% train, newer 20% test). First run on 2,825 requests: ROC-AUC basic 0.66-0.71 vs engineered 0.72-0.74; Logistic Regression registered as `mentor-match-model` v1 (champion). 80 tests. |
| 2026-11-14 | ML feature Step 4: FastAPI service `ml_service/` on 127.0.0.1:8100 (port 8000 is taken by another program on this PC). Loads both `@champion` models from MLflow at start-up; `/reload` picks up new champions. Stateless: the caller sends student/alumni profiles. Every served prediction is written to `prediction_log` in MySQL (failures never block a prediction). Input limits enforced by Pydantic; optional `ML_SERVICE_API_KEY` header check. Live check: CSE student with Python/SQL/Spark/Airflow -> Data Engineer 82%, best skill to add "data warehousing" (+12%). 91 tests. |
| 2026-11-14 | Visual refresh, layout unchanged (CSS only): replaced the bright blue scheme with sober neutrals (warm off-white pages, dark-ink brand panels and menu bar) and vivid violet-pink-orange accents on highlights only (top bar, gradient headings, buttons, active-menu underline, card edges, link underlines, focus rings, score bars). Added smooth page-to-page fade/slide transitions (cross-document View Transitions in Chrome/Edge, fade-in fallback elsewhere), hover lift on buttons and cards, and smooth in-page scrolling; all motion is off when the user prefers reduced motion. 119 tests. |
| 2026-11-14 | "Vibe" polish, layout unchanged. Haikei-style layered SVG backgrounds drawn for this project (`static/images/bg/waves.svg` behind every page, `peaks.svg` at the foot of the dark brand panels) plus slowly drifting blurred gradient blobs. New `static/js/motion.js` (loaded from `base.html`, same-origin so the CSP is unchanged): staggered scroll-reveal of headings, sections and cards (with a safety timer so content is never left hidden), a sliding gradient pill in the main menu, magnetic primary buttons, a cursor-following spotlight on cards, and a soft cursor glow. Menu bar is now sticky frosted glass; buttons get a light sweep on hover; brand headings shimmer. Reduced-motion users get none of the animation; touch devices skip the pointer effects. |
| 2026-11-14 | Page change is now a slide-and-dissolve: the old page slides left, blurs and fades while the new page slides in from the right and sharpens (520 ms). Going back (Back button or swipe) slides the opposite way. `motion.js` now loads without `defer` so it can mark back navigations before the first paint. |
| 2026-11-14 | Added **Buddy**, an AI chat assistant shown as a small animated robot-dog button in the bottom-right corner of every page (`components/buddy.html`, `static/js/assistant.js`, `alumni_connect/assistant.py`, `POST /assistant/chat`, CSRF-protected). Uses OpenAI (`OPENAI_API_KEY`, optional `OPENAI_MODEL`, default `gpt-4o-mini`) or Azure OpenAI (`AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT`) from `.env`; no new packages. The LLM answers only through read-only tools limited by who is chatting: visitors get the site guide; pending members also get their own profile; alumni also get alumni search; students also get career path and mentor matches from the existing ML models (percentages are never made up by the LLM); admin gets the site guide, alumni search and pending approvals. Tool results contain no emails. Chat history stays in the browser tab (sessionStorage, last 12 messages) and is not stored on the server; 20 messages per 10 minutes per user/IP; replies rendered as plain text. The panel tells users that messages and looked-up profile details go to OpenAI. 128 tests. |
| 2026-11-14 | Buddy can now answer any question about the site. New `alumni_connect/help_topics.py`: about 40 help topics written from how each page actually behaves (joining, sign-in problems, passwords, approval, profile fields, skills, career path, match %, mentors, connection requests and statuses, messages, forum asking/answering/follow-ups/topics, hidden posts, LinkedIn, errors such as "form expired"/404/403, privacy, and admin tasks), each limited to the roles it applies to. The LLM gets a `search_help` tool and is told to always give step-by-step solutions with page links. **Built-in mode:** with no OpenAI key, or if the AI service fails, Buddy still answers: greetings, live lookups (profile review, career path, mentor list, "who knows X" alumni search, pending approvals for admin) and the best-matching help topics, falling back to the user's site guide plus "contact the site admin". The panel note reflects which mode is active. 142 tests. |
| 2026-11-14 | **Phase 1 - live site.** Backup `nhce_alumni_connect_20261114_1619.sql`, then migration `8a1d2c3e4f50`: `users.email_verified` (existing accounts = verified) and a `notifications` table. **Email** (`alumni_connect/mail.py`): SMTP with STARTTLS when `MAIL_SERVER`/`MAIL_PORT`/`MAIL_USERNAME`/`MAIL_PASSWORD`/`MAIL_FROM` are set in `.env` (sent in a background thread), otherwise saved as `.eml` files in `instance/outbox/`. Email links use `SITE_URL` (default `http://127.0.0.1:5000`), never the request Host header. **Accounts:** new sign-ups must confirm their email (signed link, 3 days); "Resend confirmation email"; self-service **Forgot password** (signed link, 1 hour, stops working once the password changes); both forms give the same reply whether or not the email exists. **Notifications** (`alumni_connect/notifications.py`): stored in-app and (mostly) emailed for a reply to your question, a student follow-up on a question you answered, a connection request, request accepted/declined, a new message (in-app only) and account approval; bell with unread count in the header; `/notifications/` page with mark-all-read. **Live updates over WebSockets** (`flask-sock` 0.7.0, `/ws`): same-origin check, in-process hub (one Flask process); the bell count and pop-up toasts update instantly and chat messages appear in real time without reloading (falls back to reload if the socket is down). CSP adds `connect-src` for the same host's `ws://`/`wss://`. Buddy's help topics cover the new features. |
| 2026-11-14 | **Profile matching through Buddy** (`alumni_connect/matching.py`, no new packages or tables). Similarity score 0-100% per student/alumnus pair: shared skills (55%, using the ML catalog's skill spellings), word overlap in job title/bio/skills (25%), same department (15%), open to mentoring (5%), with plain-language reasons. Buddy tool `match_profiles` + built-in mode: students ask "Match me with similar alumni" (top 5 approved alumni with similarity %, reasons, profile links, plus the ML mentor-match chance of acceptance when the ML service is up); alumni ask "Questions that match my skills" (unanswered forum questions ranked by fit). Student profiles are never shown to alumni. **Automatic matching** on admin approval: a newly approved student gets a notification with their top 3 alumni matches; a newly approved alumnus triggers a notification to students whose profiles are at least 45% similar (up to 20, in-app only). New Buddy chips and a help topic explain it. 160 tests. |
| 2026-11-14 | **Phase 2 - jobs, events, forum votes.** Backup `nhce_alumni_connect_20261114_1846.sql`, then migration `9b2e3d4f5a61`: tables `jobs`, `events`, `event_rsvps`, `answer_votes`, and `answers.is_accepted`. **Jobs & internships** (`alumni_connect/jobs.py`, `/jobs/`): approved alumni and the admin post openings (title, company, type, location, skills wanted, description, optional https-only application link, deadline); search/filter; closed and expired openings hidden by default; poster or admin can edit/close; admin can hide. Students see "Your fit %" (share of wanted skills they have), and when a job is posted, students covering at least half of its skills are notified (in-app, up to 50). Without an application link, students are pointed to the poster's profile to connect. **Events** (`alumni_connect/events.py`, `/events/`): alumni/admin host events (India time, stored UTC; future times only), optional seat limit and https online link shown only to people who RSVP; RSVP toggle with capacity check; host notified of RSVPs; editing notifies attendees and cancelling notifies them by email too; upcoming/past lists. **Forum:** "Helpful" upvotes on alumni replies (toggle, no self-votes, not admin) and the asking student can mark one alumni reply as "the answer that helped" (green tick, "Answered" tag in the list, alumnus notified by email). **Buddy:** new tools `find_jobs` (ranked by fit for students) and `upcoming_events`, built-in answers for "show me jobs/internships" and "upcoming events", and help topics for jobs, posting, events and votes. New nav items Jobs and Events. CLI `seed-sample-extras` adds 3 fictional sample jobs and 2 sample events (labelled "(Sample)"). |
| 2026-11-14 | **Phase 3 - sessions, home feed, photos.** Backup `nhce_alumni_connect_20261114_1913.sql`, then migration `a3c4d5e6f702`: `profiles.photo` and table `mentor_slots`. Added `Pillow==13.0.0` to `requirements.txt`; upload limit raised to 3 MB. **Mentoring sessions** (`alumni_connect/sessions.py`, `/sessions/`): alumni offer time slots (India time, at least 30 min ahead, 15-120 min, optional https meeting link, max 30 open); students see open times from approved alumni ranked by profile similarity (also on each alumnus's profile), book one with a topic (max 3 upcoming), and both get a notification plus an email with a calendar invite (`.ics`); the meeting link is shown only to the booked student; the student can cancel (time reopens, alumnus notified) and the alumnus can remove/cancel (student notified by email). **Home feed** (`alumni_connect/feed.py`, `/feed/`): the new landing page after sign-in for students and alumni (admin still goes to the dashboard): latest visible questions, alumni answers (incl. accepted), open jobs, upcoming events and new alumni, plus a "for you" panel (students: top 3 similar alumni and jobs that fit; alumni: questions that fit their skills and pending requests; both: upcoming sessions). **Profile photos** (`alumni_connect/photos.py`): upload on My profile (JPG/PNG/WebP, max 2 MB, pixel-count limit), verified and re-encoded with Pillow to a 400x400 JPEG under a random name in `instance/uploads/avatars/` (strips EXIF such as GPS), served only to signed-in users; remove option deletes the file; initials shown when there is no photo. Avatars appear in the header, Home, alumni profiles and Sessions. Nav adds Home and Sessions. Buddy help topics cover sessions, Home and photos. 162 tests (excluding the slow ML training/monitoring suites). |
| 2026-11-14 | Fix: Buddy showed "Something went wrong" when a page had been open longer than the 1-hour form security token (server returned 400 "form expired"). New `GET /assistant/token` returns a fresh token; the chat panel retries once with it automatically. |
| 2026-11-14 | Buddy built-in mode understands casual and misspelt questions: chat shorthand is expanded (u, ur, pls, alum/alumini) and typos of key words are corrected (e.g. "alumin" -> "alumni") before intent detection. Matching intent now also catches requests such as "get me a good alumni profile to match mine" or "suggest some alumni for me". Alumni asking for matches now get the most similar fellow alumni (questions that fit their skills on request). |
| 2026-11-14 | **Buddy answers any question.** Routing: greetings and live lookups (matches, jobs, events, career path, mentors, profile review, approvals, alumni search) are answered instantly from site data; everything else - site how-to/problems and general questions on careers, interviews, studies, technology - goes to a language model. Provider order: Azure OpenAI or OpenAI key if set (full tool calling), otherwise the **local Ollama model** (`OLLAMA_URL` default `http://127.0.0.1:11434`, `OLLAMA_MODEL` default `qwen3:8b`; nothing leaves the machine), otherwise built-in help. For the local model the matching help topics and the user's site guide are put in the prompt (one call, no tools) because small local models call tools slowly and unreliably; thinking mode is off; 150 s timeout. Replies are cleaned to plain text and any page path that isn't a real route is removed (stops invented links). The chat note shows which brain is used; a "still thinking" hint appears after 5 s. If the model fails, Buddy falls back to the built-in answer. Measured on this laptop's CPU: 60-85 s per local answer. |
| 2026-11-15 | **Public demo link.** For the college mini-project the site is shared from this laptop through a free Cloudflare quick tunnel (`instance/tools/cloudflared.exe`, official signed download, no install or account). New setting `BEHIND_PROXY=1` (off by default) applies Werkzeug `ProxyFix` so the app sees each visitor's real IP (per-visitor Buddy rate limits) and https. Start: website with `BEHIND_PROXY=1`, then `cloudflared tunnel --url http://127.0.0.1:5000`; the https address changes on every tunnel start and works only while the laptop is on. Paid Azure hosting was considered and deferred. |
| 2026-11-15 | **Demo sign-up switches** (env vars, read at start-up; defaults keep the secure behaviour): `REQUIRE_EMAIL_VERIFICATION=0` lets new sign-ups in without the email link (and lets older unconfirmed accounts sign in); `AUTO_APPROVE_SIGNUPS=1` approves new students and alumni immediately. When verification is off, a new user is signed in straight after registering and taken to My profile. Duplicate emails are still rejected. Used for the public demo link so any number of student and alumni accounts can be created. The demo link runs with `REQUIRE_EMAIL_VERIFICATION=0` only; admin approval stays required (auto-approve was briefly on, no accounts were created in that window). |
| 2026-11-15 | **Switched to real members.** New CLI `remove-sample` deletes every `is_sample` account and everything it owns (forum questions/answers and votes on them, private connections and messages, events and RSVPs, jobs, offered session slots, notifications, profile photos); real alumni's slots booked by a sample student are reopened and prediction logs are kept without the user link. Backup `nhce_alumni_connect_20261115_1011.sql`, then run on MySQL: removed 8 sample accounts, 11 answers, 5 questions, 6 messages, 3 connections, 2 events, 3 jobs, 1 RSVP, 1 notification. Kept: admin, departments, "Test" and Rathika. Real people sign up themselves; the admin approves them. `docs/GUIDE.md` no longer lists the sample accounts and passwords. |
| 2026-11-15 | **Move to another laptop.** New `scripts/setup_new_laptop.ps1` (one-time: checks Python 3.12 and MySQL, creates `.venv` with app + ML packages, runs `setup_database.py`, restores the newest backup, `db upgrade`, pulls `qwen3:8b` if Ollama is installed, downloads and signature-checks `cloudflared.exe`) and `start_alumni_connect.bat` -> `scripts/start_all.ps1` (starts MySQL, Ollama, the ML service, the website with `BEHIND_PROXY=1` and `REQUIRE_EMAIL_VERIFICATION=0`, and a quick tunnel; prints and saves the public link to `instance/public_link.txt`). `docs/RUN_ON_ANOTHER_COMPUTER.md` rewritten. The project must sit at `C:\Applications\AluminiConnect` because MLflow stored absolute model paths (retrain steps documented otherwise). Zip made with backup `nhce_alumni_connect_20261115_1035.sql`; excludes `.venv`, `.env`, caches and `instance` except `uploads`. |
| 2026-11-15 | **College documents.** `scripts/make_viva_pdf.py` -> `docs/Viva_QA_NHCE_Alumni_Connect.pdf` (2-line viva answers incl. database and SQL). `scripts/make_report.py` (needs `python-docx`, not in requirements) -> `docs/Mini_Project_Report_NHCE_Alumni_Connect.docx` following the NHCE Mini Project-I template (Times New Roman 16/14/12 pt, chapters 1-6, references); figures drawn into `instance/report_figs`. All result numbers come from MLflow runs and `ml/reports/latest_drift.json`; names, USN, guide and screenshots are left as placeholders. |
| 2026-11-15 | **Faster Buddy and real emails.** Buddy can use Google Gemini (`GEMINI_API_KEY`, optional `GEMINI_MODEL`, default `gemini-flash-latest`) through its OpenAI-compatible endpoint with `reasoning_effort=minimal`; order is Azure OpenAI, OpenAI, Gemini, then local Ollama. The chat note names Gemini when it is used. Email links now use `SITE_URL`, else the tunnel link saved in `instance/public_link.txt` (accepted only if it is a `https://*.trycloudflare.com` address), else 127.0.0.1. Gmail sending uses the existing `MAIL_*` settings (App password); new `flask send-test-email ADDRESS` sends one email at once and reports the error. Checked hosting: PythonAnywhere free accounts made after 2026-01-15 have no MySQL, 512 MB disk and HTTPS-only internet (no SMTP), so they cannot run this app. |
| 2026-11-15 | **Named link through Netlify.** A Netlify site forwards every path to the tunnel with a `200!` rewrite (`instance/netlify_redirect/_redirects`), so the address bar keeps the netlify.app name. New `PUBLIC_HOSTS` setting (comma list in `.env`): when set, Flask-WTF's strict referrer check is replaced by one that accepts the request host or a listed name, and the WebSocket origin check accepts the same names. All non-static responses now send `Cache-Control: private, no-store` so a forwarding CDN never shares one member's page with another. Limits through Netlify: requests over 26 s time out (local-model Buddy answers), and live WebSocket updates fall back to page refresh. |
| 2026-11-15 | **Sample data back for the demo.** Backup `nhce_alumni_connect_20261115_1342.sql`, then `seed-sample` and `seed-sample-extras`: 5 sample alumni, 3 sample students, 5 forum questions with replies, 2 connections, 3 jobs, 2 events (all fictional, "(Sample)" in names, example.com emails). Exported to `docs/sample_data/` (`sample_members.csv`, `sample_questions.csv`, `sample_jobs.csv`, `sample_events.csv`); the shared demo password is not stored in the CSVs. Remove later with `flask remove-sample`. |
| 2026-11-15 | **Report on the department template.** `scripts/make_report.py` now fills `docs/report_template.docx` (copy of the NHCE "Mini Project report Sample") instead of a blank document: keeps its logos and title/certificate/acknowledgement pages, puts an empty Name/USN table on the title page, blanks the student/USN in the certificate, and adds abstract (225 words), contents, list of tables, list of figures, chapters 1-6 and references. Formatting per template: Times New Roman, chapter titles 16 pt bold, numbered subheadings 14 pt bold, text 12 pt. Footer page numbers: none on the title page, roman on front pages, 1, 2, 3 from Chapter 1 (separate section); contents tables use PAGEREF fields to bookmarks, filled by Word (`Fields.Update`). Literature survey switched to ten 2019-2024 journal papers. New `scripts/report_screenshots.py` (Playwright + installed Edge; passwords from env vars) captures 9 screenshots of the running site with sample data. Dev-only tools installed in `.venv`, not in requirements: python-docx, playwright, pypdf. |
| 2026-11-15 | Report literature survey replaced with ten 2020-2025 papers on digital alumni data management and engagement platforms, each checked in Crossref and OpenAlex (title, journal, volume, pages, DOI); DOIs added to the references. Search results kept in `instance/alumni_papers*.json`. |
