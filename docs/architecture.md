# Architecture
Planned modular Django monolith with SQLite and a React SPA. The current scaffold exposes a health endpoint; booking apps do not exist yet. Vite proxies `/api` to Django during development. Sessions and CSRF are planned for Phase 1. Future Django apps will own accounts, vendor listings, bookings, payments, messages and reviews. Booking workflows and authorization will be documented as implemented.

```mermaid
graph LR
 Browser[React SPA] -->|/api via Vite proxy| Django[Django and DRF]
 Django --> SQLite[(SQLite)]
```
