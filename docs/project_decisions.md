# Decisions

SQLite keeps this academic demonstration easy to run locally, at the cost of limited concurrent writes. A modular Django monolith and Vite proxy avoid unnecessary infrastructure and simplify session/CSRF integration. Individually bookable rooms simplify availability. Payments and refunds will be simulations only.

Hotel check-in and check-out are at 14:00 Asia/Kathmandu on the chosen dates, with an exclusive end. Vehicle starts and ends require explicit timezone offsets; each started 24-hour period costs one day. Durations are limited to 365 days. Holds default to 15 minutes and end no later than the reservation start; they are not payments.

Vehicle negotiation is tied to an existing vehicle booking. Messages remain available after the hold, but offers can change a price only while its unpaid hold is active. An offer is the total booking price, not a daily rate; accepting preserves the original unit-rate snapshot and replaces the total. A booking can have only one accepted fare through the service, including after reassignment.

Payments and refunds are demonstrations only. Payment uses the server-stored total, including any accepted vehicle fare. All eligible customer cancellations of paid bookings strictly before the start incur a 5% fee; previously completed refunds are not recalculated. The fee is rounded to two decimal places using ROUND_HALF_UP, and refund equals payment minus rounded fee. An active unpaid hold can be cancelled without a payment or refund record; expired holds and cancellations at or after start are rejected.

Current booking terms are versioned on the backend. New reservations require explicit acceptance of that version and store its version and acceptance time; old bookings retain null consent fields.

A hotel guest count is recorded for new reservations; legacy bookings retain null. Booking previews do not reserve availability and signed quotes expire after 15 minutes. Direct legacy booking API requests can omit a quote while retaining all server validation and price calculation. Cancellation preview never substitutes for the final locked calculation.
