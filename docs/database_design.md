# Database design
SQLite is configured and the initial accounts and Django migrations are applied. A minimal custom user extends Django’s AbstractUser. The role field stores customer, hotel owner or vehicle owner; Django’s is_superuser flag identifies super admins. A hotel has one assigned owner (protected from user deletion), name, location, description and optional image. A room belongs to one hotel and has a name unique within that hotel, capacity, Decimal nightly price, manual availability and optional image. Database constraints require positive capacity and price. Room and hotel images are stored in local media files. A vehicle belongs to a protected owner and stores name, location, description, condition, seating capacity, optional image, manual availability and Decimal daily road and off-road prices. Database constraints require positive capacity and road price and a strictly higher off-road price. Bookings, payments, messages, offers and reviews remain planned; the diagram includes planned relationships.

```mermaid
erDiagram
 USER ||--o{ BOOKING : makes
 USER ||--o{ HOTEL : owns
 HOTEL ||--o{ ROOM : contains
 USER ||--o{ VEHICLE : owns
 BOOKING ||--o{ PAYMENT : has
```
SQLite does not provide PostgreSQL-style row locking; booking concurrency must be tested and its limits documented in Phase 5.
