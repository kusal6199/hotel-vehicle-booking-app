from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import OperationalError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from accounts.models import User
from bookings.models import Booking
from bookings.services import Busy, Conflict
from .models import DemoPayment, DemoRefund


@contextmanager
def customer_booking_lock(user, booking_id):
    """Acquire SQLite's write lock before reading booking or payment state."""
    try:
        with transaction.atomic():
            if not Booking.objects.filter(pk=booking_id, customer=user).update(status=F('status')):
                raise NotFound('Booking not found.')
            booking = Booking.objects.select_related('customer').get(pk=booking_id, customer=user)
            if not booking.customer.is_active or booking.customer.is_superuser or booking.customer.role != User.Role.CUSTOMER:
                raise PermissionDenied('An active customer account is required.')
            yield booking
    except OperationalError as exc:
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
            raise Busy('The database is busy. Please retry the action.') from exc
        raise


def pay(user, booking_id):
    with customer_booking_lock(user, booking_id) as booking:
        now = timezone.now()
        if booking.status != Booking.Status.RESERVED or booking.expires_at <= now or booking.start_at <= now:
            raise Conflict('Payment requires an active unpaid reservation.')
        if DemoPayment.objects.filter(booking=booking).exists():
            raise Conflict('A payment already exists for this booking.')
        payment = DemoPayment.objects.create(booking=booking, amount=booking.total_price)
        booking.status = Booking.Status.CONFIRMED
        booking.save(update_fields=['status'])
        return payment


def cancel(user, booking_id):
    with customer_booking_lock(user, booking_id) as booking:
        now = timezone.now()
        if booking.start_at <= now:
            raise Conflict('Bookings cannot be cancelled at or after their start.')
        if booking.status == Booking.Status.RESERVED:
            if booking.expires_at <= now:
                raise Conflict('This reservation has expired.')
            if DemoPayment.objects.filter(booking=booking).exists():
                raise Conflict('Inconsistent payment state; cancellation is unavailable.')
        elif booking.status == Booking.Status.CONFIRMED:
            payment = DemoPayment.objects.filter(booking=booking).first()
            if payment is None or DemoRefund.objects.filter(payment=payment).exists():
                raise Conflict('Payment or refund state prevents cancellation.')
            fee = (payment.amount * Decimal('0.05')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if booking.start_at - now <= timedelta(hours=1) else Decimal('0.00')
            DemoRefund.objects.create(payment=payment, amount=payment.amount - fee, fee=fee)
        else:
            raise Conflict('This booking cannot be cancelled.')
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=['status'])
        return booking
