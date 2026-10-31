from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Vehicle(models.Model):
    class Condition(models.TextChoices):
        NEW = "new", "New"
        EXCELLENT = "excellent", "Excellent"
        GOOD = "good", "Good"
        FAIR = "fair", "Fair"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vehicles")
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=200)
    description = models.TextField(blank=True, max_length=3000)
    condition = models.CharField(max_length=20, choices=Condition.choices)
    seating_capacity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    road_price_per_day = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    off_road_price_per_day = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    is_available = models.BooleanField(default=True)
    image = models.FileField(upload_to="vehicles/", blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(seating_capacity__gte=1), name="vehicle_capacity_positive"),
            models.CheckConstraint(condition=models.Q(road_price_per_day__gte=Decimal("0.01")), name="vehicle_road_price_positive"),
            models.CheckConstraint(condition=models.Q(off_road_price_per_day__gt=models.F("road_price_per_day")), name="vehicle_off_road_price_higher"),
        ]

    def __str__(self):
        return self.name
