from django.db import models
from django.db.models import Q


class Review(models.Model):
    class Target(models.TextChoices):
        HOTEL = 'hotel', 'Hotel'
        ROOM = 'room', 'Room'
        VEHICLE = 'vehicle', 'Vehicle'

    booking = models.ForeignKey('bookings.Booking', on_delete=models.PROTECT, related_name='reviews')
    target = models.CharField(max_length=10, choices=Target.choices, default=Target.HOTEL)
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name='review_rating_1_to_5'),
                       models.CheckConstraint(condition=Q(target__in=['hotel', 'room', 'vehicle']), name='review_valid_target'),
                       models.UniqueConstraint(fields=['booking', 'target'], name='review_one_per_booking_target')]
        ordering = ['-created_at', '-id']
