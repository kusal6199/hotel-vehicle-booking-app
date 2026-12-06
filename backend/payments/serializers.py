from rest_framework import serializers
from .models import DemoPayment, DemoRefund


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoRefund
        fields = ('amount', 'fee', 'created_at')
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    refund = RefundSerializer(read_only=True, allow_null=True)

    class Meta:
        model = DemoPayment
        fields = ('amount', 'method', 'created_at', 'refund')
        read_only_fields = fields
