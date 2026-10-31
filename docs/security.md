# Security

Django security, session and CSRF middleware are configured; password validators are configured. A secret is required from the environment or an ignored local .env file; environment variables take precedence. Authentication, ownership enforcement, upload validation, abuse protection and security tests are planned, not implemented. Never use real payment information. SQLite concurrency limits require explicit investigation.
