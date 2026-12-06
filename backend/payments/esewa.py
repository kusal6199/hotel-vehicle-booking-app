"""eSewa ePay v2 UAT only. Never settle from a browser redirect alone."""
import base64
import binascii
import hashlib
import hmac
import json
import re
import ssl
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import NotFound

from bookings.models import Booking
from bookings.services import Conflict
from .models import DemoPayment, EsewaAttempt
from .services import customer_booking_lock

PAYMENT_URL = 'https://rc-epay.esewa.com.np/api/epay/main/v2/form'
STATUS_URL = 'https://rc.esewa.com.np/api/epay/transaction/status/'
REQUEST_FIELDS = 'total_amount,transaction_uuid,product_code'
RESPONSE_FIELDS = 'transaction_code,status,total_amount,transaction_uuid,product_code,signed_field_names'


class VerificationError(Exception):
    pass


def site_url():
    value = settings.ESEWA_SITE_URL
    try:
        parts = urlsplit(value)
        if (parts.username or parts.password or not parts.hostname or parts.path or parts.query or parts.fragment
                or (parts.scheme != 'https' and not (parts.scheme == 'http' and parts.hostname in ('localhost', '127.0.0.1')))):
            raise ValueError
        _ = parts.port
    except ValueError:
        raise VerificationError('Set ESEWA_SITE_URL to an HTTPS site origin or a local HTTP origin.') from None
    return value


def configured():
    if settings.ESEWA_MERCHANT_CODE != 'EPAYTEST' or not settings.ESEWA_SECRET_KEY:
        raise VerificationError('eSewa UAT is not configured. Set the UAT merchant and secret in your local environment.')
    site_url()


def amount(value):
    # eSewa may format a response with thousands separators; reject malformed grouping.
    text = str(value)
    if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?', text):
        raise VerificationError('Invalid payment amount.')
    try:
        result = Decimal(text.replace(',', ''))
        if not result.is_finite() or result <= 0 or result != result.quantize(Decimal('0.01')):
            raise InvalidOperation
        return result.quantize(Decimal('0.01'))
    except InvalidOperation:
        raise VerificationError('Invalid payment amount.') from None


def sign(message):
    configured()
    return base64.b64encode(hmac.new(settings.ESEWA_SECRET_KEY.encode(), message.encode(), hashlib.sha256).digest()).decode()


def initiate(user, booking_id):
    configured()
    with customer_booking_lock(user, booking_id) as booking:
        now = timezone.now()
        if booking.status != Booking.Status.RESERVED or booking.expires_at <= now or booking.start_at <= now:
            raise Conflict('Payment requires an active unpaid reservation.')
        if DemoPayment.objects.filter(booking=booking).exists() or EsewaAttempt.objects.filter(booking=booking).exists():
            raise Conflict('A payment was already initiated. Check its status; do not pay again.')
        attempt = EsewaAttempt.objects.create(booking=booking, amount=booking.total_price, product_code=settings.ESEWA_MERCHANT_CODE)
        total = f'{attempt.amount:.2f}'
        transaction_uuid = str(attempt.transaction_uuid)
        signature = sign(f'total_amount={total},transaction_uuid={transaction_uuid},product_code={attempt.product_code}')
        callback = f'{site_url()}/esewa/return/{transaction_uuid}'
        fields = {'amount': total, 'tax_amount': '0', 'total_amount': total, 'transaction_uuid': transaction_uuid,
                  'product_code': attempt.product_code, 'product_service_charge': '0', 'product_delivery_charge': '0',
                  'success_url': callback, 'failure_url': callback,
                  'signed_field_names': REQUEST_FIELDS, 'signature': signature}
        return {'payment_url': PAYMENT_URL, 'fields': fields}


def verify_return(encoded, attempt):
    if not isinstance(encoded, str) or not encoded or len(encoded) > 8192:
        raise VerificationError('Missing or oversized eSewa response.')
    try:
        payload = json.loads(base64.b64decode(encoded, validate=True), parse_float=str, parse_int=str)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        raise VerificationError('Invalid eSewa response.') from None
    keys = RESPONSE_FIELDS.split(',')
    if not isinstance(payload, dict) or payload.get('signed_field_names') != RESPONSE_FIELDS or any(not isinstance(payload.get(k), str) for k in keys):
        raise VerificationError('Invalid eSewa response fields.')
    message = ','.join(f'{key}={payload[key]}' for key in keys)
    if not isinstance(payload.get('signature'), str) or not hmac.compare_digest(sign(message), payload['signature']):
        raise VerificationError('Invalid eSewa response signature.')
    if (payload['transaction_uuid'] != str(attempt.transaction_uuid) or payload['product_code'] != attempt.product_code
            or amount(payload['total_amount']) != attempt.amount or payload['status'] != 'COMPLETE'):
        raise VerificationError('eSewa response does not match this payment.')
    return payload


def status_response(attempt):
    query = urlencode({'product_code': attempt.product_code, 'total_amount': f'{attempt.amount:.2f}', 'transaction_uuid': str(attempt.transaction_uuid)})
    try:
        context = ssl.create_default_context(cafile=settings.ESEWA_CA_BUNDLE or None)
        with urlopen(f'{STATUS_URL}?{query}', timeout=8, context=context) as response:
            if response.status != 200:
                raise VerificationError('eSewa status service returned an error.')
            result = json.loads(response.read(65537), parse_float=str, parse_int=str)
    except (OSError, TimeoutError, ValueError, VerificationError):
        raise VerificationError('eSewa status could not be checked.') from None
    if (not isinstance(result, dict) or result.get('transaction_uuid') != str(attempt.transaction_uuid)
            or result.get('product_code') != attempt.product_code or amount(result.get('total_amount')) != attempt.amount):
        raise VerificationError('eSewa status does not match this payment.')
    return result


def reconcile(user, transaction_uuid, encoded=None):
    configured()
    attempt = EsewaAttempt.objects.filter(transaction_uuid=transaction_uuid, booking__customer=user).first()
    if not attempt:
        raise NotFound('Payment not found.')
    if attempt.product_code != settings.ESEWA_MERCHANT_CODE:
        raise VerificationError('The eSewa merchant configuration changed.')
    signed = verify_return(encoded, attempt) if encoded is not None else None
    try:
        result = status_response(attempt)
    except VerificationError:
        result = None
    with customer_booking_lock(user, attempt.booking_id) as booking:
        attempt = EsewaAttempt.objects.get(pk=attempt.pk)
        if attempt.status == EsewaAttempt.Status.PAID:
            return attempt.status
        if attempt.status == EsewaAttempt.Status.NEEDS_REVIEW:
            return attempt.status
        if result is None:
            if attempt.status != EsewaAttempt.Status.FAILED:
                attempt.status = EsewaAttempt.Status.UNCERTAIN
        elif result.get('status') == 'COMPLETE':
            ref = result.get('ref_id')
            if (not isinstance(ref, str) or not ref or len(ref) > 100 or (signed and signed['transaction_code'] != ref)
                    or attempt.status == EsewaAttempt.Status.FAILED or booking.status != Booking.Status.RESERVED
                    or booking.expires_at <= timezone.now() or booking.start_at <= timezone.now()
                    or booking.total_price != attempt.amount or DemoPayment.objects.filter(booking=booking).exists()):
                attempt.status = EsewaAttempt.Status.NEEDS_REVIEW
            else:
                DemoPayment.objects.create(booking=booking, amount=attempt.amount, method=DemoPayment.Method.ESEWA_UAT)
                booking.status = Booking.Status.CONFIRMED
                booking.save(update_fields=['status'])
                attempt.status = EsewaAttempt.Status.PAID
            if isinstance(ref, str) and len(ref) <= 100:
                attempt.reference = ref
        elif attempt.status != EsewaAttempt.Status.FAILED:
            # A signed COMPLETE return and a conflicting status must never be treated as a failure.
            if signed:
                attempt.status = EsewaAttempt.Status.UNCERTAIN
            elif result.get('status') == 'CANCELED':
                attempt.status = EsewaAttempt.Status.FAILED
            elif result.get('status') == 'PENDING':
                attempt.status = EsewaAttempt.Status.PENDING
            else:
                # NOT_FOUND can also mean the form has not yet reached eSewa.
                attempt.status = EsewaAttempt.Status.UNCERTAIN
        attempt.save(update_fields=['status', 'reference', 'updated_at'])
        return attempt.status
