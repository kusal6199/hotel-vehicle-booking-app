from django.db import OperationalError, transaction
from django.db.models import F
from rest_framework.exceptions import ValidationError

from bookings.services import Busy
from .models import User


def save_with_owner(serializer, owner, role):
    """Recheck the owner under SQLite's write lock before assigning a listing."""
    try:
        with transaction.atomic():
            if not User.objects.filter(pk=owner.pk).update(is_active=F('is_active')):
                raise ValidationError({'owner': 'This owner is no longer available.'})
            current = User.objects.get(pk=owner.pk)
            if not current.is_active or current.is_superuser or current.role != role:
                raise ValidationError({'owner': 'Select an active owner with the correct role.'})
            serializer.save(owner=current)
    except OperationalError as exc:
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
            raise Busy() from exc
        raise
