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
- Uploads accept JPEG or PNG, at most 5 MB and 16 megapixels; sanitized PNG files are returned via `image_url`. No public listing API or date-based availability is implemented yet.

Vehicle management uses the same session and CSRF protection. `GET /api/vehicles/` lists the authenticated vehicle owner's records, or all records for a superuser. `POST /api/vehicles/` creates a vehicle; owners are assigned automatically, while a superuser supplies an active vehicle-owner user ID as `owner`. `GET`, `PATCH`, `PUT` and `DELETE /api/vehicles/<id>/` manage an accessible vehicle. Owners cannot reassign vehicles; a superuser may. Inaccessible vehicles return 404.

Fields are name, location, optional description, condition (`new`, `excellent`, `good` or `fair`), positive seating_capacity, positive Decimal road_price_per_day, off_road_price_per_day strictly greater than the road price, is_available, and optional image. Prices are per day. JSON or multipart is accepted; images follow the hotel upload rules. Availability is a manual flag, not a date-based booking check.
