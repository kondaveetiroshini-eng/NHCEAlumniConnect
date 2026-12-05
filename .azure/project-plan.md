# Project Plan

**Status**: Awaiting Integration
**Created**: 2026-10-19
**Mode**: AUGMENT

---

## 1. Project Overview

**Goal**: Complete NHCE Alumni Connect as a runnable, testable local source deliverable covering the entire former 12-stage roadmap. Every module must have real persisted workflows, meaningful failure states and independently testable behavior. This replaces the Stage 1-only plan, not the existing application code.

**App Type**: Full-stack SSR

**API Login**: Yes

**Mode**: AUGMENT

**Deployment Plan**: No deployment plan found. Native Windows execution only; no Azure, cloud resources, deployment, Docker, external APIs, uploads, SPA or Node toolchain.

One Flask application at the workspace root serves Jinja HTML and local CSS/vanilla JavaScript. The frontend section describes its presentation layer, not a separate service. This is an independent academic prototype, not an official institutional service.

### Decision Provenance and Approval

| Item | Evidence and disposition |
|------|--------------------------|
| Full project and working Alumni/Student accounts | Explicit user request; all 12 former stages are in the proposed implementation scope. |
| Fixed stack, native MySQL, no seed data/uploads/cloud, preserve source | Confirmed constraints; not reopened for selection. |
| Dark split layout and palette | User-selected design in the latest integration handoff; supersedes obsolete light instructions. |
| Membership/privacy | Proposed default adopted for this plan under user delegation, NOT an individually confirmed selection: both roles require approval, community private, material edits require reapproval. |
| Events/mentorship | Proposed default, NOT individually confirmed: admin events, transactional capacity, consent-based student-to-alumni mentorship, Asia/Kolkata display. |
| Analytics | Proposed default, NOT individually confirmed: configurable 365-day private scoring with targets and visibility below. |
| Requirements provenance | Preserve `.azure/requirements.json`, including three `needs_input` entries; their recommended choices are consolidated here, not relabeled user-confirmed. |
| Revised full-plan approval | Approved explicitly by the user on 2026-10-19: "I approve the plan." Full-scope implementation started. |

The requirements form was already opened in the preceding pass. The latest user delegates routine choices and requests one complete plan review, so do not restart that form. Approval of this plan authorizes its documented defaults as part of the whole scope; until then they remain proposals. The mandatory remaining gate is workflow Step D: explicit revised-plan approval after the plan view opens, before Step E scaffold handoff. No implementation before approval.

After approval, this full scope supersedes the old per-stage approval gates and Stage 1-only restrictions in `.azure/integration-plan.md`. Preserve that file's UI history and genuine verification caveats. No further routine module approvals are required. New scope, destructive changes to existing data, secrets or unresolved prerequisites still require appropriate handling. Scaffold executes this plan; it cannot silently expand or reduce it.

### Current Evidence

Existing code provides Flask setup/configuration, SQLAlchemy/PyMySQL/Migrate foundations, sanitized `check-db`, and welcome templates/styles. Six landing tests previously passed; this is historical evidence, not a new run. Configuration and database-command tests exist. `http://127.0.0.1:5000/` is a UI-only preview, not integrated persistence; leave it running. No `.env` is currently reported. Genuine MySQL connectivity, migrations, persisted accounts and full workflows remain unverified. These planning artifacts are not the finished source deliverable.

---

## 2. Alumni Connect — Backend

| Component | Technology |
|-----------|------------|
| **Language** | Python |
| **Runtime** | CPython 3.12 |
| **Framework** | Flask/Jinja application factory and blueprints; preserve `create_app(test_config=None)` |
| **Package Manager** | pip in `.venv`; pin compatible runtime/development requirements |
| **Database Toolkit** | Flask-SQLAlchemy, SQLAlchemy, PyMySQL, native MySQL 8.0.16+ / 8.4, InnoDB |
| **Migration Toolkit** | Flask-Migrate/Alembic; reviewed schema revisions, no seed records |
| **Security Libraries** | Flask-Login, Flask-WTF/WTForms CSRF, Werkzeug password hashing, email-validator |
| **Time Zones** | Python zoneinfo plus tzdata for Windows; UTC storage, Asia/Kolkata display |
| **Test Runner** | pytest; Python pytest-playwright for browser E2E |
| **Mocking Library** | unittest.mock for unit boundaries only, never as MySQL integration evidence |
| **Test Command** | `.\.venv\Scripts\python.exe -m pytest -m "not integration and not e2e" -q` |
| **Orchestration** | docker-compose |

The orchestration row is required planner metadata, NOT authorization. Docker/Compose files, containers and emulators are forbidden. Run native Flask and MySQL only. Python Playwright's packaged driver is test tooling; no project Node/npm dependency, frontend build or SPA.

### Modules and Transactions

Preserve existing source and main blueprint. Add cohesive `auth`, `profiles`, `directory`, `admin`, `events`, `announcements`, `opportunities`, `resources`, `mentorship`, `connections` and `analytics` modules. Routes validate forms and delegate business mutations. Services own transitions, transaction boundaries and audit. Models define constraints; migrations match them. Share authorization predicates, visibility queries and form helpers where needed. No empty placeholder blueprints or mock-backed production screens count as completion.

Reuse `load_config`, URL.create escaping, MySQL-only URI, pool pre-ping, bounded timeouts, sanitized errors and dedicated non-root identity. Environment overrides ignored `.env`. No SQLite fallback, `create_all`, startup migrations or seed commands. Ship migrations. Analytics defaults live in validated code until an admin explicitly saves a version; migration files insert no domain/config seed records.

Business mutations and typed audit/activity records commit atomically; rollback on failure. Catch uniqueness races as conflicts. Use row locks or optimistic `version` checks on mutable aggregates. Recheck actor eligibility and target state inside transactions; hidden fields never authorize changes. Lists are bounded and avoid N+1 loading. Failed queries never become zero counts.

### Security and Account Contract

- Distinct `/alumni/login`, `/alumni/register`, `/student/login`, `/student/register`; role fixed by route, never submitted. Wrong-role login fails generically. Admin has sign-in but no public registration.
- Validate/normalize email with email-validator and a documented case-insensitive canonical key unique across roles. Passwords are not normalized: 12-128 characters, confirmation required on creation/change, spaces and Unicode allowed. Use supported Werkzeug scrypt hash/check functions with per-password salt; never plaintext/reversible storage.
- Flask-Login reloads MySQL identity on protected requests. Session holds opaque identity/version, not authoritative role/profile. Clear old session on login; compare session_version with DB. Logout, password change/reset, deactivation or CLI role change invalidates sessions. No remember-me. Default server-enforced inactivity 30 minutes and absolute authenticated age 8 hours.
- Flask-WTF CSRF protects EVERY POST, including anonymous login/registration, logout and admin actions. No state-changing GET. Cookies HttpOnly, SameSite=Lax, no shared domain; Secure for HTTPS, with documented localhost-HTTP-only exception. Protected responses use `Cache-Control: no-store` to avoid previous-user history disclosure.
- Pending/rejected members may sign in to their own account/profile/status and resubmit; community requires active user AND approved membership AND approved profile. Reset-required users reach only password change/logout until complete. Inactive users cannot sign in. Admins do not impersonate members.
- Generic credential failures, safe same-origin relative `next`, 1 MiB request bound, Jinja autoescape, parameterized queries and whitelisted sort keys. Plain text only; no raw HTML/Markdown. Local-assets CSP with no inline scripts and `frame-ancestors 'none'`, nosniff, referrer policy. No passwords, cookies, tokens, URIs, environment dumps, form bodies or raw database exceptions in logs.
- Persistent local throttle: 5 failures/account key/15 minutes; 30 failures/direct IP/15 minutes; 10 registrations/direct IP/hour. Atomic MySQL fixed-window counters with keyed digests, retry-after and 24-hour retention. Ignore forwarded IP unless explicitly configured later. Same path for known/unknown identities; dummy hash check for missing accounts. DB failure fails closed, not open.
- Email visible only to owner in account view or admin in account detail; never directory, graph, hidden data attributes, content payloads or error output. Reject email addresses in publicly visible profile/content text and URLs to prevent accidental disclosure; no mailto auto-linking. Review/request notes remain private.
- CLI only: `check-db`, `create-admin`, `reset-password --email <email>`, `set-user-role --email <email> --role <role>`, `prune-auth-attempts`. Click hidden password input/getpass with confirmation; no password CLI argument, default password or printed temporary secret. Reset requires next-login change and revokes sessions. Recovery identity verified offline by operator; no SMTP/reset-token endpoint. Role change requires explicit local confirmation, audit, session revocation and member reapproval. Serialize final-active-admin checks. Never request secrets in chat.

### Schema and Integrity

All tables: InnoDB, utf8mb4, BIGINT primary IDs, explicit named FKs/uniques/checks/indexes, UTC DATETIME(6) timestamps. Treat MySQL naive datetimes as UTC at the boundary. Mutable tables have created_at, updated_at, version. Enums validated in app and DB. RESTRICT domain/history foreign keys; no cascading user deletion. No hard-delete/export UI. Expired throttle counters are the only routine deletion exception.

| Table | Fields and references | Constraints/indexes |
|-------|------------------------|---------------------|
| users | email, email_normalized, password_hash, role(admin/alumni/student), membership_state(pending/approved/rejected), is_active, session_version, must_change_password, last_login_at | Unique email_normalized; role/is_active/membership_state index |
| profiles | user_id FK users, display_name(120), department_id nullable FK, graduation_year, biography(2000), company/title(160) optional, review_state(draft/pending/approved/rejected), submitted_at, reviewer_id FK users nullable, reviewed_at, review_note(1000), directory_opt_in, mentorship_opt_in, map_opt_in, event_map_opt_in | Unique user_id; review_state/department_id/graduation_year index; year 1900..current+10; alumni <= current year, student >= current year at submission |
| departments / skills | name(120), normalized_name, is_active | Unique normalized_name; inactive references retained, unavailable for new selection |
| profile_skills | profile_id FK profiles, skill_id FK skills | Composite PK; reverse skill/profile index; max 20/profile |
| events | creator_id FK users, title(160), description(5000), venue(240), starts_at, ends_at, capacity nullable, state(draft/published/cancelled/archived), published_at | CHECK end > start, capacity > 0 when set; state/starts_at/id index |
| registrations | event_id FK, user_id FK, state(registered/cancelled), registered_at, cancelled_at, attendance_state(unmarked/present/absent), attendance_at, attendance_by FK users nullable | Unique event/user; event/state and user/state indexes; cancelled cannot be present |
| announcements | author_id FK users, title(160), body(5000), state(draft/published/archived), published_at, expires_at nullable | state/published_at/id index; expiry later than publication |
| opportunities | author_id FK users, title(160), organization(160), location(160), kind(job/internship), description(5000), url(2048), closes_at nullable, state(draft/pending/published/rejected/withdrawn), published_at, reviewer_id FK users nullable, reviewed_at, review_note(1000) | state/published_at/id, author/state, closes_at indexes; review required to publish |
| resources | author_id FK users, title(160), category(article/course/tool/reference), description(2000), url(2048), state/review/publication fields as opportunities | state/category/published_at/id and author/state indexes; links only |
| mentorships | student_id FK users, alumni_id FK users, request_note(1000), state(requested/accepted/declined/cancelled/completed), accepted_at, student_completed_at, alumni_completed_at, completed_at, cancelled_at | Unique student/alumni pair; CHECK distinct users; participant/state indexes; roles enforced transactionally |
| analytics_configs | immutable version, five DECIMAL weights, four positive targets, window_days, profile_fields allowlist, created_by FK users, created_at | Unique version; newest committed version active; complete validated snapshot; no seed version |
| activities | actor_id FK users, kind, occurred_at, exactly one typed FK target (profile/registration/opportunity/resource/mentorship), source_version | CHECK exactly one matching target; unique target/kind/source_version; actor/time index |
| audit_entries | actor_id FK users nullable for CLI, actor_kind(user/local_cli), action, occurred_at, exactly one typed FK target (user/profile/department/skill/event/registration/announcement/opportunity/resource/mentorship/analytics_config), prior_state, next_state, reason_code | CHECK exactly one matching target; target/time and actor/time indexes; application-immutable |
| auth_attempt_windows | scope(login_account/login_ip/register_ip), keyed_digest, window_start, attempt_count, expires_at | Unique scope/digest/window; expiry index; no plaintext email/IP |

Typed target abbreviations above must become actual nullable FK columns with exactly-one/kind-consistency checks, never unchecked `(entity_type, entity_id)` references. Review metadata/foreign keys and historical audit survive deactivation. Audit has no secret or free-form private data snapshots. Services alone change transition timestamps. A separate run-ownership guard table may exist only in disposable test schemas.

### Membership, Privacy and Moderation Defaults

Register user plus draft profile atomically, active/pending; all visibility/consent flags false. No email/institutional identity verification is claimed: approval is manual local admin review. Self-service email change is not included. Own profile save requires appropriate field validation; submission requires name, active department, role-appropriate year, biography and >=1 active skill. Draft/rejected -> pending by owner; pending -> approved/rejected by admin. Approval updates membership/profile together; reject requires reason. No self-approval.

Material edits to approved name, department, year, biography, company/title or skills immediately hide profile and return membership/profile to pending. Privacy changes apply immediately without reapproval but cannot bypass eligibility. Stale reviews/edits fail version checks. Taxonomy deactivation retains existing associations but prevents new selection; no deleting referenced values.

Directory query requires approved signed-in member and includes only active approved members with approved profile AND directory_opt_in. Filters: role, department, year, skill and name query <=100 chars; never email. Pagination 20 default/50 max, stable display_name/id. Details use identical visibility and return indistinguishable 404 for hidden/missing records. Withdrawing consent immediately removes directory/map results, not audit.

Admin dashboard uses genuine membership/review counts, upcoming events and registration totals with bounded recent activity; no fake trends. Separate paginated profile/jobs/resources review queues and account details. Deactivation revokes sessions, hides profile/contributions, cancels future reservations under event locks and open mentorships, preserving history. Reactivation sets membership/profile pending and contributions formerly published to pending, never silently republishes. Prevent self-deactivation and loss of final active admin. Last-admin guards serialize account state/role changes using consistent row-lock order.

### Events, Announcements, Jobs and Resources

Admins alone create/edit/publish/cancel/archive events and publish/archive announcements. Event publish requires future start, end > start, capacity blank=unlimited or positive integer. Input/display Asia/Kolkata, stored UTC. Published events retain history; cancellation replaces deletion. Capacity cannot fall below active reservations. Scheduling/capacity editing stops at event start; audit attendance corrections. Archive only after end/cancellation; own history remains visible.

Approved members register/cancel strictly before start on a published event. Lock event row with SELECT FOR UPDATE before reservation insert/reactivation/count/cancel; same lock for event cancellation/capacity edits/deactivation releases. Unique event/user makes retries idempotent. Two final-seat requests result in one success and one 409. No waitlist. Cancellation releases seat. Admin records present/absent only for a registered member after start on a noncancelled event; registration is never attendance. Corrections immediately affect analytics.

Announcements visible only to approved members when published and not expired; admin retains drafts/history. Approved alumni/students draft/submit jobs and resource links. Owner edits/resubmits/withdraws; non-author admin publishes/rejects/withdraws; rejection requires reason. Published edits immediately return pending. No ownership transfer. Expired jobs leave active listings but retain owner/admin history. Admin-originated link content still requires another admin reviewer (CLI may create another admin).

URL validation: urllib.parse and field validators, HTTP(S) absolute hostname only, no userinfo, controls, email addresses, javascript/data/file/mailto or protocol-relative links. Never fetch/crawl/check destinations server-side: no SSRF/external APIs. Plain text, escaped output, `rel="noopener noreferrer"` for new-tab links; external destination safety/availability not guaranteed. No rich HTML, uploads, attachments or stored files.

### Mentorship and Provenance-Based Connections

Only approved opted-in students request approved opted-in alumni. Notes private to pair/admin. Recipient alumnus accepts/declines requested; student cancels requested; either cancels accepted. Both independently confirm completion; second confirmation atomically sets completed_at under row lock. Duplicate confirmations idempotent. One relationship per pair: declined/cancelled may be re-requested after 7 days, audited with prior consent/completion fields reset; completed pairs terminal and counted once. No messaging/attachments.

Turning mentorship consent off cancels open requested/accepted relationships atomically; private history remains. Map is ego-centric to approved current member, <=50 visible neighbors/page, stable ordering, accessible relationship table. Both endpoints must be active/approved, directory-visible and map_opt_in. Department/skill edges labeled similarity, never friendship. Accepted/completed mentorship edges need both map consents and are visible only to participants/admin. Co-attendance edges need actual present records at a common noncancelled event AND both event_map_opt_in; registration creates no edge. Do not disclose others' private event participation to unrelated members. Show allowed source IDs/reason labels for each edge, recheck privacy every request, remove on consent withdrawal. No random/fabricated edges or email-based inference.

### Private Explainable Analytics

Current approved members see only own score; admins see authorized individual/aggregate reports. Pending/inactive members yield unavailable, not zero. Domain records are source of truth; activities supply provenance, never duplicate increments. No public leaderboard, directory scores or exports.

`score = 100 * (0.30 * profile + 0.25 * mentorship + 0.20 * attendance + 0.15 * jobs + 0.10 * resources)`.

Profile fraction uses five approved fields: name, department, graduation/expected year, biography, >=1 skill. Email visibility never counts. Other components `min(distinct_count / positive_target, 1)`; default targets: 2 mutually completed mentorship pairs, 4 attended events, 2 published jobs, 2 published resources. Default rolling 365-day half-open UTC interval `[as_of - window_days, as_of)`. Qualification timestamps: mentorship completed_at, event ends_at with present attendance, content latest approved published_at. Recalculation uses current eligibility/state/corrections, not historical snapshot claims. Registration, duplicates, rejected/withdrawn content and inactive authors excluded. Expired jobs still count if published within window though omitted from active listings.

Weights finite/nonnegative DECIMAL, sum exactly 1 at six-decimal precision; targets 1..10000; days 1..3650; profile allowlist nonempty, unique, nonsensitive. Invalid settings fail atomically. Invalid config or unavailable source makes whole score unavailable, never silent zero/reweighting. Successful zero-row query contributes zero. Round only final display to two decimals. Explain counts, targets, weights, field coverage, interval/as_of and config/calculation version. Defaults are `builtin-v1` in code until admin explicitly saves complete immutable config revision; changes audited/versioned. One as_of/config snapshot per report. Aggregate denominator excludes unavailable values and explicitly reports eligible/unavailable coverage.

---

## 3. Alumni Connect — Frontend

| Component | Technology |
|-----------|------------|
| **Language** | JavaScript, progressive enhancements only |
| **Framework** | Jinja, semantic HTML, existing CSS, vanilla JavaScript |
| **Package Manager** | None for browser assets; no Node/npm/CDN |
| **Test Runner** | pytest HTML/form tests and Python Playwright E2E |
| **Mocking Library** | unittest.mock only for unit boundaries; E2E uses guarded MySQL |
| **Test Command** | `.\.venv\Scripts\python.exe -m pytest -m e2e --browser chromium -q` |

Real navigable role entry points and forms, not cosmetic buttons. Preserve welcome layout and About/Community/Project anchors; connect Alumni/Student actions to their distinct account flows. Member home shows own approval state and actual eligible workflows. Admin gets compact dashboard/queues/settings, not a marketing hero. Reuse Jinja form errors, navigation, pagination and status components. POST/redirect/GET on success; validation retains nonsensitive input, never passwords. Provide meaningful empty, denied, conflict and unavailable states with safe return links.

Core navigation/forms work without JavaScript. Enhancements may add password visibility, confirmation, filtering and map/chart presentation; server is authoritative. Bounded deterministic SVG ego map and CSS score bars with equivalent text/table require no frontend engine. Local original/approved icons only with provenance; no runtime network fonts/images or invented people/counts. No separate frontend server.

---

## 4. Services Required

| Azure Service | Role in App | Environment Variable | Default Value (Local) | Classification |
|---------------|-------------|----------------------|-----------------------|----------------|
| None; native local MySQL | Domain transactions, eligibility, throttle | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | `127.0.0.1`, `3306`, `nhce_alumni_connect`, `alumni_app`; no password default | Essential |
| None; local Flask | SSR forms/pages/assets | `SECRET_KEY` | No default; privately generate | Essential |
| None; disposable native MySQL schema | Integration/migration/E2E tests only | `TEST_DB_HOST`, `TEST_DB_PORT`, `TEST_DB_NAME`, `TEST_DB_USER`, `TEST_DB_PASSWORD`, `ALLOW_TEST_DB_RESET` | Loopback; unique `alumni_connect_test_<runid>`; explicit credentials; no reset opt-in default | Essential for runtime verification |

No queue/blob/cache/SMTP/external identity/API provider. Failed DB blocks DB-dependent requests with sanitized 503/nonzero CLI, never substitutes SQLite or fake data. Public welcome remains query-free; integrated app still validates configuration. Existing clearly separate UI preview is not proof of configured persistence. No public diagnostic endpoint.

---

## 5. Prerequisites

### Run

| Tool | Service(s) | Installed | Version |
|------|------------|-----------|---------|
| CPython | alumni-connect | ✅ | Earlier inventory 3.12.6; verify implementation environment |
| pip | alumni-connect | ✅ | Earlier inventory 24.2; verify implementation environment |
| Native MySQL server/client | alumni-connect | ❓ | Actual connection/version unverified; require 8.0.16+ / 8.4 |
| Windows PowerShell | alumni-connect | ✅ | Active shell; version not measured |
| Python Playwright/Chromium | alumni-connect tests | ❓ | Needed for E2E, not serving app |

### Debug

| Tool | Service(s) | Installed | Version |
|------|------------|-----------|---------|
| Visual Studio Code | alumni-connect | ✅ | Existing editor; earlier inventory 1.139.1 |
| Python extension (`ms-python.python`) | alumni-connect | ❓ | Optional; version unconfirmed |
| Python Debugger (`ms-python.debugpy`) | alumni-connect | ❓ | Optional; version unconfirmed |

Unknown means unconfirmed, not absent. No Docker, Node/npm or Azure prerequisites. Package/browser downloads are setup only; runtime local/offline. Do not silently install/elevate MySQL; user enters administrator passwords directly into terminal.

### Reproducible Windows Setup

README must provide these commands once source/CLI/migrations exist; they have NOT been executed by this plan:

```powershell
Set-Location C:\Applications\AluminiConnect
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Reuse existing usable `.venv`, never recreate blindly. Operator privately provisions empty utf8mb4 native app and disposable test schemas. Document DB creation/grant templates without real passwords or secret SQL history. Separate schema-scoped migration identity, app DML identity and test-only identity; no root/global grants for app/tests. A database that merely exists is not proven empty.

Create ignored `.env` privately from `.env.example` only if absent, never overwrite. Example has all config names and obvious placeholders, no working secret. Generate random SECRET_KEY locally without logging. Migration credentials supplied via private session environment, then restore app DML identity. Never request secrets in chat.

```powershell
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app check-db
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app db upgrade
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app db current
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app create-admin
.\.venv\Scripts\python.exe -m flask --app alumni_connect:create_app run --host 127.0.0.1 --port 5001
```

Ship migration environment/revisions; testers do not run `db init` or auto-generate schemas. CLI bootstrap is explicit operator input, not seed data. Keep port 5000 preview running; use 5001 or next free loopback port, debugger disabled. README explains native MySQL startup, validation, identity separation, migration/reset recovery, role bootstrap, private configuration and normal shutdown.

### Disposable Database Safeguards

Extend existing pytest/conftest; strict `integration`/`e2e` markers. Unit tests require no real MySQL/secrets. Never substitute SQLite/mocks for MySQL evidence.

Before ANY destructive setup: require all explicit TEST_DB_* settings and `ALLOW_TEST_DB_RESET=YES`, loopback host, dedicated non-root test user, schema allowlist `alumni_connect_test_[a-z0-9_]+`, inequality to normal DB name/identity. Fail closed if normal/test separation cannot be established; never infer test target from app settings. Require operator-provisioned empty schema with schema-limited credentials. Reject populated/unowned schema, not merely a name mismatch. Store random per-run token in test-only ownership guard table; before cleanup recheck target/token. Only that run may reset its own tables/schema. Never blanket DROP based on suffix/flag alone. No raw credential URL in failure output.

Apply migrations, not `create_all`. Synthetic test fixture records exist only in guarded schemas and are cleaned after use; they are NOT application seeds/demo accounts. Real installation stays empty until CLI/forms. E2E starts isolated loopback app using test schema, never port 5000 or normal database. Concurrency tests use independent committed MySQL connections; rollback-only tests do not verify race safety.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_landing.py tests/test_config.py tests/test_db_check.py -q
.\.venv\Scripts\python.exe -m pytest -m "not integration and not e2e" -q
.\.venv\Scripts\python.exe -m pytest -m integration -q
.\.venv\Scripts\python.exe -m pytest -m e2e --browser chromium -q
.\.venv\Scripts\python.exe -m compileall -q alumni_connect
```

Explicit integration/E2E selection with missing credentials/server/browser yields visible nonzero preflight failure, not passing all-skipped tests. Unit-only runs clearly exclude those markers. Reset opt-in never automatically enabled in example environment. No destructive tests against a normal database.

---

## 6. Design System & UI

**Component Library**: Existing local semantic HTML/Jinja/CSS components with native controls. Retain the user design; do not install Pico.css over it or impose SPA widgets.

**Style Direction**: User-selected dark split-panel welcome/account surfaces, emerald brand panel, charcoal content, mint actions, lime lettering and coral details. Member/admin pages use compact unframed content, clear forms/tables and state badges. No nested cards or dashboard marketing heroes.

**Typography**: Georgia display and Trebuchet MS body, local fonts, zero letter spacing, fixed responsive steps (no viewport-sized fonts). Prominent welcome branding, smaller work-page headings. Split stacks below 640px. Stable controls, wrapping labels, visible focus and 44px touch targets.

### Color Palette

| Token | Hex | Usage |
|-------|-----|-------|
| `primary` | `#42edd0` | Mint actions/focus/active navigation, charcoal text on fill |
| `accent` | `#d9fa69` | Lime brand emphasis/selected indicators |
| `surface` | `#181d24` | Charcoal app background |
| `text` | `#f3f6f4` | High-contrast content/input text |
| `muted` | `#b5c5c1` | Secondary text/metadata |
| `border` | `#52645e` | Visible input outlines/dividers |

Emerald `#103d32`, raised charcoal `#222b31`, coral `#f49b85` complete the retained palette. Color alone never denotes state. Preserve original academic icon assets/provenance, native anchors/skip links/focus destinations. No stale light theme, invented photos/metrics or remote assets.

### Pages

Principal preview screens below; creation/detail/edit/role variants in section 8 are also mandatory source views, sharing templates where appropriate.

| Page | Route | Purpose | Layout |
|------|-------|---------|--------|
| Member Home | `/home` | Own review status, participation, private updates | `header, nav, main, two-column(list+actions), footer` |
| Welcome | `/` | Retained brand/anchors and role entry points | `header, nav, split(hero+actions), main, footer` |
| Alumni Account | `/alumni/login` | Alumni sign-in/registration variants | `header, split(main+form), footer` |
| Student Account | `/student/login` | Student sign-in/registration variants | `header, split(main+form), footer` |
| My Profile | `/profile` | Editable profile, review, consent | `header, nav, main, form, action-bar` |
| Directory | `/directory` | Private filtered members/details | `header, nav, main, form, list` |
| Administration | `/admin` | Real counts, reviews, taxonomy/account actions | `header, nav, main, table, actions` |
| Events | `/events` | List/detail/reservations/admin attendance | `header, nav, main, list, action-bar` |
| Announcements | `/announcements` | Private publications/admin editor | `header, nav, main, list` |
| Opportunities | `/opportunities` | Jobs/internships and moderated submission | `header, nav, main, form, list` |
| Knowledge Vault | `/resources` | Moderated resource links/editor | `header, nav, main, form, list` |
| Mentorship | `/mentorship` | Incoming/outgoing requests and consent | `header, nav, main, tabs, list, actions` |
| Connection Map | `/connections` | Ego network with allowed provenance | `header, nav, main, two-column(grid+table)` |
| My Analytics | `/analytics` | Private score/coverage/calculation | `header, nav, main, table` |
| Analytics Administration | `/admin/analytics` | Admin reports/versioned configuration | `header, nav, main, table, form` |

### Sample Content

No seed data or invented people/events/jobs/relationships/counts. Preview uses blank forms, initial empty states and proposed configuration, not fictional domain records. This user constraint overrides sample-record quotas. Loading/error previews are visual state specifications, not observed requests. Source renders them from actual state.

| Screen | Content/state |
|--------|---------------|
| Member Home | First preview: "Your community", "No upcoming registrations", "No announcements"; no invented identity. |
| Welcome | "NHCE Alumni Connect", Alumni/Students, About/Community/Project, independent academic prototype disclosure. |
| Alumni/Student Account | Blank email/password; role-named sign-in, registration link; registration asks display name/email/password/confirmation, no role chooser. |
| My Profile | Blank profile fields, no configured taxonomy choices, unchecked four consent flags. |
| Directory | Loading skeleton preview; real empty "No matching members", functional clear filters. |
| Administration | Counts unavailable until query; "No pending reviews" only for successful empty query. Links to members/profiles/content/events/announcements/taxonomy. |
| Events | "No published events", "My registrations"; editor title/description/venue/local dates/capacity blank=unlimited. |
| Announcements | "No announcements"; editor title/body/expiry. |
| Opportunities | "No published opportunities"; editor title/organization/location/kind/description/URL/closing date. |
| Knowledge Vault | "No published resources"; editor title/category/description/URL. |
| Mentorship | "No mentorship requests"; incoming/outgoing tabs and permitted actions only. |
| Connection Map | "No visible connections"; Member/Basis/Evidence table, no fabricated graph. |
| My Analytics | Inline error preview "Analytics unavailable" and retry; real breakdown or unavailable. |
| Analytics Administration | Proposed weights .30/.25/.20/.15/.10, targets 2/4/2/2, window 365; settings, not observed activity. |

Every source view needs success, applicable loading, empty, validation, denial and failure states. No artificial SSR delays. Verify 360/768/1440px, 200% zoom, keyboard-only flow, no clipping/overflow, focus/error associations, contrast, reduced motion and zero runtime external requests. Preview is sandboxed HTML/CSS inside plan view only, never an executable app or test result.

---

## 7. Project Structure

```text
AluminiConnect/
  .azure/
    requirements.json              preserve provenance
    project-plan.md                full-scope approval contract
    integration-plan.md            UI history, refresh after implementation
    .preview-temp/                 transient, excluded from archive
  alumni_connect/
    __init__.py config.py extensions.py cli.py
    main/                          preserve landing routes
    models/ services/              real models/transactions/visibility/calculation
    auth/ profiles/ directory/ admin/
    events/ announcements/ opportunities/ resources/
    mentorship/ connections/ analytics/
    templates/
      base.html landing.html       preserve user source/design
      components/ errors/
      auth/ profiles/ directory/ admin/ events/ announcements/
      opportunities/ resources/ mentorship/ connections/ analytics/
    static/css/site.css            extend, do not replace design
    static/js/                     necessary enhancements only
  migrations/                      reviewed schema, no seed data
  tests/
    conftest.py                    extend with explicit MySQL safeguards
    test_landing.py test_config.py test_db_check.py
    test_auth.py test_profiles.py test_directory.py test_admin.py
    test_events.py test_content.py test_mentorship.py
    test_connections.py test_analytics.py test_test_database_guard.py
    integration/                   migrations/constraints/concurrency/persistence
    e2e/                           isolated actual role workflows
  docs/TESTING.md docs/SECURITY.md docs/VERIFICATION.md
  scripts/package-source.ps1       allowlisted source packaging
  .env.example .gitignore pytest.ini
  requirements.txt requirements-dev.txt README.md
```

Planned files, not an existence claim. Reuse suitable existing files/helpers; split only for actual functionality. No empty generated folders, replacement project, git commit/branch, secrets/dumps or wholesale user stylesheet rewrite.

---

## 8. Route Definitions

All HTML SSR, not new REST API. Every POST includes CSRF; editing/review requires `version`. Server derives actor/role/ownership. GET/POST rows mean form plus submit. Bound list query page/per_page (20/50), validated search/filter/sort. Dynamic enum route families below MUST use strict allowlists and distinct blueprint handlers; not arbitrary model dispatch.

| # | Method | Path | Description | Request Body | Response Body | Status Codes |
|---|--------|------|-------------|--------------|---------------|--------------|
| 1 | GET | `/` | Public query-free welcome | None | HTML | 200 |
| 2 | GET | `/static/<path:filename>` | Local assets | None | MIME/bytes | 200,304,404 |
| 3 | GET/POST | `/alumni/register` | Persist Alumni + draft profile | display_name,email,password,confirm_password | Form/login redirect | 200,303,400,422,429,503 |
| 4 | GET/POST | `/student/register` | Persist Student + draft profile | Same; role route-fixed | Form/login redirect | 200,303,400,422,429,503 |
| 5 | GET/POST | `/alumni/login` | Alumni only | email,password,next | Form/home redirect | 200,303,400,422,429,503 |
| 6 | GET/POST | `/student/login` | Student only | email,password,next | Form/home redirect | 200,303,400,422,429,503 |
| 7 | GET/POST | `/admin/login` | CLI-created Admin only | email,password,next | Form/admin redirect | 200,303,400,422,429,503 |
| 8 | POST | `/logout` | Revoke sessions/clear cookie | csrf_token | Welcome redirect | 303,400,503 |
| 9 | GET/POST | `/account/password` | Own password/forced change | current_password,new_password,confirm_password | Form/sign-in redirect | 200,303,400,403,422,503 |
| 10 | GET | `/home` | Own status/member summaries; admin redirect | None | HTML | 200,302,503 |
| 11 | GET/POST | `/profile` | Own draft/edit/reapproval | display_name,department_id,graduation_year,biography,company,title,skill_ids,version | Form/status | 200,303,403,409,422,503 |
| 12 | POST | `/profile/submit` | Own draft/rejected -> pending | version | Redirect | 303,403,409,422,503 |
| 13 | POST | `/profile/privacy` | Immediate consent update | directory_opt_in,mentorship_opt_in,map_opt_in,event_map_opt_in,version | Redirect | 303,403,409,503 |
| 14 | GET | `/directory` | Eligible private list | Query q,role,department,year,skill,page | HTML | 200,302,403,422,503 |
| 15 | GET | `/directory/<int:user_id>` | Same visibility as list | None | Allowed projection | 200,302,403,404,503 |
| 16 | GET | `/admin` | Real counts/queues | None | Dashboard | 200,302,403,503 |
| 17 | GET | `/admin/members` | Admin bounded search | Query q,role,state,page | List | 200,302,403,422,503 |
| 18 | GET | `/admin/members/<int:user_id>` | Admin private account/history | None | Detail | 200,302,403,404,503 |
| 19 | POST | `/admin/members/<int:user_id>/status` | Activate/deactivate with side effects | is_active,reason,version | Redirect | 303,403,404,409,422,503 |
| 20 | GET | `/admin/profiles` | Review queue | Query state,page | HTML | 200,302,403,422,503 |
| 21 | POST | `/admin/profiles/<int:profile_id>/review` | Admin approve/reject, not own | decision,reason,version | Redirect | 303,403,404,409,422,503 |
| 22 | GET/POST | `/admin/departments`, `/admin/skills` | Admin list/create taxonomy | name | List/form/redirect | 200,303,403,409,422,503 |
| 23 | POST | `/admin/departments/<int:id>`, `/admin/skills/<int:id>` | Admin rename/deactivate, no delete | name,is_active,version | Redirect | 303,403,404,409,422,503 |
| 24 | GET | `/events` | Private upcoming/past list | Query when,page | HTML | 200,302,403,422,503 |
| 25 | GET | `/events/<int:event_id>` | Published detail/own history/admin | None | Detail/own registration | 200,302,403,404,503 |
| 26 | GET | `/events/mine` | Own retained registration history | Query state,page | HTML | 200,302,403,422,503 |
| 27 | POST | `/events/<int:event_id>/register` | Unique transactional reservation | csrf_token | Redirect/full conflict | 303,403,404,409,503 |
| 28 | POST | `/events/<int:event_id>/cancel-registration` | Own cancellation before start | csrf_token | Redirect | 303,403,404,409,503 |
| 29 | GET/POST | `/admin/events/new` | Admin draft | title,description,venue,starts_at,ends_at,capacity | Form/redirect | 200,303,403,422,503 |
| 30 | GET/POST | `/admin/events/<int:event_id>/edit` | Admin validated edit | Event fields,version | Form/redirect | 200,303,403,404,409,422,503 |
| 31 | POST | `/admin/events/<int:event_id>/state` | Publish/cancel/archive | state,reason,version | Redirect | 303,403,404,409,422,503 |
| 32 | GET | `/admin/events/<int:event_id>/attendance` | Admin bounded roster | Query page | HTML | 200,302,403,404,503 |
| 33 | POST | `/admin/events/<int:event_id>/attendance/<int:user_id>` | Mark/correct present/absent | attendance_state,reason,version | Redirect | 303,403,404,409,422,503 |
| 34 | GET | `/announcements` | Published unexpired private list | Query page | HTML | 200,302,403,503 |
| 35 | GET | `/announcements/<int:announcement_id>` | Eligible detail/admin draft | None | HTML | 200,302,403,404,503 |
| 36 | GET/POST | `/admin/announcements/new` | Admin draft | title,body,expires_at | Form/redirect | 200,303,403,422,503 |
| 37 | GET/POST | `/admin/announcements/<int:announcement_id>/edit` | Admin edit | Same fields,version | Form/redirect | 200,303,403,404,409,422,503 |
| 38 | POST | `/admin/announcements/<int:announcement_id>/state` | Publish/archive | state,version | Redirect | 303,403,404,409,422,503 |
| 39 | GET | `/opportunities`, `/resources` | Published lists, jobs unexpired | Query q,kind or category,page | HTML | 200,302,403,422,503 |
| 40 | GET | `/opportunities/mine`, `/resources/mine` | Own drafts/review history | Query state,page | HTML | 200,302,403,422,503 |
| 41 | GET | `/opportunities/<int:id>`, `/resources/<int:id>` | Published detail or owner/admin private record | None | Allowed detail | 200,302,403,404,503 |
| 42 | GET/POST | `/opportunities/new` | Member job/internship draft | title,organization,location,kind,description,url,closes_at | Form/redirect | 200,303,403,422,503 |
| 43 | GET/POST | `/resources/new` | Member link draft | title,category,description,url | Form/redirect | 200,303,403,422,503 |
| 44 | GET/POST | `/opportunities/<int:id>/edit`, `/resources/<int:id>/edit` | Owner edits trigger reapproval | Corresponding content fields,version | Form/redirect | 200,303,403,404,409,422,503 |
| 45 | POST | `/opportunities/<int:id>/state`, `/resources/<int:id>/state` | Owner submit/withdraw | state,version | Redirect | 303,403,404,409,422,503 |
| 46 | GET | `/admin/opportunities`, `/admin/resources` | Admin review queues | Query state,page | HTML | 200,302,403,422,503 |
| 47 | POST | `/admin/opportunities/<int:id>/review`, `/admin/resources/<int:id>/review` | Non-author admin publish/reject/withdraw | decision,reason,version | Redirect | 303,403,404,409,422,503 |
| 48 | GET | `/mentorship` | Own incoming/outgoing history | Query tab,state,page | HTML | 200,302,403,422,503 |
| 49 | GET/POST | `/mentorship/request/<int:alumni_id>` | Eligible consenting student request | request_note | Form/redirect | 200,303,403,404,409,422,503 |
| 50 | POST | `/mentorship/<int:id>/respond` | Recipient accepts/declines | decision,version | Redirect | 303,403,404,409,422,503 |
| 51 | POST | `/mentorship/<int:id>/cancel` | Eligible participant cancels | version | Redirect | 303,403,404,409,503 |
| 52 | POST | `/mentorship/<int:id>/complete` | Participant confirms, both required | version | Redirect | 303,403,404,409,503 |
| 53 | GET | `/connections` | Privacy-filtered ego graph/table | Query basis,page | Allowed provenance HTML | 200,302,403,422,503 |
| 54 | GET | `/analytics` | Own explainable score | None | Breakdown/unavailable | 200,302,403,503 |
| 55 | GET | `/admin/analytics` | Admin aggregate/member reports/config form | Query user_id,page | Private report | 200,302,403,404,422,503 |
| 56 | POST | `/admin/analytics/settings` | Append complete config revision | weights,targets,window_days,profile_fields,expected_version | Redirect/errors | 303,403,409,422,503 |

Common codes apply even when omitted above: anonymous protected GET 302 to appropriate login; anonymous protected POST 403 with valid CSRF, 400 if CSRF missing/invalid; authenticated insufficient privilege 403; hidden/missing record 404; validation 422; stale state/capacity 409; throttle 429; DB unavailable 503; unexpected sanitized 500; unsupported method 405; successful POST 303. Duplicate email uses generic 422, including concurrent unique collisions, without exposing role. Every protected mutation repeats authorization on the server, not just menu visibility. No GET mutates business state.

No public admin registration/recovery tokens, hard-delete/export, uploads, messaging or external API proxy. CLI/migrations tested separately, never exposed as HTTP endpoints.

---

## 9. Next Steps

1. Open complete revised plan and dark previews in mandatory plan webview. Status remains Planning until explicit approval. No generic requirements restart or implementation ahead of approval.
2. After approval, record Approved and invoke `start_project_scaffold` for `.azure/project-plan.md`. Preserve local-only constraints, user code and running UI preview. Scaffold all modules, not just login or static screens; planner does not implement inline.
3. Dependency order: foundation/security/schema; accounts/CLI; taxonomy/profiles/approval/directory; admin; events/announcements; jobs/resources; mentorship/map; analytics; docs/tests/package. Focused checks per slice. Former 12 stages are work packages, not repeated approval gates.
4. Follow scaffold-to-integration workflow for real persistence/migrations/forms/roles/browser checks under this approved scope. Do not substitute mock data, alter scope, invoke Docker debug generation, Azure setup or deployment.
5. Finish source and evidence under separate gates below. Missing MySQL may block runtime checks while source work proceeds; never justifies fake verification or omitted modules.

### Acceptance Matrix

| Work package | Required evidence |
|--------------|-------------------|
| Foundation/design | Run existing landing/config/check-db tests; preserve source/anchors; dark welcome and real role links; no port-5000 interruption. |
| Migrations | Review FKs/uniques/checks/indexes; empty guarded MySQL upgrade/head; second upgrade no-op; disposable-only downgrade/upgrade; schema/model agreement; no seeded domain data. |
| Accounts/CLI | Both roles persist across requests/restart; hashes not passwords; duplicates/cross-role/admin injection denied; logout/reset/forced change/expiry/revocation tested; CLI hidden input/sanitized errors. |
| Security | Anonymous/pending/rejected/approved alumni/approved student/admin/inactive matrix for all read/mutation categories; IDOR, CSRF including login/logout, XSS, SQL input, redirects, stale versions, throttle; private fields absent; no-store. |
| Profiles/directory/admin | Both role review lifecycles; material reapproval/consent; taxonomy changes; filters/paging/detail visibility parity; real dashboard counts; last-admin/deactivation side effects. |
| Events/announcements | Date/timezone validation; two-connection final-seat race; duplicate/cancel/re-register/full/post-start cases; capacity reduction; audited attendance correction; announcement publication/expiry. |
| Content | Owner draft/submit/reject/resubmit/publish/edit/withdraw; non-owner/non-admin denial; private notes; unsafe URL/contact rejection; no backend fetch/upload; expired listing. |
| Mentorship/map | Consent/recipient-only transitions; duplicate/concurrent completion; pair uniqueness/re-request cooldown; opt-out; actual provenance; no registration-only/private edges; consent removal. |
| Analytics | Deterministic weighted/clamp/zero/finite/invalid denominator/window boundary/duplicate/correction/unavailable cases; private access; config conflicts; genuine DB counts agree with formulas. |
| E2E/accessibility | MySQL-backed admin/alumni/student approval through event/content/mentorship/scoring flows; CSRF enabled; isolated browser contexts; desktop/mobile/keyboard/200% zoom/no overflow/no runtime external requests. |
| Delivery | README/example env/testing/security/report/package; exact results and exclusions; unpacked smoke check; no TODO/stub replacing required functionality or disguised skipped gate. |

Pure calculation fixtures: complete profile and zero others -> 30.00; five components at 1 -> 100.00; all zero -> 0.00. These are mathematical examples, not app statistics. Synthetic browser identities only inside guarded test schema, never app seed records.

### Tester Checklist

1. Privately provision empty native schemas, apply shipped migrations, CLI-create admin; admin creates actual department/skill choices. No demo accounts/default passwords.
2. Register Alumni and Student separately, verify role-specific login and pending access denial; submit both profiles, review as admin, test directory only after approval AND opt-in.
3. Edit profile, test consent/filter/hidden details/reapproval; attempt another user's mutation and confirm denial; logout/back navigation never shows prior-user data.
4. Publish event/announcement as admin; members reserve/cancel, compete for final seat; mark attendance at valid time; no registration-only credit.
5. Submit job/resource links; reject/resubmit/publish/edit/withdraw; test unsafe links and unauthorized changes; notes stay private.
6. Both opt into mentorship; student requests/alumnus accepts/both complete; inspect allowed map provenance; withdraw consent and confirm removal; rejected/cancelled requests earn nothing.
7. Compare own analytics to records/config; admin changes versioned settings; verify private scores/unavailable errors and coverage, not fake zero.
8. CLI reset privately, confirm old sessions revoked and forced change; deactivate/reactivate test member, verify hiding/reapproval/history. Never safety-test against real data.

### Delivery and Verification Gates

**Source deliverable gate**: All modules/routes/models/migrations/templates are implemented and connected in source; reproducible Python 3.12 Windows dependencies; available unit/static checks pass; executable guarded integration/E2E suites ship; README, setup/example env, security/testing docs and tester checklist complete. Only then package source. Never claim source complete while only plans exist.

**Packaging contract**: `scripts/package-source.ps1` builds a fresh allowlisted staging directory then Compress-Archive, including application source, migrations, requirements, tests, README/docs, example env and approved contract. Exclude `.env`/credentials, `.venv`, `__pycache__`, `.pytest_cache`, `.git`, `.azure/.preview-temp`, dumps/logs, browser profiles, screenshots/reports with personal data and old archives. Inspect archive entries and scan text without printing secret matches. Never zip whole workspace blindly or delete user files. Smoke-test unpacked copy with safe unit checks; record artifact path and SHA-256.

**Real MySQL runtime gate**: Genuine native check-db, migrations/head, persisted accounts, concurrency/integration/E2E must pass before claiming integrated app verification. Missing server/credentials/browser, skips and mocks leave this BLOCKED/UNVERIFIED. May label a package "source complete; MySQL runtime verification blocked" only if source gate truly passes. Fully tested runtime requires both gates.

**Verification report**: `docs/VERIFICATION.md` records date, source revision/diff identity, Python/MySQL versions, exact commands/exit codes/pass-fail-skip counts, sanitized target classification, browser workflows/viewports, evidence and blockers/next operator action. Historical six landing passes stay historical until rerun. Never fabricate checks or imply planning preview verifies persistence. Human review required before real personal data use.

**Current handoff**: NOT STARTED; revised-plan approval is the implementation blocker. MySQL connectivity/credentials/disposable schema are later runtime blockers, not reasons to restart requirements or omit source. No finished source archive delivered in this planning pass.# Project Plan

