from collections.abc import Mapping

from django.conf import settings
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.serializers import BookingSerializer
from bookings.views import CustomerOnly
from .services import cancel, cancellation_preview, pay
from . import esewa


def require_empty_body(request):
    if not isinstance(request.data, Mapping) or request.data:
        raise ValidationError('No payment details or other fields are accepted.')


class DemoPaymentView(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request, booking_id):
        if not settings.ALLOW_DEMO_PAYMENTS:
            raise NotFound('Payment method unavailable.')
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


class EsewaStartView(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request, booking_id):
        require_empty_body(request)
        try:
            return Response(esewa.initiate(request.user, booking_id))
        except esewa.VerificationError as exc:
            raise ValidationError(str(exc)) from exc


class EsewaCheckView(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request, transaction_uuid):
        if not isinstance(request.data, Mapping) or set(request.data) - {'data'}:
            raise ValidationError('Only eSewa response data is accepted.')
        try:
            status = esewa.reconcile(request.user, transaction_uuid, request.data.get('data'))
            return Response({'status': status})
        except esewa.VerificationError as exc:
            raise ValidationError(str(exc)) from exc
