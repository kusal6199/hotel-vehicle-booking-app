import json
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from .models import User
from .permissions import require_roles


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")


def payload(request):
    try:
        data = json.loads(request.body)
        return data if isinstance(data, dict) else None
    except (ValueError, UnicodeDecodeError):
        return None


def user_data(user):
    return {"id": user.pk, "username": user.username, "role": "super_admin" if user.is_superuser else user.role}


@require_GET
@ensure_csrf_cookie
def session(request):
    return JsonResponse({"user": user_data(request.user) if request.user.is_authenticated else None})


@require_POST
def register(request):
    data = payload(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON object."}, status=400)
    if any(not isinstance(data.get(key, ""), str) for key in ("username", "email", "password1", "password2")):
        return JsonResponse({"error": "Registration fields must be text."}, status=400)
    form = RegistrationForm(data)
    if not form.is_valid():
        return JsonResponse({"errors": {name: [str(e) for e in errors] for name, errors in form.errors.items()}}, status=400)
    user = form.save(commit=False)
    user.role = User.Role.CUSTOMER
    user.save()
    login(request, user)
    return JsonResponse({"user": user_data(user)}, status=201)


@require_POST
def sign_in(request):
    data = payload(request)
    if data is None or not all(isinstance(data.get(k), str) for k in ("username", "password")):
        return JsonResponse({"error": "Enter a username and password."}, status=400)
    user = authenticate(request, username=data["username"], password=data["password"])
    if user is None:
        return JsonResponse({"error": "Invalid username or password."}, status=400)
    login(request, user)
    return JsonResponse({"user": user_data(user)})


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"user": None})


@require_GET
@require_roles(User.Role.CUSTOMER, User.Role.HOTEL_OWNER, User.Role.VEHICLE_OWNER)
def dashboard(request):
    return JsonResponse({"user": user_data(request.user)})


@require_GET
def role_access(request, role):
    if role not in User.Role.values:
        return JsonResponse({"error": "Not found."}, status=404)
    return require_roles(role)(lambda req: JsonResponse({"user": user_data(req.user)}))(request)
