# Roles

Public registration always creates a customer, regardless of supplied role or privilege fields. The user model also supports hotel_owner and vehicle_owner roles, created or assigned by a superuser in the React administration dashboard; Django Admin remains available for maintenance. Django superusers are reported as super_admin and may pass role checks. Create the first administrator locally with `cd backend && ../.venv/bin/python manage.py createsuperuser`. Protect administrator credentials; Django admin access requires staff status and appropriate permissions.

Role checks are enforced server-side for the current protected endpoints. Hotel owners can manage rooms and the hotel image only for assigned hotels; superusers create, modify, reassign and delete hotels and can manage all rooms. Vehicle owners can create, update, deactivate or delete their own vehicles; superusers manage and reassign all vehicles. Vehicle owners cannot assign a vehicle to another user. Customers can create reservations and see only their own bookings; hotel and vehicle owners see bookings for their currently assigned listings, and superusers see all. Customers can confirm their own active holds with demo payments and cancel eligible bookings; refunds are simulated. Owners and superusers can view payment records through their scoped booking lists.

A vehicle booking customer and its vehicle owner can open their own conversation, exchange messages and negotiate a total fare. Conversations are participant-only, including for administrators. On reassignment, the previous owner loses access and the customer retains read-only history; the new owner can open a separate conversation.

Customers must accept the current booking terms before placing a new reservation. Eligible paid cancellations before the start incur a 5% fee; unpaid cancellations carry no payment fee.

Customers can review booking quotes and their own cancellation previews before confirming; the final action remains server-validated.

Optional local demo accounts are `demo_hotel_owner_1`, `demo_hotel_owner_2`, `demo_vehicle_owner_1`, `demo_vehicle_owner_2`, and `demo_customer`. They are active non-staff accounts when created by the seed command; their passwords are generated locally and never reset for existing users. See setup_guide.md.

Superusers can complete a paid, confirmed booking after it ends. Its customer can submit one review; vendors and other customers cannot complete or review that booking.
