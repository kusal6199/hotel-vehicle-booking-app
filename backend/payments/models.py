from django.db import models
from django.db.models import Q


class DemoPayment(models.Model):
    booking = models.OneToOneField('bookings.Booking', on_delete=models.PROTECT, related_name='payment')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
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
