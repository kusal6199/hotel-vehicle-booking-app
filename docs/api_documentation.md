# API

`GET /api/health/` returns `{"status":"ok"}` without authentication.

Authentication endpoints use same-origin Django sessions. `GET /api/auth/session/` returns `{"user": null}` or a user object with id, username and role, and sets the CSRF cookie. Send its `csrftoken` value in `X-CSRFToken` for each POST; login and registration rotate the token, so read the latest cookie. Session cookies are HttpOnly.

- `POST /api/auth/register/`: JSON username, optional email, password1 and password2. Creates and signs in a customer; returns 201 and user. Validation errors return 400 with `errors`.
- `POST /api/auth/login/`: JSON username and password; returns user or 400 for invalid credentials.
- `POST /api/auth/logout/`: clears the session and returns a null user.
- `GET /api/auth/dashboard/`: requires authentication; returns the user or 401.
- `GET /api/auth/access/<role>/`: requires that role or superuser status; accepts customer, hotel_owner or vehicle_owner; returns 401, 403 or 404 on failure.

CSRF failures return 403.

Hotel management uses session authentication and the same CSRF header for writes. Superusers can access all hotels; hotel owners see only their assigned hotels. Customers and vehicle owners are denied; inaccessible objects return 404. Send JSON for text-only operations or multipart form data for images.

- `GET /api/hotels/` lists accessible hotels; superusers can `POST` a hotel with name, location, optional description, active hotel-owner user ID as `owner`, and optional image.
- `GET /api/hotels/<id>/` retrieves an accessible hotel. Superusers may `PATCH` its details or owner and `DELETE` it; assigned owners may `PATCH` only its image and cannot delete it.
- `GET` or `POST /api/hotels/<id>/rooms/` lists or creates rooms. `GET`, `PATCH`, `PUT` or `DELETE /api/hotels/<id>/rooms/<room-id>/` manages a room belonging to that hotel. Fields: name, optional description, positive capacity, positive `price_per_night` with two decimal places, `is_available` and optional image.
- Uploads accept JPEG or PNG, at most 5 MB and 16 megapixels; sanitized PNG files are returned via `image_url`. Reservation creation checks date-based overlap; catalog availability remains a manual flag.

Vehicle management uses the same session and CSRF protection. `GET /api/vehicles/` lists the authenticated vehicle owner's records, or all records for a superuser. `POST /api/vehicles/` creates a vehicle; owners are assigned automatically, while a superuser supplies an active vehicle-owner user ID as `owner`. `GET`, `PATCH`, `PUT` and `DELETE /api/vehicles/<id>/` manage an accessible vehicle. Owners cannot reassign vehicles; a superuser may. Inaccessible vehicles return 404.

Fields are name, location, optional description, condition (`new`, `excellent`, `good` or `fair`), positive seating_capacity, positive Decimal road_price_per_day, off_road_price_per_day strictly greater than the road price, is_available, and optional image. Prices are per day. JSON or multipart is accepted; images follow the hotel upload rules. The listing flag is manual; reservation creation checks date-based overlap.


Public catalog endpoints require no login and accept GET only. Lists return `count`, `next`, `previous` and `results`, with 12 results per page; pass `page` to navigate.

Phase 8A demo listings use these existing endpoints; no demo-seed API was added. Demo images and descriptions are illustrative.

Public hotel, room and vehicle objects expose `average_rating` (null when unrated) and `review_count`. `GET /api/reviews/hotels/<id>/`, `/api/reviews/rooms/<id>/` and `/api/reviews/vehicles/<id>/` return paginated reviews with rating, comment, date and customer username; no customer contact details are exposed. `GET` and `POST /api/reviews/bookings/<id>/?target=hotel|room|vehicle` access the customer’s own review for a matching booking target. For older callers, omitting `target` selects hotel or vehicle based on the booking. POST accepts only `rating` (1–5) and a nonblank `comment` (maximum 2000 characters) and requires session CSRF. The server checks an active customer, ownership, paid/unrefunded status, CONFIRMED or COMPLETED status and an elapsed end time. Each booking may have one review for each applicable target; reviews cannot be edited. Booking responses provide a server-calculated `review_eligible` flag. `POST /api/bookings/<id>/complete/` remains a superuser action and records the actor and timestamp for an eligible ended booking.

- `GET /api/browse/hotels/`: optional case-insensitive `location`, minimum `guests` per room and `max_price` per night. Capacity and price must match the same manually available room. The displayed `min_price` is the lowest manually available room price at the hotel regardless of filters, or null if none. Hotels without available rooms remain visible without room filters.
- `GET /api/browse/hotels/<id>/`: public hotel details and manually available rooms.
- `GET /api/browse/vehicles/`: optional case-insensitive `location`, minimum `seats`, `max_price` for the road rate per day and `condition`. Only manually available vehicles are returned.
- `GET /api/browse/vehicles/<id>/`: public vehicle details, including the owner username and both daily rates.

Only listings owned by active users with the corresponding vendor role are public. Invalid filters return 400. The available flag is not a date-based booking guarantee.


Bookings use session authentication; writes require `X-CSRFToken`. Only customers may create reservations. Prices, ownership, status and expiry are server-controlled; client-supplied price or status fields are ignored.

- `POST /api/bookings/hotel/`: `room_id`, `check_in` and `check_out` as ISO dates, optional `guests` (defaults to 1, constrained by room capacity), plus `terms_accepted: true` and the current `terms_version`. Both boundaries are 14:00 Kathmandu, with checkout exclusive. Price is nightly rate times nights.
- `POST /api/bookings/vehicle/`: `vehicle_id`, ISO `start_at` and `end_at` with UTC offset, and `road_type` (`road` or `off_road`), plus `terms_accepted: true` and the current `terms_version`. Each started 24-hour period is charged as a day.
- Start must be in the future, end after start, and duration at most 365 days. Unavailable resources or overlapping active reservations return 409; nonexistent resources return 404. SQLite lock contention returns retryable 503.
- `GET /api/bookings/` is paginated at 25; `GET /api/bookings/<id>/` is scoped to the customer, current listing owner or superuser. Unpaid elapsed holds are reported as `EXPIRED`, even before persistence. `expire_reservations` persists expired holds, and new reservations also persist expired holds on the same resource. There is no background scheduler.

  Booking-list query parameters: `type=hotel|vehicle`; `status=RESERVED|CONFIRMED|CANCELLED|COMPLETED|EXPIRED`; `date_from` and `date_to` as inclusive ISO dates for the booking **start**, and `end_from` and `end_to` for its **end**, all in Asia/Kathmandu; `period=upcoming|current|past`; `ordering=newest|oldest` by creation time and ID; `search` for hotel, room or vehicle name or a numeric reference (optionally prefixed `#`); and exact `reference`. Upcoming means start after now, current means start at/before now and end after now, and past means end at/before now; these time filters include every status. `resource_id` selects hotel or vehicle ID and requires `type`; `room_id` requires `type=hotel`; `road_type=road|off_road` requires `type=vehicle`. These ID filters are optional API parameters; the UI uses name/reference search. RESERVED excludes elapsed holds and EXPIRED includes them without a write. Unknown, repeated, out-of-range or invalid filters return 400; out-of-range pages return 404. Scope is applied before all filters, including exact reference and resource IDs.

- `GET /api/bookings/dashboard/` requires a session and returns `summary` counts for total, reserved, confirmed, cancelled, completed, expired, upcoming, hotel and vehicle bookings plus up to five recent booking records. Scope is identical to booking history: customer-owned, currently assigned vendor listings or all for a superuser. Reserved holds past expiry count as expired without updating the database; upcoming includes active holds or confirmed bookings with a future start.

- `GET /api/bookings/report/` requires a superuser or hotel/vehicle owner session. Optional `date_from` and `date_to` are inclusive booking **start** dates in Kathmandu; invalid, repeated or unknown parameters return 400. Returns `bookings` counts by type, status and upcoming, and `demo` payment/refund counts, `gross_payments`, `refunds`, `cancellation_fees` and `net_collections` as two-decimal strings. Amounts are recorded simulated transactions associated with selected bookings, irrespective of transaction date; net equals gross minus refunds and includes retained fees. Vendors see bookings for their currently assigned listings, so reassignment also changes historical report scope. No real money is represented.

Status values are RESERVED, CONFIRMED, CANCELLED, COMPLETED and EXPIRED. Phase 5 creates RESERVED and expires elapsed holds; no public endpoint can arbitrarily change status. Demo payment confirms an active hold; eligible customer cancellation and simulated refunds are available. Superusers can complete eligible paid bookings after their end. Existing booking history prevents deleting its hotel, room or vehicle; management endpoints return 409.


Vehicle booking conversations require an authenticated customer or the currently assigned vehicle owner; writes use session CSRF. They are private to the participants, including from superusers. Initiation is idempotent per booking and owner.

- `GET /api/conversations/` lists the caller's conversations, paginated 50 per page. `POST /api/conversations/` with `booking_id` opens a vehicle booking conversation for its customer and current owner.
- `GET /api/conversations/<id>/` returns its participants and `current_owner` flag. `GET`/`POST /api/conversations/<id>/messages/` lists newest-first or sends `text` (1–2000 characters); lists are paginated 50 per page.
- `GET`/`POST /api/conversations/<id>/offers/` lists newest-first or sends an `amount` representing the total booking price. One pending offer is allowed per conversation. A participant's new offer counters the other participant's pending offer; sending another while one's own offer is pending returns 409.
- `POST /api/conversations/<id>/offers/<offer-id>/accept/` or `/reject/` responds to the other participant's pending offer. Accepting atomically stores the agreed total in the booking, preserves the original unit price and does not pay or confirm it. Accepted fares cannot be replaced through the negotiation service. Offers require a RESERVED, unexpired hold; messages may continue after expiry.

Responses use 404 for inaccessible conversations, 403 for responding to one's own offer, 409 for invalid state or closed conversations and 503 for SQLite lock contention. On ownership change the customer retains read-only old history, the former owner loses access and the new owner can start a separate conversation. No scheduler or live socket is required.


Administration endpoints require a superuser session and CSRF for writes. `GET /api/administration/overview/` returns dashboard counts. `GET /api/administration/users/` accepts `search`, `role` and `status`; `role=hotel_owner` or `vehicle_owner` with `eligible=true` returns active, non-superuser owner candidates. Responses contain only ID, username, email, effective role and active status. `POST /api/administration/users/` creates a vendor with username, optional email, password1, password2 and a hotel_owner or vehicle_owner role. `PATCH /api/administration/users/<id>/` accepts role or is_active for non-superusers; reassign listings before changing an owner's role. Passwords and privilege flags are never returned. Existing hotel and vehicle management responses also include the read-only `owner_name`.


Demo payment and cancellation require the booking customer and session CSRF. Both POSTs accept an empty JSON object only; they reject client-supplied amounts, card details or other fields.

- The historical `POST /api/bookings/<id>/demo-payment/` endpoint is disabled by default and returns 404; it cannot confirm bookings in normal operation.
- `POST /api/bookings/<id>/cancel/` cancels an unexpired unpaid hold without a payment/refund, or a CONFIRMED demo-paid booking strictly before its start with one simulated refund. Every eligible paid cancellation before start has a 5% fee; previously completed refunds are not recalculated. The fee uses Decimal ROUND_HALF_UP to two places and the refund is the recorded payment minus that fee. At or after the start, expired holds, repeated cancellations and other invalid states return 409.
- Booking list and detail responses include `payment` (null or the amount and time) and its `refund` (null or amount, fee and time). Access remains scoped to the booking customer, current listing owner or superuser.

No real money, card or payment credentials are handled. SQLite contention returns 503; direct database writes outside the service are not protected by the workflow.

`GET /api/bookings/policy/` returns the current backend policy version, terms, hold duration and cancellation percentage. New booking requests must explicitly accept that exact version; booking responses include the server-recorded `terms_version`, `terms_accepted_at`, `guests` and `cancelled_at` (historical values may be null), plus billing units, negotiated status and an estimated cancellation amount.


Booking and cancellation previews are scoped to authenticated customers; preview POSTs require CSRF.

- `POST /api/bookings/preview/hotel/` accepts `room_id`, `check_in`, `check_out` and `guests`. `POST /api/bookings/preview/vehicle/` accepts `vehicle_id`, `start_at`, `end_at` and `road_type`. The server checks current availability and returns an itemized amount, fee/refund estimate, hold duration and a signed `quote_token`. This creates no hold.
- Include that token in the corresponding reservation request to recheck the reviewed customer, listing, dates, capacity, price and policy under the reservation lock. Tokens expire after 15 minutes. Changes or an invalid token return 409. For compatibility a direct reservation can omit the token; it still requires current terms acceptance and server-side validation and pricing.
- `GET /api/bookings/<id>/cancellation-preview/` returns the recorded paid amount, fee percentage, fee and simulated refund for an eligible booking owned by the customer. It makes no change. `POST .../cancel/` recalculates under lock; a preview does not guarantee later eligibility. New cancellations set `cancelled_at`.

### eSewa UAT

- `POST /api/bookings/<id>/esewa/start/` requires the booking customer, CSRF and an empty JSON object. It creates a single UAT attempt with a snapshot of the booking total and returns the UAT form URL and signed fields. Other payment, cancellation and fare-change actions are blocked while the payment is unresolved.
- `POST /api/bookings/esewa/<transaction-uuid>/check/` requires the booking customer and CSRF. It accepts `{}` for a status check, or `{"data": "<base64 response>"}` to validate a signed success return before checking the UAT status service. It returns `paid`, `pending`, `uncertain`, `failed` or `needs_review`; only matching server-verified `COMPLETE` can confirm an unexpired and unchanged booking. `NOT_FOUND` remains uncertain. A late completion requires review. Booking responses include `esewa_attempt` status and UUID; recorded payments expose their method. All refunds remain simulated.

- `POST /api/bookings/checkout/hotel/` and `/api/bookings/checkout/vehicle/` require the same fields as their reservation endpoints, including a signed `quote_token` and current terms acceptance. The server creates the hold and UAT payment attempt in one transaction, then returns `booking_id`, `payment_url` and the signed form fields. The booking remains unpaid until the eSewa UAT status is verified. If the response is lost, check the booking history rather than submitting again.
