# Aangan manual testing checklist

Interactive browser, mobile and keyboard verification is **not yet verified**. Record the date, browser/version, screen size and pass/fail for each item below. Use only fictional accounts and listings. Booking, payment, cancellation, review and management actions change the local database: use disposable test data or a separate test database, not existing customer bookings. Payments and refunds are simulations; never enter real card details.

## Start the application

1. From `backend/`, run `../.venv/bin/python manage.py runserver` after following [local setup](setup_guide.md). In another terminal run `npm run dev` from `frontend/`. Open `http://127.0.0.1:5173/`.
2. For existing demo account names and credential-file instructions, see [local setup](setup_guide.md). Keep `.local/demo_credentials.txt` private; do not paste passwords into reports. A superuser requires separate credentials. If the demo dataset is missing, review the seed instructions before running it.

## Guest and customer journeys

- [ ] Sign out. Browse hotels and vehicles, search Kathmandu and open a listing. Expected: public details, actual prices and review counts load; demo imagery is labelled illustrative.
- [ ] Select **Book this room** while signed out. Expected: registration explains the customer account requirement and offers sign-in. Register a disposable customer, or select sign-in for an existing customer. Expected: return to the selected hotel and room; re-enter dates and guests. Repeat with a vehicle and verify its selected vehicle is restored. No booking should be created by signing in.
- [ ] Choose a future hotel stay and valid guest count; review availability. Expected: quote reflects the listed nightly rate and stay length. Accept the terms and continue to reservation and payment. Expected: eSewa UAT opens; after a successful test payment and server verification, the booking is CONFIRMED with a test-payment receipt.
- [ ] On a separate future vehicle reservation, select pickup/return and road type. Expected: quote uses the selected road/off-road daily rate and each started 24-hour period. Review, accept terms, reserve and pay. Expected: a confirmed reservation in booking history. Seating is a catalog filter; the vehicle booking form does not record or validate passenger count.
- [ ] For a disposable paid booking whose start is still in the future, open cancellation preview. Expected: the recorded payment, a 5% fee and the remaining 95% simulated refund are displayed; e.g. NPR 3,500, NPR 175 and NPR 3,325. Keep Booking leaves it unchanged. Confirm Cancellation changes it to CANCELLED and shows the refund; repeat cancellation must not succeed. An unpaid hold has no payment fee. Previously completed refunds are not recalculated.
- [ ] Sign out, then attempt a protected booking/history action. Expected: customer-only actions are inaccessible until signed in again.

## Vehicle negotiation and reviews

- [ ] Create an unpaid vehicle reservation using the negotiate-fare option and a disposable customer, then open its conversation and send an offer. Sign in as its assigned vehicle owner in a separate session and accept or counter it. Expected: only participants see the conversation; the accepted total appears on the booking. eSewa UAT uses that total; offers cannot change the paid booking.
- [ ] Using disposable paid bookings **after their end time**, sign in as their customer and submit separate hotel and room reviews for a stay, and a vehicle review for a rental. Expected: each review appears only on its matching public listing or room, counts and averages update, and duplicate reviews for the same target are rejected. An eligible CONFIRMED booking can be reviewed without admin completion; the superuser may still mark it completed after its end. Check an upcoming or cancelled booking cannot be reviewed. Do not alter dates or existing historical bookings to manufacture reviews.

## Vendor and admin checks

- [ ] Sign in as each demo owner. Expected: hotel owners see their assigned hotels and rooms, vehicle owners see their own vehicles and their relevant bookings. A vendor cannot access another vendor's management records or administration pages. Avoid editing real listings; use disposable records if testing write operations.
- [ ] Sign in as a superuser. Open the administration overview, users, vendor lists, hotels, vehicles and reservations. Verify owner selectors show usernames. Use disposable records for creation or reassignment; do not modify real account roles or passwords.

## Responsive and accessibility review

- [ ] Open customer, hotel-owner, vehicle-owner and superuser dashboards. Expected: summary counts and recent bookings match each role's own accessible booking history; expired unpaid holds show as expired. The superuser overview shows customer and available-room counts.
- [ ] As each role, open Bookings and filter by hotel/vehicle, status, upcoming/current/past and Kathmandu start/end-date ranges. Search a listing or room name and a reference with or without `#`; select oldest/newest, use previous/next when enough records exist, and select Clear filters. Expected: only authorized matches appear, counts and pages agree, and clearing restores all accessible bookings. Select a dashboard row or View booking details and verify it opens the selected scoped booking. Test filters and actions on mobile and with a keyboard.
- [ ] As a superuser and each vendor, open Demo reports, filter booking start dates and clear them. Expected: booking counts and recorded simulated gross, fees and refunds match only the role's accessible bookings; net equals gross minus refunds. Customers cannot access reports. Test a historical refund as stored and avoid changing existing records. Reassignment changes which vendor can see the associated historical totals.

- [ ] Check homepage, listing, detail, auth, booking, dashboard and footer at desktop, tablet and narrow mobile widths. Expected: readable text, appropriately cropped images, no unwanted page-level horizontal scrolling and usable controls.
- [ ] Navigate by keyboard through the menu, search, form controls, review choices and cancellation dialog. Expected: visible focus, meaningful labels, menu expanded state, and dialog controls reachable and dismissible.
- [ ] Check loading, validation, empty and error messages; confirm the logo, favicon, terms and cancellation links are present. Check an image fallback using a disposable listing without an image.

## Record a defect

Record the page and role, exact steps, expected and actual behavior, date/time, browser/version and viewport. Include a screenshot only if it contains no credentials, personal information or private booking data. Do not include passwords or session cookies.
