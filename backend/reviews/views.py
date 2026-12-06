from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from bookings.models import Booking
from bookings.services import Conflict
from bookings.views import CustomerOnly
from config.catalog import public_hotels, public_vehicles
from accounts.models import User
from hotels.models import Room
from payments.models import DemoPayment, DemoRefund
from payments.services import customer_booking_lock
from .models import Review
from .serializers import ReviewSerializer


class BookingReview(APIView):
    permission_classes = [CustomerOnly]

    def target(self, request, booking):
        if set(request.query_params) - {'target'} or len(request.query_params.getlist('target')) > 1:
            raise ValidationError('Provide at most one review target.')
        target = request.query_params.get('target') or ('hotel' if booking.room_id else 'vehicle')
        if target not in (('hotel', 'room') if booking.room_id else ('vehicle',)):
            raise ValidationError('Review target does not match this booking.')
        return target

    def get(self, request, booking_id):
        booking = get_object_or_404(Booking, pk=booking_id, customer=request.user)
        review = Review.objects.filter(booking=booking, target=self.target(request, booking)).first()
        if not review:
            return Response({'review': None})
        return Response({'review': ReviewSerializer(review).data})

    def post(self, request, booking_id):
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with customer_booking_lock(request.user, booking_id) as booking:
            target = self.target(request, booking)
            payment = DemoPayment.objects.filter(booking=booking).first()
            if booking.status not in (Booking.Status.CONFIRMED, Booking.Status.COMPLETED) or booking.end_at > timezone.now() or not payment or DemoRefund.objects.filter(payment=payment).exists():
                raise Conflict('Only paid bookings after their end can be reviewed.')
            if Review.objects.filter(booking=booking, target=target).exists():
                raise Conflict('This part of the booking has already been reviewed.')
            try:
                review = Review.objects.create(booking=booking, target=target, **serializer.validated_data)
            except IntegrityError:
                raise Conflict('This booking has already been reviewed.')
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class ReviewPagination(PageNumberPagination):
    page_size = 20


class PublicReviews(generics.ListAPIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    serializer_class = ReviewSerializer
    pagination_class = ReviewPagination

    def get_queryset(self):
        kind = self.kwargs['kind']
        pk = self.kwargs['pk']
        if kind == 'hotels':
            get_object_or_404(public_hotels(), pk=pk)
            queryset = Review.objects.filter(booking__room__hotel_id=pk, target=Review.Target.HOTEL)
        elif kind == 'rooms':
            get_object_or_404(Room, pk=pk, is_available=True, hotel__owner__is_active=True, hotel__owner__role=User.Role.HOTEL_OWNER)
            queryset = Review.objects.filter(booking__room_id=pk, target=Review.Target.ROOM)
        elif kind == 'vehicles':
            get_object_or_404(public_vehicles(), pk=pk)
            queryset = Review.objects.filter(booking__vehicle_id=pk, target=Review.Target.VEHICLE)
        else:
            raise NotFound()
        return queryset.select_related('booking__customer')
