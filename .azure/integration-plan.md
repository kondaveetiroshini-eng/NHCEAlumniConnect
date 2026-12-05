# Application Integration Handoff - 2026-10-19

## Latest UI And Runtime Correction

- User requested colours/background only; preserve the original two-panel layout.
	The added masthead/full-width hero was reverted. Do not reintroduce that redesign.
- Database setup is on hold at the user's request. Do not install or provision it
	merely to fix public page rendering.
- Port 5000 now runs the explicit read-only factory `alumni_connect:create_preview_app`.
	It replaces the obsolete inline welcome-only process that caused login 404s.
- All public role login/register pages return HTTP 200 with a DB-pending notice.
- This preview blocks database connections and mutations. No real accounts or
	session authentication are supported; integration must use `create_app`.
- Restart command and recent focused test results are in README/docs/VERIFICATION.md.

## Current Scope And Evidence

- The full plan was explicitly approved by the user: "I approve the plan."
	Its In Progress status is a continuation, not a request for renewed planning.
- Latest request: "pleasecomplete as soon as possible with databse access and dummy data inseert".
	Dummy data is newly requested, superseding the user's earlier no-demo-data preference.
	No records have been inserted. Treat any demo-data operation separately from migrations;
	use fictional records and hidden password prompts, never overwrite existing records.
- All 12 application blueprints registered, including new auth/account routes.
- Unit gate: 448 passed; compileall exit 0; editor diagnostics clean.
- Actual MySQL integration, migrations, concurrency, browser E2E and packaging: NOT DONE.
- check-db currently fails before connecting: all six DB_*/SECRET_KEY required values missing.
- No MySQL/MariaDB Windows service found; manually started/remote server not ruled out.
- Preserve existing port-5000 UI-only preview; it is not evidence of persistence.

## Backend And Frontend

- One root Flask/Jinja service, factory `alumni_connect:create_app`; native Windows only.
- Backend folder: `.`; frontend: `alumni_connect/templates` and `alumni_connect/static`.
- Dependencies: `.venv/Scripts/python.exe -m pip install -r requirements-dev.txt`.
- Build: `.venv/Scripts/python.exe -m compileall -q alumni_connect`.
- Unit command: `.venv/Scripts/python.exe -m pytest -m "not integration and not e2e" -q`.
- Run after private config/migrations: `.venv/Scripts/python.exe -m flask --app alumni_connect:create_app run --host 127.0.0.1 --port 5001`.
- No Node/npm, SPA, Docker, Azure services, external runtime APIs, uploads, or separate frontend server.
- Public query-free HTTP page: `GET /`; no public diagnostic endpoint.
- Database health: `.venv/Scripts/python.exe -m flask --app alumni_connect:create_app check-db`.
- Frontend API swap: NOT APPLICABLE. Real SSR routes/services already wired; no mock client,
	duplicate frontend types, mock datasets, state switcher, or mock files to delete.
- Shared schema: `alumni_connect/models/__init__.py`; contracts/helpers in `services/common.py`.
- Authentication includes AuthSession DB records: include this extra session table in migrations.
- All POSTs require CSRF; no state-changing GET; signed-in routes check DB identity/state.
- Do not remove production CSP/frame protection merely to embed a preview.

## Database Work Required

- Essential: native MySQL 8.0.16+ / 8.4, InnoDB, utf8mb4.
- Environment: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, SECRET_KEY.
- Migration tool: Flask-Migrate/Alembic; create reviewed environment/revisions in `migrations/`.
- Migrations: **NO seed data**. No create_all, startup schema mutation, SQLite fallback,
	or default working passwords. Do not reset normal databases.
- Separate least-privilege migration/app/test users; secrets only via private machine input.
- Disposable tests require explicit TEST_DB_HOST/PORT/NAME/USER/PASSWORD,
	ALLOW_TEST_DB_RESET=YES, loopback, schema allowlist `alumni_connect_test_[a-z0-9_]+`,
	non-root identity distinct from app, empty/unowned-schema rejection and per-run ownership token.
- Add real integration/E2E suites and fail closed on missing prerequisites; unit mocks are not evidence.
- Smoke-test registration, both role logins, admin approval, directory consent, event capacity,
	moderation, mentorship consent/completion, provenance and analytics using genuine persistence.
- Review duplicate-email HTTP status against planned generic 422 (current service uses Conflict).
- Complete README/testing/security docs, verification evidence, safe source packaging only after gates.

## Full HTTP Inventory

Each path in a comma-separated row is a separate route; no implicit REST endpoints.

| Methods | Paths |
| --- | --- |
| GET | `/`, `/static/<path:filename>` |
| GET, POST | `/alumni/register`, `/student/register` |
| GET, POST | `/alumni/login`, `/student/login`, `/admin/login` |
| POST | `/logout` |
| GET, POST | `/account/password` |
| GET | `/account`, `/home` |
| GET, POST | `/profile` |
| POST | `/profile/submit`, `/profile/privacy` |
| GET | `/directory`, `/directory/<int:user_id>` |
| GET | `/admin`, `/admin/members`, `/admin/members/<int:user_id>`, `/admin/profiles` |
| POST | `/admin/members/<int:user_id>/status`, `/admin/profiles/<int:profile_id>/review` |
| GET, POST | `/admin/departments`, `/admin/skills` |
| POST | `/admin/departments/<int:id>`, `/admin/skills/<int:id>` |
| GET | `/events`, `/events/<int:event_id>`, `/events/mine` |
| POST | `/events/<int:event_id>/register`, `/events/<int:event_id>/cancel-registration` |
| GET, POST | `/admin/events/new`, `/admin/events/<int:event_id>/edit` |
| POST | `/admin/events/<int:event_id>/state`, `/admin/events/<int:event_id>/attendance/<int:user_id>` |
| GET | `/admin/events/<int:event_id>/attendance` |
| GET | `/announcements`, `/announcements/<int:announcement_id>` |
| GET, POST | `/admin/announcements/new`, `/admin/announcements/<int:announcement_id>/edit` |
| POST | `/admin/announcements/<int:announcement_id>/state` |
| GET | `/opportunities`, `/opportunities/mine`, `/opportunities/<int:id>`, `/admin/opportunities` |
| GET | `/resources`, `/resources/mine`, `/resources/<int:id>`, `/admin/resources` |
| GET, POST | `/opportunities/new`, `/opportunities/<int:id>/edit`, `/resources/new`, `/resources/<int:id>/edit` |
| POST | `/opportunities/<int:id>/state`, `/resources/<int:id>/state` |
| POST | `/admin/opportunities/<int:id>/review`, `/admin/resources/<int:id>/review` |
| GET | `/mentorship` |
| GET, POST | `/mentorship/request/<int:alumni_id>` |
| POST | `/mentorship/<int:id>/respond`, `/mentorship/<int:id>/cancel`, `/mentorship/<int:id>/complete` |
| GET | `/connections`, `/analytics`, `/admin/analytics` |
| POST | `/admin/analytics/settings` |

## Services

- Flask: Essential, local SSR and identity/session enforcement.
- Native MySQL: Essential, all persistence, throttling, audit and transactions.
- Disposable native MySQL: Essential for runtime validation, not serving users.
- No Enhancement/cloud services.

## Historical Welcome UI Handoff (Superseded Scope, Preserve Evidence)

The old Stage 1 restrictions below are superseded by full-plan approval and the
latest request above. Design history and prior verification caveats remain useful.

# Welcome UI Handoff

- Scope: screenshot-inspired welcome UI only, supplied by the user on 2026-10-19. Preserve the local-only Stage 1 boundaries in project-plan.md. Do not implement authentication, future modules, deployment, or database schema without further authorization.
- Design: dark split-panel layout requested by the user; deep emerald brand panel, charcoal content area (#181d24), electric mint actions (#42edd0), lime lettering (#d9fa69), and coral accents. Georgia display typography paired with Trebuchet MS body text; stacked mobile layout below 640px. Distinct focusable About, Community, and Project sections below the panel make anchor navigation visibly meaningful. Keep NHCE Alumni Connect branding; no login form.
- Backend/frontend: one Flask/Jinja service at workspace root; application factory `alumni_connect:create_app`.
- Run: `.venv/Scripts/python.exe -m flask --app alumni_connect:create_app run --host 127.0.0.1 --port 5000` with private local database settings and SECRET_KEY configured. Use another loopback port when occupied; debugger disabled.
- Compile: `.venv/Scripts/python.exe -m compileall -q alumni_connect`.
- UI tests: `.venv/Scripts/python.exe -m pytest tests/test_landing.py -q`; all 6 passed, including distinct focusable navigation destinations.
- UI files: `alumni_connect/templates/base.html`, `alumni_connect/templates/landing.html`, `alumni_connect/templates/errors/404.html`, `alumni_connect/static/css/site.css`.
- API inventory: `GET /` renders welcome HTML; `GET /static/<path:filename>` serves assets; unknown routes render HTML 404. No HTTP health endpoint or REST API.
- Database check: `.venv/Scripts/python.exe -m flask --app alumni_connect:create_app check-db`. Real MySQL connectivity has not been verified in this UI change.
- Database: native local MySQL via PyMySQL and SQLAlchemy. Settings: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, SECRET_KEY. Flask-Migrate is selected; migration environment is not verified here. Stage 2 owns schema revisions. NO seed data, domain tables, or automatic create_all.
- API client swap/shared types/mock files: not applicable to this static Jinja page. No mock datasets or frontend package manager.
- Services: local Flask (Essential), local MySQL (Essential). No Azure services or Enhancement services.
- Preview: a UI-only Flask process is running on http://127.0.0.1:5000/ with template auto-reload, debugger disabled, and no database initialization. This is not the configured full application.
- Browser verification: at 360px, 768px, and 1440px there is no horizontal overflow or clipped heading, paragraph, or link text. Native DOM activation of navigation and the primary action updates the fragment, scroll position, and focus to the correct section. Mobile primary-action navigation also passed. Screenshots inspected. Pointer automation in the shared tab did not dispatch reliably; pointer and keyboard-only workflows and 200% zoom remain unverified. Real MySQL connectivity remains unverified.
- Approval does not authorize automatic integration or later-stage work; retain the project's explicit staged scope.