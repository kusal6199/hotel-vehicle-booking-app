from django.db import models
from django.db.models import Q
import uuid


class DemoPayment(models.Model):
    class Method(models.TextChoices):
        DEMO = 'demo', 'Demo payment'
        ESEWA_UAT = 'esewa_uat', 'eSewa UAT'

    booking = models.OneToOneField('bookings.Booking', on_delete=models.PROTECT, related_name='payment')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=16, choices=Method.choices, default=Method.DEMO)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name='demo_payment_amount_positive')]


class DemoRefund(models.Model):
    payment = models.OneToOneField(DemoPayment, on_delete=models.PROTECT, related_name='refund')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    fee = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gte=0, fee__gte=0), name='demo_refund_amounts_nonnegative')]


class EsewaAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        UNCERTAIN = 'uncertain', 'Uncertain'
        FAILED = 'failed', 'Failed'
        PAID = 'paid', 'Paid'
        NEEDS_REVIEW = 'needs_review', 'Needs review'

    booking = models.OneToOneField('bookings.Booking', on_delete=models.PROTECT, related_name='esewa_attempt')
    transaction_uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    product_code = models.CharField(max_length=50)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reference = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
