# Architecture
Planned modular Django monolith with SQLite and a React SPA. The current application provides a health endpoint, session authentication, hotel/room and vehicle management, and public read-only catalog APIs a booking engine, simulated payments and database-backed vehicle reservation conversations with polling. Vite proxies `/api` to Django during development. Django sessions and CSRF protect authentication; React uses the same-origin Vite proxy. Django apps currently own accounts, hotels, vehicles, bookings, negotiations and simulated payments; reviews are implemented. Booking workflows and authorization will be documented as implemented.

```mermaid
graph LR
 Browser[React SPA] -->|/api via Vite proxy| Django[Django and DRF]
 Django --> SQLite[(SQLite)]
```

The current booking policy is defined in Django and exposed read-only to the React terms page and reservation form. New reservations must accept that version; cancellation calculations use the recorded payment.

Django calculates booking previews and signs the displayed details; the reservation service rechecks the quote, price and availability under its existing SQLite write lock. Cancellation preview and execution share the same server-side calculation. React presents the guided flow and receipt-style history.

The public homepage and catalog share React listing cards and the existing read-only catalog APIs. The homepage sends only supported location and room-guest or vehicle-seat filters; dates are selected in the existing reservation form. A bundled generated hero and CSS fallbacks do not replace vendor-uploaded listing images. The redesign does not change authorization, prices, booking services or database schema.

The reviews app stores at most one review per booking and target (hotel, room or vehicle). Superuser completion and customer review submission acquire the SQLite booking write lock and recheck eligibility. Public catalog queries use correlated aggregates for counts and averages; paginated review endpoints derive the listing through the booking. React renders customer review forms, public reviews and admin completion controls.

The shared React header and footer use the Aangan SVG wordmark; account pages use the light-surface version. A compact SVG favicon is served from Vite's public assets. Shared CSS variables define the brand palette and system-font stack; navigation uses route-aware links and a labelled, expandable mobile menu. This identity does not change APIs or persistence.

Guest booking actions carry an internal listing-and-room anchor through React Router state to registration and sign-in. Only validated hotel-room or vehicle detail paths may be used after customer authentication; users must re-enter and review booking details. No booking is created during authentication.

Phase 8B.3 refines shared typography, public catalog and detail styles, account and dashboard surfaces, booking forms and cancellation presentation without changing backend data or financial calculations.

Phase 9A shares the existing booking ownership scope between history and a read-only dashboard summary. Django counts statuses and upcoming bookings, including elapsed unpaid holds as expired, and returns at most five recent scoped bookings. The same React component is used by customer, vendor and superuser dashboards.

Phase 9B applies validated booking-history filters in Django after the existing role scope, using Kathmandu start/end-date boundaries and stable created-time/id sorting. The React history sends filters as query parameters and uses existing paginated results; direct dashboard links select a scoped booking reference.

Phase 9C adds a read-only report for superusers and currently assigned vendors. Booking counts use ORM aggregates; payment and refund model Decimal values are summed in Python within a consistent read transaction to avoid SQLite floating-point SUM rounding. Date filters select bookings by start date, not payment date. Historical refunds are reported as stored.
