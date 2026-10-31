from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        HOTEL_OWNER = "hotel_owner", "Hotel owner"
        VEHICLE_OWNER = "vehicle_owner", "Vehicle owner"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
