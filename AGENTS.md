# Project instructions

This is an existing local academic multi-vendor Django/DRF, React/Vite JavaScript and SQLite project. Use a modular Django monolith, ORM, sessions and CSRF; avoid unnecessary infrastructure. Keep code readable, accessible and tested. Enforce roles and ownership server-side, validate input and uploads, protect secrets, use Decimal for money, and document SQLite concurrency limits.

When the user says `continue`, read AGENTS.md, docs/phases.md, docs/implementation_history.md and relevant documentation; inspect the source, Git status and remote. Resolve pending completed-phase pushes or blockers first. Reconcile documentation with actual code. Complete Phase 9B, then 9C before Phase 10; outstanding browser checks are recorded in docs/manual_testing_checklist.md. Implement only the next incomplete phase or subphase using existing architecture and conventions. Run relevant checks and tests, update documentation with actual results, and stop after that phase until the next `continue`.

For each successfully completed phase, review and stage appropriate changes, check for secrets and excluded files, commit and push to origin/main, and verify the remote commit. The user has authorized these phase commits and pushes. Do not force-push, destroy user work, overwrite unrelated history, or commit secrets, .env, databases, .venv, node_modules or generated builds. Do not claim tests or pushes succeeded without verification. Record pending pushes and retry before new phase work. Report results using the requested phase report format.

Checks: `cd backend && ../.venv/bin/python manage.py test && ../.venv/bin/python manage.py check`; `cd frontend && npm run lint && npm run build`. See docs/setup_guide.md for environment configuration.
