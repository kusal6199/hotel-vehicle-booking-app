from functools import wraps
from django.http import JsonResponse


def require_roles(*roles):
    """Require an authenticated user and an allowed role (or a superuser)."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return JsonResponse({"error": "Authentication required."}, status=401)
            if not (request.user.is_superuser or request.user.role in roles):
                return JsonResponse({"error": "Permission denied."}, status=403)
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
