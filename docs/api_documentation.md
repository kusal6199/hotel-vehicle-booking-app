# API

`GET /api/health/` returns `{"status":"ok"}` without authentication.

Authentication endpoints use same-origin Django sessions. `GET /api/auth/session/` returns `{"user": null}` or a user object with id, username and role, and sets the CSRF cookie. Send its `csrftoken` value in `X-CSRFToken` for each POST; login and registration rotate the token, so read the latest cookie. Session cookies are HttpOnly.

- `POST /api/auth/register/`: JSON username, optional email, password1 and password2. Creates and signs in a customer; returns 201 and user. Validation errors return 400 with `errors`.
- `POST /api/auth/login/`: JSON username and password; returns user or 400 for invalid credentials.
- `POST /api/auth/logout/`: clears the session and returns a null user.
- `GET /api/auth/dashboard/`: requires authentication; returns the user or 401.
- `GET /api/auth/access/<role>/`: requires that role or superuser status; accepts customer, hotel_owner or vehicle_owner; returns 401, 403 or 404 on failure.

CSRF failures return 403. Vendor object authorization and feature APIs will be documented as implemented.
