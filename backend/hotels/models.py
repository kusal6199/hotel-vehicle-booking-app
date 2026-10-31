from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from decimal import Decimal


class Hotel(models.Model):
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=200)
    description = models.TextField(blank=True, max_length=3000)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="hotels")
    image = models.FileField(upload_to="hotels/", blank=True)

    def __str__(self):
        return self.name


class Room(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="rooms")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, max_length=2000)
    capacity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    is_available = models.BooleanField(default=True)
    image = models.FileField(upload_to="rooms/", blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["hotel", "name"], name="unique_room_name_per_hotel"),
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="room_capacity_positive"),
            models.CheckConstraint(condition=models.Q(price_per_night__gte=Decimal("0.01")), name="room_price_positive"),
        ]

    def __str__(self):
        return f"{self.hotel}: {self.name}"
