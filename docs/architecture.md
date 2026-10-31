# Architecture
Planned modular Django monolith with SQLite and a React SPA. The current application provides a health endpoint, session authentication, hotel/room and vehicle management, and public read-only catalog APIs; booking apps do not exist yet. Vite proxies `/api` to Django during development. Django sessions and CSRF protect authentication; React uses the same-origin Vite proxy. Django apps currently own accounts, hotels and vehicles; future apps will provide bookings, payments, messages and reviews. Booking workflows and authorization will be documented as implemented.

```mermaid
graph LR
 Browser[React SPA] -->|/api via Vite proxy| Django[Django and DRF]
 Django --> SQLite[(SQLite)]
```
