# Local setup
Requires Python 3.12+, Node.js and npm. From the project root:

```sh
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
```

Create a stable local secret once, without overwriting an existing `.env`:

```sh
.venv/bin/python -c 'import os, secrets; fd = os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, ("DJANGO_SECRET_KEY=" + secrets.token_urlsafe(50) + "\nDJANGO_DEBUG=1\n").encode()); os.close(fd)'
```

The root `.env` is ignored by Git. Settings read simple unquoted `KEY=value` lines for `DJANGO_SECRET_KEY` and `DJANGO_DEBUG` only; process environment variables take precedence. Keep the secret private and stable. If `.env` already exists, preserve it and configure these values as needed. Debug defaults to off if unspecified.

```sh
cd backend
../.venv/bin/python manage.py migrate
../.venv/bin/python manage.py runserver
```

In a second terminal: `cd frontend && npm install && npm run dev`. Open the URL printed by Vite. The SQLite database is created by migrations.

To add fictional Kathmandu demo data, run `../.venv/bin/python manage.py seed_demo_data --dry-run` from `backend/` to preview counts, then omit `--dry-run` to create the accounts, four hotels with two rooms each, and four vehicles. The command preserves existing matching records and passwords and stops on conflicting account privileges or listing owners. Newly generated random passwords are saved only to the ignored `.local/demo_credentials.txt` in the project root (private directory and mode 600 file); view this file locally to sign in. Existing accounts retain their passwords and are not added to the file. Do not share or commit this file. A second run does not create duplicates. Generic generated pictures are illustrative, not actual hotels or vehicles; media files are stored locally. No demo bookings or reviews are created.

Create the first Django superuser with `../.venv/bin/python manage.py createsuperuser` from `backend/`. Sign in through React to open the super admin dashboard. Use its vendor pages to create hotel and vehicle owners, and select active owners by username when creating or reassigning listings. The Users page can change non-superuser roles or account status; reassign listings before changing an owner's role. Deactivating a vendor makes their listings unavailable to customers. Django Admin at `/admin/` remains available for maintenance.

Hotel owners can manage their assigned rooms, and vehicle owners can manage their vehicles. Images are stored under ignored `backend/media/`; Vite proxies `/media` to Django while `DJANGO_DEBUG=1`. Replacing images or deleting records does not automatically remove old media files. Availability flags are manual; reservations also check date conflicts. Vehicle prices are per day and the off-road rate must exceed the road rate.

Visitors can use the Hotels and Vehicles navigation links to search the public catalog. Create vendor users and listings as described above or use the optional demo seed. Availability shown is manual and does not check dates.

The homepage search sends location and guest or passenger capacity to the catalog; select dates and check their availability on a listing page. The decorative hero is bundled locally, while listing photos come from vendor uploads and show a fallback when unavailable. See image_sources.md for provenance.

Customers can reserve from a listing detail page and view their bookings. The unpaid hold defaults to 15 minutes, configurable before starting Django with `BOOKING_HOLD_MINUTES` as a positive integer; it expires no later than the booking start. Customers can confirm an active hold with a simulated payment from Bookings; no real money or card details are used. Expired holds do not block new reservations and display as expired. To persist elapsed statuses manually, run `../.venv/bin/python manage.py expire_reservations` from `backend/`; no scheduler is installed. Existing bookings prevent deleting their listing to preserve history.

For vehicle fare negotiation, create a vehicle reservation as a customer, then open **Messages and fare offers** from its booking. The vehicle owner can open the same conversation from their booking list. Send messages or propose total-price offers; the other participant may accept, reject or counter. Offers must be resolved during the active unpaid hold. Conversation updates poll every 15 seconds while the page is open; acceptance does not itself pay or confirm a booking.

Customers can cancel an active unpaid hold or a confirmed eSewa UAT-paid booking before its start from Bookings. Any eligible cancellation of a paid booking before start incurs a 5% fee on the recorded payment, with the remainder refunded in the simulation. Previously completed refunds are unchanged. The screen shows the simulated payment and any refund.

Before reserving, review the booking terms and cancellation policy and check the consent box. Existing bookings remain readable without an acceptance record.

From a hotel or vehicle detail page, choose dates and (for a room) guest count, select **Review availability and price**, review the summary, accept the terms and select **Continue to reservation and payment**. A transaction creates an unpaid hold and an eSewa UAT attempt together; the browser then opens eSewa. The booking is confirmed only after server verification. A vehicle customer may instead reserve first to negotiate the fare. The preview is not a hold. If the checkout result is uncertain, check Bookings before trying again.

Guests who select a room or vehicle are guided to register or sign in; a customer returns to the selected listing and room afterward. Dates and other form entries must be entered again, then reviewed and explicitly confirmed. Vendor and administrator accounts cannot place customer bookings.

After a paid, unrefunded confirmed or completed booking has ended, its customer can submit reviews from Bookings. Hotel stays support separate hotel and room reviews; vehicle rentals support one vehicle review. Customers can see hotel and vehicle reviews on listing pages and room reviews within each room. An admin may still mark an eligible ended booking completed; this is not required to review. No demo reviews are inserted automatically.

See [manual testing checklist](manual_testing_checklist.md) for safe demo journeys and the outstanding browser, mobile and keyboard checks.

The Dashboard shows role-scoped booking counts and recent reservations. Superusers see the overview in administration. Use booking history to inspect receipts, guest counts, payment status and conversations, or filter by name, reference, type, status, dates, period or road type. Superusers and vendors can open Demo reports; dates filter booking starts in Kathmandu, and totals are simulated amounts for the selected bookings.

## eSewa UAT payments

The application supports **eSewa ePay UAT only**. The old demo-payment endpoint is disabled by default and the button has been removed. Configure `ESEWA_MERCHANT_CODE=EPAYTEST`, `ESEWA_SECRET_KEY` with the official eSewa UAT secret and `ESEWA_SITE_URL` in the ignored root `.env` or process environment; process environment takes precedence. `ESEWA_SITE_URL` is the browser-facing origin (for example `http://127.0.0.1:5173` for a local browser, or the exact HTTPS tunnel origin for a remote browser). The eSewa callback must be reachable in the customer's browser. A tunnel also requires appropriately scoped Vite host and Django CSRF/host settings; this project does not configure a public tunnel automatically. Restart Django after changing settings. On Python installations without a default CA bundle, set `ESEWA_CA_BUNDLE` to a trusted system CA bundle path; do not disable certificate verification.

Apply migrations before use. The checkout posts only to eSewa's UAT form; the application never collects wallet passwords. eSewa's UAT account credentials are documented by eSewa. Use fictional booking data. Confirmation requires a matching server-to-server UAT status response; a signed return is checked when present. Payment attempts remain attached to the booking and a second payment cannot be started for that booking. If eSewa reports a cancellation, the unpaid hold may be cancelled. Pending, unknown, and `NOT_FOUND` results are unresolved, not proof of failure; use the status link and do not pay again. Unresolved payments block cancellation and changes to vehicle fares.

The reservation hold is not extended during eSewa checkout. If a payment completes after the hold expires, or its reference or booking state conflicts, it is marked **needs review** and the booking is not automatically confirmed. The Django admin provides a read-only eSewa attempt list for a superuser to investigate using the transaction and booking references; there is no automated manual-resolution or refund workflow. Cancellation refunds and reports are still simulations and do not invoke an eSewa refund API. This UAT integration is not suitable for real funds; production support requires separate merchant credentials, reconciliation, real refunds and security review.
