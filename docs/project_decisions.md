# Decisions

SQLite keeps this academic demonstration easy to run locally, at the cost of limited concurrent writes. A modular Django monolith and Vite proxy avoid unnecessary infrastructure and simplify session/CSRF integration. Individually bookable rooms simplify availability. Payments and refunds will be simulations only.

Hotel check-in and check-out are at 14:00 Asia/Kathmandu on the chosen dates, with an exclusive end. Vehicle starts and ends require explicit timezone offsets; each started 24-hour period costs one day. Durations are limited to 365 days. Holds default to 15 minutes and end no later than the reservation start; they are not payments.
