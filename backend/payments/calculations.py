from decimal import Decimal, ROUND_HALF_UP
from bookings.policy import CANCELLATION_FEE_RATE


def refund_amounts(amount):
    fee = (amount * CANCELLATION_FEE_RATE).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return fee, amount - fee
