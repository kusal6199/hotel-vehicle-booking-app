# Aangan brand identity

Aangan is the public-facing name for the academic Hotel and Vehicle Booking System. The custom SVG mark combines a roofline with a winding route; it is an illustrative identity rather than an official tourism symbol. The wordmark is set in Georgia with a Times New Roman fallback; the descriptor uses Arial/sans-serif. The interface uses system UI fonts, avoiding remote font dependencies. Trademark availability has not been verified.

Editable wordmarks for light and dark backgrounds and the compact icon are in `frontend/src/assets/brand/`. The favicon is `frontend/public/favicon.svg`. The shared header and footer use the dark-background version, while sign-in and registration use the light-background version. Brand links have accessible names; the mobile menu exposes its expanded state and controlled region. Focus indicators remain visible.

Core CSS tokens: deep navy `#16323c`, header navy `#102831`, muted teal `#39766d`, action teal `#285f58`, warm off-white `#f7f6f1`, white surface `#ffffff`, charcoal `#273b3d`, and warm accent `#a57442`. The four tested foreground/background combinations are recorded in testing.md; other visual combinations and interactive navigation still need manual review.

Phase 8B.3 applies restrained Georgia headings, flatter cards, consistent input/button spacing and responsive booking and account layouts. Cancellation figures continue to come from the server preview. The account form provides a labelled password visibility toggle. Responsive layout and keyboard interaction have not been verified in a browser.
