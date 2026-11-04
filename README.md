# Hotel and Vehicle Booking System
Local college project for multi-vendor hotel and vehicle reservations. Customers can browse listings, make temporary unpaid reservations, negotiate vehicle fares and review eligible completed bookings. Demo payments and refunds are simulated.

Stack: Django, Django REST Framework, SQLite, React, Vite and JavaScript. `backend/` contains the API, `frontend/` the SPA, and `docs/` the roadmap and design. Phases 0–7 and the interim Phase 7.1 improvements are complete. See [progress](docs/phases.md).

See the [setup guide](docs/setup_guide.md) for local execution and the optional `seed_demo_data` command. Superusers can use the React administration dashboard to manage users, vendors, listings and reservations. Django Admin remains available for maintenance. Customers can review server-calculated booking and cancellation amounts before confirming. Booking terms and the cancellation policy are available in the application.

The public homepage and catalogs use live listings and locally bundled decorative imagery. Search by location and capacity; choose dates and review availability on a listing detail page. See [image sources](docs/image_sources.md). Manual interactive verification of the redesigned pages remains outstanding.

Superusers can mark paid, confirmed bookings completed after their end time; customers may then submit one 1–5 star review with a comment. Public listings show real review counts and averages. The customer-facing identity is **Aangan**; the academic project remains the Hotel and Vehicle Booking System. Guest booking actions guide visitors to register or sign in and return customers to the selected listing.

Phase 8C automated integration checks are complete. Browser, mobile and keyboard verification remains outstanding; use the [manual testing checklist](docs/manual_testing_checklist.md) for a college demonstration.

Phase 9A adds booking overview counts and recent reservations scoped to each customer, vendor or superuser dashboard. Phase 9B adds server-scoped booking search, filters and sorting; simulated financial reports remain in Phase 9C.
