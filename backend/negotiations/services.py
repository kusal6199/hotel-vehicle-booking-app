from contextlib import contextmanager

from django.db import OperationalError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied

from accounts.models import User
from bookings.models import Booking
from bookings.services import Busy, Conflict
from .models import Conversation, Message, Offer


def visible_conversations(user):
    if user.is_superuser:
        return Conversation.objects.none()
    if user.role == User.Role.CUSTOMER:
        return Conversation.objects.filter(booking__customer=user)
    if user.role == User.Role.VEHICLE_OWNER:
        return Conversation.objects.filter(owner=user, booking__vehicle__owner=user)
    return Conversation.objects.none()


@contextmanager
def booking_lock(booking_id):
    try:
        with transaction.atomic():
            if not Booking.objects.filter(pk=booking_id).update(status=F('status')):
                raise NotFound('Booking not found.')
            yield
    except OperationalError as exc:
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
            raise Busy() from exc
        raise


def initiate(user, booking_id):
    with booking_lock(booking_id):
        booking = Booking.objects.select_related('customer', 'vehicle__owner').filter(pk=booking_id, vehicle__isnull=False).first()
        if not booking:
            raise NotFound('Vehicle booking not found.')
        owner = booking.vehicle.owner
        is_customer = not user.is_superuser and user.role == User.Role.CUSTOMER and user.pk == booking.customer_id
        is_owner = not user.is_superuser and user.role == User.Role.VEHICLE_OWNER and user.pk == owner.pk
        if not (is_customer or is_owner):
            raise NotFound('Vehicle booking not found.')
        if not owner.is_active or owner.role != User.Role.VEHICLE_OWNER or not booking.customer.is_active or booking.customer.role != User.Role.CUSTOMER:
            raise Conflict('Both participants must have active accounts and the required roles.')
        conversation, _ = Conversation.objects.get_or_create(booking=booking, owner=owner)
        return conversation


def conversation_for(user, conversation_id):
    try:
        obj = visible_conversations(user).select_related('booking__vehicle__owner', 'booking__customer', 'owner').filter(pk=conversation_id).first()
    except OperationalError as exc:
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
            raise Busy() from exc
        raise
    if not obj:
        raise NotFound('Conversation not found.')
    return obj


def require_active_participants(obj):
    if obj.booking.vehicle.owner_id != obj.owner_id or not obj.owner.is_active or obj.owner.role != User.Role.VEHICLE_OWNER or not obj.booking.customer.is_active or obj.booking.customer.role != User.Role.CUSTOMER:
        raise Conflict('This conversation is closed because the vehicle owner or participant role changed.')


def require_open_hold(obj):
    from payments.models import EsewaAttempt
    if obj.booking.status != Booking.Status.RESERVED or obj.booking.expires_at <= timezone.now() or obj.booking.start_at <= timezone.now():
        raise Conflict('Offers require an active unpaid reservation hold.')
    if EsewaAttempt.objects.filter(booking=obj.booking).exists():
        raise Conflict('The fare cannot change after eSewa payment has been initiated.')
    if Offer.objects.filter(conversation__booking=obj.booking, status=Offer.Status.ACCEPTED).exists():
        raise Conflict('A fare has already been agreed for this booking.')


def create_message(user, conversation_id, text):
    visible = conversation_for(user, conversation_id)
    with booking_lock(visible.booking_id):
        obj = conversation_for(user, conversation_id)
        require_active_participants(obj)
        return Message.objects.create(conversation=obj, sender=user, text=text)


def create_offer(user, conversation_id, amount):
    visible = conversation_for(user, conversation_id)
    with booking_lock(visible.booking_id):
        obj = conversation_for(user, conversation_id)
        require_active_participants(obj)
        require_open_hold(obj)
        pending = obj.offers.filter(status=Offer.Status.PENDING).first()
        if pending:
            if pending.sender_id == user.pk:
                raise Conflict('Wait for the other participant to respond to your offer.')
            pending.status = Offer.Status.COUNTERED
            pending.resolved_at = timezone.now()
            pending.save(update_fields=['status', 'resolved_at'])
        return Offer.objects.create(conversation=obj, sender=user, amount=amount)


def resolve_offer(user, conversation_id, offer_id, accept):
    visible = conversation_for(user, conversation_id)
    with booking_lock(visible.booking_id):
        obj = conversation_for(user, conversation_id)
        require_active_participants(obj)
        require_open_hold(obj)
        offer = obj.offers.filter(pk=offer_id).first()
        if not offer:
            raise NotFound('Offer not found.')
        if offer.sender_id == user.pk:
            raise PermissionDenied('You cannot respond to your own offer.')
        if offer.status != Offer.Status.PENDING:
            raise Conflict('This offer is no longer pending.')
        offer.status = Offer.Status.ACCEPTED if accept else Offer.Status.REJECTED
        offer.resolved_at = timezone.now()
        offer.save(update_fields=['status', 'resolved_at'])
        if accept:
            obj.booking.total_price = offer.amount
            obj.booking.save(update_fields=['total_price'])
        return offer
