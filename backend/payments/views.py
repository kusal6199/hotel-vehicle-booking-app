from collections.abc import Mapping

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.serializers import BookingSerializer
from bookings.views import CustomerOnly
from .services import cancel, cancellation_preview, pay


def require_empty_body(request):
    if not isinstance(request.data, Mapping) or request.data:
        raise ValidationError('No payment details or other fields are accepted.')


class DemoPaymentView(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request, booking_id):
        require_empty_body(request)
        payment = pay(request.user, booking_id)
        return Response(BookingSerializer(payment.booking).data)


class CancelBookingView(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request, booking_id):
        require_empty_body(request)
        booking = cancel(request.user, booking_id)
        return Response(BookingSerializer(booking).data)


class CancellationPreviewView(APIView):
    permission_classes = [CustomerOnly]

    def get(self, request, booking_id):
        return Response(cancellation_preview(request.user, booking_id))
