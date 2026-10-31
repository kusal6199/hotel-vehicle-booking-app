# Security

Django security, session and CSRF middleware and password validators are configured. A secret is required from the environment or an ignored local .env file; environment variables take precedence. Authentication uses Django password hashing, HttpOnly session cookies and CSRF-protected registration, login and logout. Public registration cannot assign vendor, staff or superuser privileges. Server-side role checks return 401/403; superuser status comes from Django. Automated tests exercise these boundaries. Django admin manages users and roles subject to its permissions.

Object ownership enforcement, upload validation and abuse protection are planned for later phases. Login rate limiting is not implemented; this is a local academic application. Never use real payment information. SQLite concurrency limits require explicit investigation.
