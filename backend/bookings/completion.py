from django.db import OperationalError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from accounts.models import User
from payments.models import DemoPayment, DemoRefund
from .models import Booking
from .services import Busy, Conflict


def complete_booking(user, booking_id):
    try:
        with transaction.atomic():
            if not Booking.objects.filter(pk=booking_id).update(status=F('status')):
                raise NotFound('Booking not found.')
            actor = User.objects.get(pk=user.pk)
            if not actor.is_active or not actor.is_superuser:
                raise PermissionDenied('Super admin access required.')
            booking = Booking.objects.get(pk=booking_id)
            payment = DemoPayment.objects.filter(booking=booking).first()
            if booking.status != Booking.Status.CONFIRMED or booking.end_at > timezone.now() or not payment or DemoRefund.objects.filter(payment=payment).exists():
                raise Conflict('Only paid, confirmed bookings after their end can be completed.')
            booking.status = Booking.Status.COMPLETED
            booking.completed_at = timezone.now()
            booking.completed_by = actor
            booking.save(update_fields=['status', 'completed_at', 'completed_by'])
            return booking
    except OperationalError as exc:
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
            raise Busy('The database is busy. Please retry the action.') from exc
        raise
