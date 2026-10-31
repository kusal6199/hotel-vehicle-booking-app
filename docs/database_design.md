# Database design
SQLite is configured and the initial accounts and Django migrations are applied. A minimal custom user extends Django’s AbstractUser. The role field stores customer, hotel owner or vehicle owner; Django’s is_superuser flag identifies super admins. Planned entities: users, hotels, individually bookable rooms, vehicles, bookings, payments, messages, offers and reviews. Relationships and constraints are provisional until implemented.

```mermaid
erDiagram
 USER ||--o{ BOOKING : makes
 USER ||--o{ HOTEL : owns
 HOTEL ||--o{ ROOM : contains
 USER ||--o{ VEHICLE : owns
 BOOKING ||--o{ PAYMENT : has
```
SQLite does not provide PostgreSQL-style row locking; booking concurrency must be tested and its limits documented in Phase 5.
