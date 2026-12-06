from contextlib import contextmanager
from decimal import Decimal

from django.db import OperationalError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from accounts.models import User
from bookings.models import Booking
from bookings.services import Busy, Conflict
from .models import DemoPayment, DemoRefund, EsewaAttempt
from .calculations import refund_amounts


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
        if EsewaAttempt.objects.filter(booking=booking).exists():
            raise Conflict('An eSewa payment was initiated. Check its status; do not pay again.')
        payment = DemoPayment.objects.create(booking=booking, amount=booking.total_price)
        booking.status = Booking.Status.CONFIRMED
        booking.save(update_fields=['status'])
        return payment


def cancellation_amounts(booking, now):
    if EsewaAttempt.objects.filter(booking=booking, status__in=[EsewaAttempt.Status.PENDING, EsewaAttempt.Status.UNCERTAIN, EsewaAttempt.Status.NEEDS_REVIEW]).exists():
        raise Conflict('An eSewa payment is unresolved. Check its status before cancelling.')
    if booking.start_at <= now:
        raise Conflict('Bookings cannot be cancelled at or after their start.')
    payment = DemoPayment.objects.filter(booking=booking).first()
    if booking.status == Booking.Status.RESERVED:
        if booking.expires_at <= now:
            raise Conflict('This reservation has expired.')
        if payment is not None:
            raise Conflict('Inconsistent payment state; cancellation is unavailable.')
        return None, Decimal('0.00'), Decimal('0.00')
    if booking.status == Booking.Status.CONFIRMED:
        if payment is None or DemoRefund.objects.filter(payment=payment).exists():
            raise Conflict('Payment or refund state prevents cancellation.')
        fee, refund = refund_amounts(payment.amount)
        return payment, fee, refund
    raise Conflict('This booking cannot be cancelled.')


def cancellation_preview(user, booking_id):
    try:
        booking = Booking.objects.select_related('room__hotel', 'vehicle').filter(pk=booking_id, customer=user).first()
        if booking is None:
            raise NotFound('Booking not found.')
        payment, fee, refund = cancellation_amounts(booking, timezone.now())
        return {'booking_id': booking.id, 'resource_name': f'{booking.room.hotel.name}: {booking.room.name}' if booking.room_id else booking.vehicle.name,
                'paid_amount': str(payment.amount) if payment else '0.00', 'fee_percent': 5 if payment else 0,
                'fee': str(fee), 'refund': str(refund), 'is_paid': payment is not None,
                'notice': 'This is a preview. Eligibility and amounts are recalculated when cancellation is confirmed.'}
    except OperationalError as exc:
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
            raise Busy('The database is busy. Please retry the action.') from exc
        raise


def cancel(user, booking_id):
    with customer_booking_lock(user, booking_id) as booking:
        now = timezone.now()
        payment, fee, refund = cancellation_amounts(booking, now)
        if payment:
            DemoRefund.objects.create(payment=payment, amount=refund, fee=fee)
        booking.status = Booking.Status.CANCELLED
        booking.cancelled_at = now
        booking.save(update_fields=['status', 'cancelled_at'])
        return booking
