# Roles

Public registration always creates a customer, regardless of supplied role or privilege fields. The user model also supports hotel_owner and vehicle_owner roles, assigned by an authorized administrator in Django admin. Django superusers are reported as super_admin and may pass role checks. Create the first administrator locally with `cd backend && ../.venv/bin/python manage.py createsuperuser`. Protect administrator credentials; Django admin access requires staff status and appropriate permissions.

Role checks are enforced server-side for the current protected endpoints. Hotel owners can manage rooms and the hotel image only for assigned hotels; superusers create, modify, reassign and delete hotels and can manage all rooms. Vehicle ownership checks will be implemented in Phase 3; role checks alone do not establish ownership. Booking and management permissions are not yet implemented.
