# Database design
SQLite is configured and the initial accounts and Django migrations are applied. A minimal custom user extends Django’s AbstractUser. The role field stores customer, hotel owner or vehicle owner; Django’s is_superuser flag identifies super admins. A hotel has one assigned owner (protected from user deletion), name, location, description and optional image. A room belongs to one hotel and has a name unique within that hotel, capacity, Decimal nightly price, manual availability and optional image. Database constraints require positive capacity and price. Room and hotel images are stored in local media files. A vehicle belongs to a protected owner and stores name, location, description, condition, seating capacity, optional image, manual availability and Decimal daily road and off-road prices. Database constraints require positive capacity and road price and a strictly higher off-road price. A booking belongs to one customer and exactly one room or vehicle; it stores timezone-aware start/end, hold expiry, status and Decimal unit/total price snapshots. Foreign keys protect booked resources and customers from deletion; database checks enforce one resource, valid road type/status, positive prices and ordered times. Payments, messages, offers and reviews remain planned; the diagram includes planned relationships.

```mermaid
erDiagram
 USER ||--o{ BOOKING : makes
 USER ||--o{ HOTEL : owns
 HOTEL ||--o{ ROOM : contains
 USER ||--o{ VEHICLE : owns
 BOOKING ||--o{ PAYMENT : has
```
SQLite has no row-level locks or native overlap exclusion constraint. Reservation creation begins a transaction with a no-op resource UPDATE to acquire SQLite’s database write lock before reading availability and inserting; concurrent writers serialize or receive a retryable 503 on lock/busy errors. A simultaneous reservation test passed using Django’s shared in-memory SQLite test database. This protects writes through the reservation service on one SQLite database, not direct database writes or future code that bypasses the protocol. Test real deployment workloads separately; SQLite remains unsuitable for high concurrency.
