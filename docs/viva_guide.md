# Viva preparation

The architecture separates a React interface from a Django REST API backed by SQLite. Explain server-side authorization, booking overlap checks, transactions and simulated payments. Agile phases deliver and verify one increment at a time. The optional demo seed illustrates vendor ownership and local catalog browsing without creating fake bookings or reviews; passwords are generated and stored only in a private local file. Explain how a superuser completes eligible bookings, how unique booking-and-target reviews prevent duplicates, and how public averages use real review data.

For a practical demonstration, follow [manual_testing_checklist.md](manual_testing_checklist.md). Explain that automated API integration runs against a separate Django test database and that the browser journeys still require manual verification. Payments and refunds do not transfer money.

Explain that dashboard totals reuse the booking-history ownership scope on the server, and that expired unpaid holds can be counted without changing database rows. Demo reports calculate net as recorded simulated payments minus recorded simulated refunds, and show recorded fees separately. Vendor scope follows current listing assignment.
