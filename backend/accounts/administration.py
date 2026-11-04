from django.contrib.auth import get_user_model
from django.db import OperationalError, transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from bookings.services import Busy
from hotels.models import Hotel, Room
from vehicles.models import Vehicle
from .models import User
from .views import RegistrationForm


class SuperuserOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.is_superuser)


def user_data(user):
    return {'id': user.id, 'username': user.username, 'email': user.email,
            'role': 'super_admin' if user.is_superuser else user.role, 'is_active': user.is_active}


class UserFilters(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=150)
    role = serializers.ChoiceField(required=False, choices=[*User.Role.values, 'super_admin'])
    status = serializers.ChoiceField(required=False, choices=['active', 'inactive'])
    eligible = serializers.BooleanField(required=False, default=False)


class CreateVendor(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True)
    password1 = serializers.CharField(write_only=True, trim_whitespace=False)
    password2 = serializers.CharField(write_only=True, trim_whitespace=False)
    role = serializers.ChoiceField(choices=[User.Role.HOTEL_OWNER, User.Role.VEHICLE_OWNER])

    def validate(self, attrs):
        form = RegistrationForm(attrs)
        if not form.is_valid():
            raise serializers.ValidationError({key: list(errors) for key, errors in form.errors.items()})
        attrs['form'] = form
        return attrs


class UpdateUser(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.values, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError('Choose a role or status to update.')
        return attrs


class Users(APIView):
    permission_classes = [SuperuserOnly]

    def get(self, request):
        params = UserFilters(data=request.query_params)
        params.is_valid(raise_exception=True)
        values = params.validated_data
        users = get_user_model().objects.all().order_by('username', 'id')
        if values.get('search'):
            users = users.filter(Q(username__icontains=values['search']) | Q(email__icontains=values['search']))
        if values.get('role') == 'super_admin':
            users = users.filter(is_superuser=True)
        elif values.get('role'):
            users = users.filter(role=values['role'], is_superuser=False)
        if values.get('status'):
            users = users.filter(is_active=values['status'] == 'active')
        if values['eligible']:
            if values.get('role') not in (User.Role.HOTEL_OWNER, User.Role.VEHICLE_OWNER):
                raise ValidationError({'role': 'Select a vendor role for eligible owners.'})
            users = users.filter(is_active=True, is_superuser=False)
        return Response([user_data(user) for user in users])

    def post(self, request):
        allowed = {'username', 'email', 'password1', 'password2', 'role'}
        if not isinstance(request.data, dict) or set(request.data) - allowed:
            raise ValidationError('Only vendor account fields are accepted.')
        serializer = CreateVendor(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['form'].save(commit=False)
        user.role = serializer.validated_data['role']
        user.is_staff = False
        user.is_superuser = False
        user.save()
        return Response(user_data(user), status=status.HTTP_201_CREATED)


class UserDetail(APIView):
    permission_classes = [SuperuserOnly]

    def patch(self, request, pk):
        if not isinstance(request.data, dict) or set(request.data) - {'role', 'is_active'}:
            raise ValidationError('Only role and status can be changed here.')
        serializer = UpdateUser(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                if not User.objects.filter(pk=pk).update(is_active=F('is_active')):
                    return Response({'detail': 'User not found.'}, status=404)
                user = get_object_or_404(User, pk=pk)
                if user.is_superuser:
                    raise ValidationError('Superuser accounts cannot be modified here.')
                role = serializer.validated_data.get('role', user.role)
                if role != user.role and ((role != User.Role.HOTEL_OWNER and Hotel.objects.filter(owner=user).exists()) or (role != User.Role.VEHICLE_OWNER and Vehicle.objects.filter(owner=user).exists())):
                    raise ValidationError('Reassign this user’s hotels and vehicles before changing their role.')
                for key, value in serializer.validated_data.items():
                    setattr(user, key, value)
                user.save(update_fields=list(serializer.validated_data))
        except OperationalError as exc:
            if 'locked' in str(exc).lower() or 'busy' in str(exc).lower():
                raise Busy() from exc
            raise
        return Response(user_data(user))


class Overview(APIView):
    permission_classes = [SuperuserOnly]

    def get(self, request):
        users = User.objects.filter(is_superuser=False)
        return Response({'users': User.objects.count(), 'customers': users.filter(role=User.Role.CUSTOMER).count(), 'hotel_owners': users.filter(role=User.Role.HOTEL_OWNER).count(),
                         'vehicle_owners': users.filter(role=User.Role.VEHICLE_OWNER).count(),
                         'hotels': Hotel.objects.count(), 'available_rooms': Room.objects.filter(is_available=True).count(), 'vehicles': Vehicle.objects.count(), 'reservations': Booking.objects.count()})
