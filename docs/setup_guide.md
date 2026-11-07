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

Customers can cancel an active unpaid hold or a confirmed demo-paid booking before its start from Bookings. Any eligible cancellation of a paid booking before start incurs a 5% fee on the recorded payment, with the remainder refunded in the simulation. Previously completed refunds are unchanged. The screen shows the simulated payment and any refund.

Before reserving, review the booking terms and cancellation policy and check the consent box. Existing bookings remain readable without an acceptance record.

From a hotel or vehicle detail page, choose dates and (for a room) guest count, select **Review availability and price**, read the server-calculated summary, accept the terms and place a temporary reservation. The preview is not a hold. From Bookings, use demo payment or open the cancellation preview; confirm only after reviewing its simulated fee and refund. The final action rechecks current state.

Guests who select a room or vehicle are guided to register or sign in; a customer returns to the selected listing and room afterward. Dates and other form entries must be entered again, then reviewed and explicitly confirmed. Vendor and administrator accounts cannot place customer bookings.

After a confirmed, demo-paid booking has ended, a superuser can mark it completed in the React administration reservations page. Its customer can then submit one rating and comment from Bookings. Public listing pages display submitted reviews; no demo reviews are inserted automatically.

See [manual testing checklist](manual_testing_checklist.md) for safe demo journeys and the outstanding browser, mobile and keyboard checks.

The Dashboard shows role-scoped booking counts and recent reservations. Superusers see the overview in administration. Use booking history to inspect receipts, guest counts, payment status and conversations, or filter by name, reference, type, status, dates, period or road type. Superusers and vendors can open Demo reports; dates filter booking starts in Kathmandu, and totals are simulated amounts for the selected bookings.
