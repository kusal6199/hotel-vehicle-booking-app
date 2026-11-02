# Hotel and Vehicle Booking System
Local college project for multi-vendor hotel and vehicle reservations. Customers can browse listings, make temporary unpaid reservations and negotiate vehicle fares. Demo payments and refunds are simulated; reviews are planned.

Stack: Django, Django REST Framework, SQLite, React, Vite and JavaScript. `backend/` contains the API, `frontend/` the SPA, and `docs/` the roadmap and design. Phases 0–7 and the interim Phase 7.1 improvements are complete. See [progress](docs/phases.md).

See the [setup guide](docs/setup_guide.md) for local execution and the optional `seed_demo_data` command. Superusers can use the React administration dashboard to manage users, vendors, listings and reservations. Django Admin remains available for maintenance. Customers can review server-calculated booking and cancellation amounts before confirming. Booking terms and the cancellation policy are available in the application.

The public homepage and catalogs use live listings and locally bundled decorative imagery. Search by location and capacity; choose dates and review availability on a listing detail page. See [image sources](docs/image_sources.md). Manual interactive verification of the redesigned pages remains outstanding.
