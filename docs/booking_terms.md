# Booking terms and cancellation policy

The authoritative terms and version are served by `GET /api/bookings/policy/` and shown in the application. New bookings require explicit acceptance of the current version; the server records the version and timestamp. Historical bookings have no invented acceptance record.

All eligible customer cancellations of paid bookings before their start incur a 5% fee on the recorded payment; the remaining amount is a simulated refund. The fee is rounded to two decimal places using ROUND_HALF_UP. An active unpaid reservation can be cancelled without a payment fee. Cancellation at or after the start and cancellation of expired holds are rejected. Existing completed refunds are not recalculated.

eSewa payments use the UAT test environment and refunds are simulations. No real money or card details are handled. Date-based booking previews are informational and do not hold inventory. Prices and availability are rechecked at reservation; cancellation amounts and eligibility are recalculated on confirmation.
