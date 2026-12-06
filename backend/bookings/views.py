from datetime import date, datetime, time, timedelta
import re
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, permissions, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from .models import Booking
from .policy import POLICY_VERSION, TERMS
from .serializers import BookingSerializer, HotelRequest, HotelPreviewRequest, VehicleRequest, VehiclePreviewRequest
from .services import preview, reserve


class CustomerOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == User.Role.CUSTOMER and not request.user.is_superuser


class BookingPagination(PageNumberPagination):
    page_size = 25


def scoped_bookings(user):
    queryset = Booking.objects.select_related('customer', 'room__hotel__owner', 'vehicle__owner', 'payment__refund', 'esewa_attempt')
    if user.is_superuser:
        return queryset
    if user.role == User.Role.CUSTOMER:
        return queryset.filter(customer=user)
    if user.role == User.Role.HOTEL_OWNER:
        return queryset.filter(room__hotel__owner=user)
    if user.role == User.Role.VEHICLE_OWNER:
        return queryset.filter(vehicle__owner=user)
    return queryset.none()


class BookingFilters(serializers.Serializer):
    type = serializers.ChoiceField(choices=['hotel', 'vehicle'], required=False)
    status = serializers.ChoiceField(choices=Booking.Status.values, required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    end_from = serializers.DateField(required=False)
    end_to = serializers.DateField(required=False)
    period = serializers.ChoiceField(choices=['upcoming', 'current', 'past'], required=False)
    ordering = serializers.ChoiceField(choices=['newest', 'oldest'], required=False, default='newest')
    search = serializers.CharField(required=False, allow_blank=True, max_length=100, trim_whitespace=True)
    reference = serializers.IntegerField(required=False, min_value=1, max_value=9223372036854775807)
    resource_id = serializers.IntegerField(required=False, min_value=1, max_value=9223372036854775807)
    room_id = serializers.IntegerField(required=False, min_value=1, max_value=9223372036854775807)
    road_type = serializers.ChoiceField(choices=Booking.RoadType.values, required=False)

    def validate(self, attrs):
        for first, last in [('date_from', 'date_to'), ('end_from', 'end_to')]:
            if attrs.get(first) and attrs.get(last) and attrs[first] > attrs[last]:
                raise serializers.ValidationError({last: 'End date must not precede start date.'})
            if attrs.get(first) and attrs[first].year < 2:
                raise serializers.ValidationError({first: 'Date is out of range.'})
            if attrs.get(last) and attrs[last].isoformat() == '9999-12-31':
                raise serializers.ValidationError({last: 'Date is out of range.'})
        if (attrs.get('resource_id') and not attrs.get('type')) or (attrs.get('room_id') and attrs.get('type') != 'hotel'):
            raise serializers.ValidationError('Choose the relevant booking type for the resource filter.')
        if attrs.get('road_type') and attrs.get('type') != 'vehicle':
            raise serializers.ValidationError({'road_type': 'Choose vehicle bookings to filter road type.'})
        return attrs


def filtered_bookings(user, query_params):
    allowed = set(BookingFilters().fields) | {'page'}
    if set(query_params) - allowed:
        raise serializers.ValidationError('Unknown booking filter.')
    if any(len(query_params.getlist(key)) != 1 for key in query_params):
        raise serializers.ValidationError('Each booking filter may be supplied only once.')
    form = BookingFilters(data=query_params)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    queryset = scoped_bookings(user)
    now = timezone.now()
    if data.get('type') == 'hotel':
        queryset = queryset.filter(room__isnull=False)
    elif data.get('type') == 'vehicle':
        queryset = queryset.filter(vehicle__isnull=False)
    if data.get('status') == Booking.Status.EXPIRED:
        queryset = queryset.filter(Q(status=Booking.Status.EXPIRED) | Q(status=Booking.Status.RESERVED, expires_at__lte=now))
    elif data.get('status') == Booking.Status.RESERVED:
        queryset = queryset.filter(status=Booking.Status.RESERVED, expires_at__gt=now)
    elif data.get('status'):
        queryset = queryset.filter(status=data['status'])
    tz = ZoneInfo('Asia/Kathmandu')
    if data.get('date_from'):
        queryset = queryset.filter(start_at__gte=datetime.combine(data['date_from'], time.min, tzinfo=tz))
    if data.get('date_to'):
        queryset = queryset.filter(start_at__lt=datetime.combine(data['date_to'] + timedelta(days=1), time.min, tzinfo=tz))
    if data.get('end_from'):
        queryset = queryset.filter(end_at__gte=datetime.combine(data['end_from'], time.min, tzinfo=tz))
    if data.get('end_to'):
        queryset = queryset.filter(end_at__lt=datetime.combine(data['end_to'] + timedelta(days=1), time.min, tzinfo=tz))
    if data.get('period') == 'upcoming':
        queryset = queryset.filter(start_at__gt=now)
    elif data.get('period') == 'current':
        queryset = queryset.filter(start_at__lte=now, end_at__gt=now)
    elif data.get('period') == 'past':
        queryset = queryset.filter(end_at__lte=now)
    if data.get('resource_id'):
        queryset = queryset.filter(**({'room__hotel_id': data['resource_id']} if data['type'] == 'hotel' else {'vehicle_id': data['resource_id']}))
    if data.get('room_id'):
        queryset = queryset.filter(room_id=data['room_id'])
    if data.get('road_type'):
        queryset = queryset.filter(road_type=data['road_type'])
    if data.get('reference'):
        queryset = queryset.filter(pk=data['reference'])
    if data.get('search'):
        term = data['search']
        condition = Q(room__hotel__name__icontains=term) | Q(room__name__icontains=term) | Q(vehicle__name__icontains=term)
        number = term[1:] if term.startswith('#') else term
        if number.isascii() and number.isdecimal() and len(number) <= 18:
            condition |= Q(pk=int(number))
        queryset = queryset.filter(condition)
    return queryset.order_by('created_at', 'id') if data['ordering'] == 'oldest' else queryset.order_by('-created_at', '-id')


class BookingList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BookingSerializer
    pagination_class = BookingPagination

    def get_queryset(self):
        return filtered_bookings(self.request.user, self.request.query_params)


class DashboardSummary(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        now = timezone.now()
        bookings = scoped_bookings(request.user)
        active_hold = Q(status=Booking.Status.RESERVED, expires_at__gt=now)
        expired = Q(status=Booking.Status.EXPIRED) | Q(status=Booking.Status.RESERVED, expires_at__lte=now)
        summary = bookings.aggregate(
            total=Count('id'), reserved=Count('id', filter=active_hold),
            confirmed=Count('id', filter=Q(status=Booking.Status.CONFIRMED)),
            cancelled=Count('id', filter=Q(status=Booking.Status.CANCELLED)),
            completed=Count('id', filter=Q(status=Booking.Status.COMPLETED)),
            expired=Count('id', filter=expired),
            upcoming=Count('id', filter=(active_hold | Q(status=Booking.Status.CONFIRMED)) & Q(start_at__gt=now)),
            hotels=Count('id', filter=Q(room__isnull=False)),
            vehicles=Count('id', filter=Q(vehicle__isnull=False)),
        )
        recent = bookings.order_by('-created_at', '-id')[:5]
        return Response({'summary': summary, 'recent': BookingSerializer(recent, many=True).data})


class FinancialReport(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def get(self, request):
        from rest_framework.exceptions import PermissionDenied
        from payments.models import DemoPayment, DemoRefund
        user = request.user
        if not (user.is_superuser or user.role in (User.Role.HOTEL_OWNER, User.Role.VEHICLE_OWNER)):
            raise PermissionDenied('Vendor or super admin access required.')
        if set(request.query_params) - {'date_from', 'date_to'}:
            raise serializers.ValidationError('Only booking start-date filters are supported.')
        bookings = filtered_bookings(user, request.query_params)
        now = timezone.now()
        counts = bookings.aggregate(
            total=Count('id'), hotels=Count('id', filter=Q(room__isnull=False)),
            vehicles=Count('id', filter=Q(vehicle__isnull=False)),
            reserved=Count('id', filter=Q(status=Booking.Status.RESERVED, expires_at__gt=now)),
            expired=Count('id', filter=Q(status=Booking.Status.EXPIRED) | Q(status=Booking.Status.RESERVED, expires_at__lte=now)),
            confirmed=Count('id', filter=Q(status=Booking.Status.CONFIRMED)),
            cancelled=Count('id', filter=Q(status=Booking.Status.CANCELLED)),
            completed=Count('id', filter=Q(status=Booking.Status.COMPLETED)),
            upcoming=Count('id', filter=(Q(status=Booking.Status.RESERVED, expires_at__gt=now) | Q(status=Booking.Status.CONFIRMED)) & Q(start_at__gt=now)),
        )
        ids = bookings.order_by().values('id')
        payments = DemoPayment.objects.filter(booking_id__in=ids)
        refunds = DemoRefund.objects.filter(payment__booking_id__in=ids)
        # Sum Decimal model values in Python: SQLite SUM can round decimal amounts as floats.
        gross = sum(payments.values_list('amount', flat=True).iterator(), Decimal('0.00'))
        refund_total = Decimal('0.00')
        fees = Decimal('0.00')
        refund_count = 0
        for amount, fee in refunds.values_list('amount', 'fee').iterator():
            refund_total += amount
            fees += fee
            refund_count += 1
        return Response({'bookings': counts, 'demo': {
            'payment_count': payments.count(), 'refund_count': refund_count,
            'gross_payments': f'{gross:.2f}', 'refunds': f'{refund_total:.2f}',
            'cancellation_fees': f'{fees:.2f}', 'net_collections': f'{gross - refund_total:.2f}',
        }})


class BookingDetail(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return scoped_bookings(self.request.user)


class CurrentPolicy(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"version": POLICY_VERSION, "hold_minutes": settings.BOOKING_HOLD_MINUTES, "cancellation_fee_percent": 5, "terms": TERMS})


class RoomAvailability(APIView):
    permission_classes = [CustomerOnly]

    def get(self, request, room_id):
        from django.shortcuts import get_object_or_404
        from hotels.models import Room

        params = request.query_params
        if set(params) != {'month'} or len(params.getlist('month')) != 1 or not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', params.get('month', '')):
            raise serializers.ValidationError({'month': 'Provide one month as YYYY-MM.'})
        year, month = map(int, params['month'].split('-'))
        if not 2000 <= year <= 2099:
            raise serializers.ValidationError({'month': 'Choose a year between 2000 and 2099.'})
        room = get_object_or_404(Room, pk=room_id, is_available=True, hotel__owner__is_active=True, hotel__owner__role=User.Role.HOTEL_OWNER)
        tz = ZoneInfo('Asia/Kathmandu')
        first = date(year, month, 1)
        next_month = date(year + (month == 12), month % 12 + 1, 1)
        month_start = datetime.combine(first, time(14), tzinfo=tz)
        month_end = datetime.combine(next_month, time(14), tzinfo=tz)
        active = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.RESERVED, expires_at__gt=timezone.now())
        intervals = Booking.objects.filter(active, room=room, start_at__lt=month_end, end_at__gt=month_start).values_list('start_at', 'end_at')
        occupied = set()
        for start, end in intervals:
            day = max(first, timezone.localtime(start, tz).date())
            last = min(next_month, timezone.localtime(end, tz).date())
            while day < last:
                occupied.add(day.isoformat())
                day += timedelta(days=1)
        return Response({'month': params['month'], 'occupied_nights': sorted(occupied)})


class HotelPreview(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = HotelPreviewRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        return Response(preview(customer=request.user, kind="room", resource_id=data["room_id"], start_at=data["start_at"], end_at=data["end_at"], guests=data["guests"]))


class VehiclePreview(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = VehiclePreviewRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        return Response(preview(customer=request.user, kind="vehicle", resource_id=data["vehicle_id"], start_at=data["start_at"], end_at=data["end_at"], road_type=data["road_type"]))


class HotelBooking(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = HotelRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        booking = reserve(customer=request.user, kind="room", resource_id=data["room_id"], start_at=data["start_at"], end_at=data["end_at"], guests=data["guests"], quote_token=data.get("quote_token"), terms_accepted=data["terms_accepted"], terms_version=data["terms_version"])
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class VehicleBooking(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = VehicleRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        booking = reserve(customer=request.user, kind="vehicle", resource_id=data["vehicle_id"], start_at=data["start_at"], end_at=data["end_at"], road_type=data["road_type"], quote_token=data.get("quote_token"), terms_accepted=data["terms_accepted"], terms_version=data["terms_version"])
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class Checkout(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request, kind):
        from payments import esewa
        if kind not in ('hotel', 'vehicle'):
            raise serializers.ValidationError('Invalid booking type.')
        form = (HotelRequest if kind == 'hotel' else VehicleRequest)(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        if not data.get('quote_token'):
            raise serializers.ValidationError({'quote_token': 'Review the booking before continuing to payment.'})
        try:
            # Both records are created together: a configuration or payment-start
            # failure must not leave an unpayable hold behind.
            with transaction.atomic():
                esewa.configured()
                booking = reserve(customer=request.user, kind='room' if kind == 'hotel' else 'vehicle',
                                  resource_id=data['room_id' if kind == 'hotel' else 'vehicle_id'],
                                  start_at=data['start_at'], end_at=data['end_at'],
                                  guests=data.get('guests'), road_type=data.get('road_type', ''),
                                  terms_accepted=data['terms_accepted'], terms_version=data['terms_version'],
                                  quote_token=data['quote_token'])
                payment = esewa.initiate(request.user, booking.pk)
        except esewa.VerificationError as exc:
            raise serializers.ValidationError(str(exc)) from exc
        return Response({'booking_id': booking.pk, **payment}, status=status.HTTP_201_CREATED)


class CompleteBooking(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, booking_id):
        from payments.views import require_empty_body
        from .completion import complete_booking
        require_empty_body(request)
        if not request.user.is_superuser:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Super admin access required.')
        return Response(BookingSerializer(complete_booking(request.user, booking_id)).data)
