# Implementation history

## 2026-10-30 — Phase 0 (partial)
Inspected empty directory, initialized Git, checked Python 3.12.4, Node 24.21.0, npm 11.19.0 and Git 2.39.5. Created a Python virtual environment, Django/DRF configuration and health endpoint scaffold, React/Vite scaffold and proxy, ignore rules, environment example and initial project documentation. Created a minimal accounts custom user model to avoid changing the user model after initial migrations; role behavior is deferred. No migrations were generated.

Commands: `python3 -m venv .venv`; `pip install 'Django>=5.2,<5.3' 'djangorestframework>=3.16,<3.17'` failed because registry DNS resolution was unavailable; `npm install --offline --prefix frontend` failed because the cache lacks @eslint/js. The Django project was written manually because django-admin was unavailable. Dependency installation, migrations, backend tests, frontend lint/build and live API communication remain unverified. Do not mark Phase 0 complete until these pass. Generate the initial accounts migration before applying migrations.

`python3 -m compileall -q backend` passed. `npm run lint --prefix frontend` and `npm run build --prefix frontend` failed because eslint and vite are not installed.

## 2026-10-31 — GitHub backup preparation
Prepared Git ignore rules for local dependencies, databases, environment files, logs and common credential files. Remote inspection was attempted but Git could not resolve github.com; GitHub CLI is not installed. Phase 0 remains partial.

## 2026-10-31 — Phase 0 verification retry
Re-read project instructions, roadmap, history, architecture and database design; inspected the existing scaffold and Git state. Retried `.venv/bin/pip install --retries 1 --timeout 5 -r backend/requirements.txt`: it failed because the package registry hostname could not be resolved. Retried `npm install --offline --prefix frontend`: it failed because `@eslint/js` is not cached. A normal npm install was interrupted after it did not complete. No migrations, backend tests, frontend checks or API integration checks could be run without dependencies. Phase 0 remains partial; Phase 1 was not started.

## 2026-10-31 — Phase 0 recovery and completion
Inspected all Markdown documentation, source, Git and remote; confirmed Python 3.12.4, Django 5.2.18, DRF 3.16.1, Node 24.21.0 and npm 11.19.0. Existing `accounts/0001_initial` and built-in migrations are applied to SQLite; preserved the database and custom user. Added a simple ignored local .env loader with process environment precedence and generated a private local secret. Added smoke tests for environment precedence and a persisted user with a hashed password; the health test already existed. Excluded generated dist from ESLint after lint reported 124 generated-file errors. Updated AGENTS.md, README, setup, security, API, database, roadmap and testing documentation. No new migration or database schema change.

Django test: 3 passed; system check: no issues; migration check: no changes; frontend lint and build passed, including lint after build. Live Vite proxy returned the Django health response after sandbox local-port permission was granted. npm audit initially failed sandbox DNS; with network access it reported 5 moderate ESLint/minimatch development dependency advisories. Its suggested major-version change was not forced. GitHub remote was empty on inspection. Phase 0 commit `78f393ab020b33315a801f1c5013e77290130016` was pushed to origin/main and verified with git ls-remote. This record is in a follow-up documentation commit. Remaining issue: development dependency advisories.

## 2026-10-31 — Phase 1 authentication and roles
Implemented customer registration and session login/logout with CSRF, custom customer and vendor roles, superuser-aware server-side role checks, Django admin role management and a protected React dashboard route. Added `accounts.0002_user_role`, applied to the existing SQLite database; existing users default to customer. Changed accounts models, views, permissions, URLs, admin and tests; config URLs; frontend UI and styling; and README, role, setup, security, architecture, API, database, roadmap and testing docs. Vendor object ownership is deferred to the corresponding listing phases.

From backend: 10 tests passed, system check passed, no pending model changes, and the role migration applied. Frontend lint and build passed; Vite warned about ignored React Router `use client` directives. An initial test command from the repository root discovered zero tests; rerunning from backend discovered the suite. Browser interaction was not verified because the in-app browser was unavailable. Git commit and push pending. Remaining issues: prior npm audit advisories and interactive UI verification.
