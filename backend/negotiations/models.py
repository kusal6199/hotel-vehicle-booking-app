from django.conf import settings
from django.db import models
from django.db.models import Q


class Conversation(models.Model):
    booking = models.ForeignKey('bookings.Booking', on_delete=models.PROTECT, related_name='conversations')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='vehicle_conversations')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['booking', 'owner'], name='conversation_per_booking_owner')]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='negotiation_messages')
    text = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)


class Offer(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        COUNTERED = 'COUNTERED', 'Countered'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        REJECTED = 'REJECTED', 'Rejected'

    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, related_name='offers')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='fare_offers')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name='offer_amount_positive'),
            models.CheckConstraint(condition=Q(status__in=['PENDING', 'COUNTERED', 'ACCEPTED', 'REJECTED']), name='offer_valid_status'),
            models.UniqueConstraint(fields=['conversation'], condition=Q(status='PENDING'), name='one_pending_offer_per_conversation'),
        ]
