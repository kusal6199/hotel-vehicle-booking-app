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

In a second terminal: `cd frontend && npm install && npm run dev`. Open the URL printed by Vite. The SQLite database is created by migrations. Demo data is planned for Phase 10.

To manage roles, create a Django superuser with `../.venv/bin/python manage.py createsuperuser` from `backend/`, then use `/admin/`. New public registrations are customers; an authorized admin can assign vendor roles.

For hotel management, assign a user the `hotel_owner` role in Django admin, note the user ID in the user list, then sign in as a superuser and use **Manage hotels and rooms** to create a hotel assigned to that ID. The owner can sign in and manage assigned rooms and images. Images are stored under ignored `backend/media/`; Vite proxies `/media` to Django while `DJANGO_DEBUG=1`. Replacing images or deleting records does not automatically remove old media files. Availability is a manual flag; booking and date conflicts are not yet implemented.

For vehicle management, assign a user the `vehicle_owner` role in Django admin. The owner can sign in and use **Manage vehicles** to create and manage their own listings. A superuser can create or reassign listings using the vehicle owner's ID from the Django admin user list. Prices are per day and the off-road price must exceed the road price. Vehicle images use the same local media setup and cleanup limitation as hotel images.

Visitors can use the Hotels and Vehicles navigation links to search the public catalog. Create vendor users and listings as described above to populate it; no demo data is provided yet. Availability shown is manual and does not check dates.

Customers can reserve from a listing detail page and view their bookings. The unpaid hold defaults to 15 minutes, configurable before starting Django with `BOOKING_HOLD_MINUTES` as a positive integer; it expires no later than the booking start. There is no payment yet. Expired holds do not block new reservations and display as expired. To persist elapsed statuses manually, run `../.venv/bin/python manage.py expire_reservations` from `backend/`; no scheduler is installed. Existing bookings prevent deleting their listing to preserve history.

For vehicle fare negotiation, create a vehicle reservation as a customer, then open **Messages and fare offers** from its booking. The vehicle owner can open the same conversation from their booking list. Send messages or propose total-price offers; the other participant may accept, reject or counter. Offers must be resolved during the active unpaid hold. Conversation updates poll every 15 seconds while the page is open; acceptance does not pay or confirm a booking.
