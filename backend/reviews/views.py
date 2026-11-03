from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from bookings.models import Booking
from bookings.services import Conflict
from bookings.views import CustomerOnly
from config.catalog import public_hotels, public_vehicles
from payments.models import DemoPayment, DemoRefund
from payments.services import customer_booking_lock
from .models import Review
from .serializers import ReviewSerializer


class BookingReview(APIView):
    permission_classes = [CustomerOnly]

    def get(self, request, booking_id):
        review = Review.objects.filter(booking_id=booking_id, booking__customer=request.user).first()
        if not review:
            if not Booking.objects.filter(pk=booking_id, customer=request.user).exists():
                raise NotFound('Booking not found.')
            return Response({'review': None})
        return Response({'review': ReviewSerializer(review).data})

    def post(self, request, booking_id):
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with customer_booking_lock(request.user, booking_id) as booking:
            payment = DemoPayment.objects.filter(booking=booking).first()
            if booking.status != Booking.Status.COMPLETED or booking.end_at > timezone.now() or not payment or DemoRefund.objects.filter(payment=payment).exists():
                raise Conflict('Only completed, paid bookings can be reviewed.')
            if Review.objects.filter(booking=booking).exists():
                raise Conflict('This booking has already been reviewed.')
            try:
                review = Review.objects.create(booking=booking, **serializer.validated_data)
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
            queryset = Review.objects.filter(booking__room__hotel_id=pk)
        elif kind == 'vehicles':
            get_object_or_404(public_vehicles(), pk=pk)
            queryset = Review.objects.filter(booking__vehicle_id=pk)
        else:
            raise NotFound()
        return queryset.select_related('booking__customer')
