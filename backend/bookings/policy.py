from decimal import Decimal

POLICY_VERSION = '2026-12-04'
CANCELLATION_FEE_RATE = Decimal('0.05')

# This content is versioned together with the server-side acceptance rule.
TERMS = [
    {'title': 'General booking terms', 'text': 'Reservations are subject to listing availability and the dates and prices confirmed by the server. A reservation is not confirmed until its eSewa test payment is verified.'},
    {'title': 'Hotel booking rules', 'text': 'Each reservation is for the selected room. Check-in and check-out are at 14:00 Asia/Kathmandu; checkout is exclusive. Room capacity is shown in the listing.'},
    {'title': 'Vehicle rental rules', 'text': 'Select the rental times and road type. Each started 24-hour period is charged as one day. Vehicle fare offers may be agreed with the owner while the reservation hold is active.'},
    {'title': 'Payment confirmation', 'text': 'An eSewa test payment verified by the server confirms an active unpaid reservation. An accepted vehicle offer changes the reservation total before payment.'},
    {'title': 'Reservation expiry', 'text': 'Unpaid reservations expire after the configured hold period or at the start time, whichever comes first. Expired reservations cannot be paid or cancelled.'},
    {'title': 'Cancellation and refunds', 'text': 'Before the start, a customer cancellation of a paid booking incurs a 5% fee on the recorded payment and a simulated refund of the remainder. Unpaid active reservations have no payment fee. Cancellation at or after the start is not allowed.'},
    {'title': 'Customer responsibilities', 'text': 'Provide accurate booking details, use your own account and review the selected listing, dates and prices before reserving.'},
    {'title': 'Vendor responsibilities', 'text': 'Keep your own listing details, prices and availability accurate and manage only listings assigned to you.'},
    {'title': 'eSewa test mode', 'text': 'This application uses eSewa UAT test payments and simulated refunds. No real money is transferred. Do not enter real payment details.'},
    {'title': 'Privacy and acceptable use', 'text': 'Use the application respectfully, do not attempt to access other users’ accounts or private conversations, and avoid submitting sensitive information in messages.'},
]
