# Phase roadmap

## Phase 0 — COMPLETE
Acceptance: environment and Git inspected; scaffold, SQLite, API proxy, instructions and documentation in place; dependencies installed; migrations, backend smoke tests, frontend lint/build and API proxy verified. Initial custom-user migration is applied; roles are deferred to Phase 1. The dependency audit has five moderate development-tool advisories; see testing.md. Git synchronization status is recorded in implementation_history.md.

## Phase 1 — COMPLETE
Customer registration, session login/logout, CSRF protection, customer/vendor roles, superuser access, server-side role checks, protected React dashboard route and authentication/security tests are implemented. Vendor object ownership and full dashboards arrive in later phases.

## Phase 2 — COMPLETE
Superusers manage hotel records and assignments; assigned hotel owners manage their hotel images and rooms, prices, images and manual availability. Backend ownership, upload and CSRF tests pass. Date-based availability and customer browsing are deferred to Phases 5 and 4.

## Phase 3 — COMPLETE
Vehicle owners manage their own listings, images, condition, seating, daily road and off-road prices and manual availability; superusers can manage and reassign all vehicles. Backend ownership, validation, image and CSRF tests pass. Customer browsing and date-based rentals are deferred to Phases 4 and 5.

## Phase 4 — COMPLETE
Public read-only hotel and vehicle listing and detail APIs and React pages provide location search, capacity and price filters, vehicle condition filtering and pagination. Manual availability is shown without claiming date-based booking availability; reservations remain Phase 5.

## Phase 5 — COMPLETE
Customers can reserve rooms and vehicles, with validated dates, Decimal price snapshots, temporary holds, expiration, scoped booking history and SQLite-compatible overlap checks. Payment confirmation, paid cancellation/refunds and their transitions are deferred to Phase 7.

## Phase 6 — COMPLETE
Vehicle booking participants can exchange messages and propose, counter, reject and accept total-fare offers with history. An accepted fare updates the active unpaid reservation total; payment and confirmation remain Phase 7.

## Interim — Super admin usability improvement
React administration provides superuser overview, account and vendor management, owner selection by username, listing management and reservation access. This does not change the remaining phase sequence.

## Phase 7 — COMPLETE
Simulated payment confirms active holds; customer cancellation records simulated refunds with exact boundary and Decimal rounding rules. Duplicate actions, CSRF, ownership and SQLite contention are tested. No real money is processed.

## Interim Phase 7.1 — Booking experience improvements

### Phase 7.1A — COMPLETE
Prospective 5% fee on all eligible paid cancellations, versioned server-side terms and explicit booking consent, with legacy records preserved. Basic terms and policy pages and an unchecked consent control are available. This subphase does not complete the broader redesign.

### Phase 7.1B — COMPLETE
Customer booking now includes guest selection, server-calculated availability/price review, signed quote revalidation, terms acceptance, temporary reservation and receipt. Cancellation uses a server-calculated preview and confirmation dialog; payment and refund records remain simulated. Interactive UI verification is pending.

### Phase 7.1C — COMPLETE
Responsive public homepage, catalog and detail layouts use actual listings, supported search filters, vendor uploads and a locally bundled generated travel image. Booking receipts and statuses retain the existing server-driven workflow. Image provenance is recorded in image_sources.md. Interactive visual and keyboard verification is outstanding; see testing.md.

## Phase 8 — COMPLETE
### Phase 8A — COMPLETE
Safe repeatable local demo setup creates fictional Kathmandu hotels, rooms, vehicles and accounts, with illustrative generated images and private credentials. Existing records are preserved. Interactive browser verification remains outstanding.

### Phase 8B — COMPLETE

Interim guest-booking authentication improvement: guest booking links now lead to customer registration or sign-in and return customers to the chosen listing; booking details must be reviewed again. Interactive browser verification remains outstanding.

#### Phase 8B.1 — COMPLETE
Customers can review their own paid, completed bookings once. Superusers complete eligible bookings after their end; completion records the actor and time. Public catalogs show actual averages, counts and paginated reviews. Interactive UI verification remains outstanding.

#### Phase 8B.2 — COMPLETE
Aangan public identity, original editable SVG roofline-and-road mark, light and dark wordmarks, compact icon and favicon, brand palette, shared navigation and account branding. Interactive visual and keyboard verification remain outstanding.

#### Phase 8B.3 — COMPLETE
Refined the homepage, listing cards and details, account forms, booking summaries, cancellation dialog and dashboard styling with responsive layouts. Interactive visual and keyboard checks remain outstanding.

### Phase 8C — COMPLETE
Isolated hotel and vehicle API journeys, full regression and security checks, local demo-data inspection and a manual browser checklist are documented. Browser, visual and keyboard interactions remain unverified because no browser surface was available. Phase 8 automated integration work is complete; manual checks remain outstanding.

## Phase 9 — COMPLETE
Acceptance: customer and vendor dashboards, booking history, management workflows and basic admin reporting.

### Phase 9A — COMPLETE
Role-scoped booking overview and recent reservations on customer, vendor and superuser dashboards; admin overview includes customer and manually available-room counts. Existing booking and management workflows remain in use. Browser verification is outstanding.

### Phase 9B — COMPLETE
Role-scoped booking search, validated type/status/date/period/road filters, stable sorting, existing pagination and direct booking links in history and dashboards. Interactive browser and mobile verification remain outstanding.

### Phase 9C — COMPLETE
Superuser and current-vendor scoped booking and simulated financial reports with optional Kathmandu booking-start dates. Totals use recorded payments and refunds, with no historical recalculation. Interactive browser verification remains outstanding.

## Phase 10 — NOT STARTED
Acceptance: full integration and security testing, fixes, configurable demo data, UI cleanup, complete documentation and viva guide.

Later phases have all tasks pending; split into documented subphases if needed. No other blockers identified yet.
