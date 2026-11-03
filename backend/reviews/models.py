from django.db import models
from django.db.models import Q


class Review(models.Model):
    booking = models.OneToOneField('bookings.Booking', on_delete=models.PROTECT, related_name='review')
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name='review_rating_1_to_5')]
        ordering = ['-created_at', '-id']
