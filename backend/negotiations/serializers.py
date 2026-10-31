from decimal import Decimal
from rest_framework import serializers
from .models import Conversation, Message, Offer


class ConversationSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='booking.customer.username', read_only=True)
    owner_name = serializers.CharField(source='owner.username', read_only=True)
    vehicle_name = serializers.CharField(source='booking.vehicle.name', read_only=True)
    current_owner = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ('id', 'booking', 'customer_name', 'owner_name', 'vehicle_name', 'current_owner', 'created_at')
        read_only_fields = fields

    def get_current_owner(self, obj):
        return obj.booking.vehicle.owner_id == obj.owner_id


class CreateConversationSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(min_value=1)


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.username', read_only=True)

    class Meta:
        model = Message
        fields = ('id', 'sender_name', 'text', 'created_at')
        read_only_fields = ('id', 'sender_name', 'created_at')
        extra_kwargs = {'text': {'trim_whitespace': True, 'max_length': 2000}}


class OfferSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.username', read_only=True)

    class Meta:
        model = Offer
        fields = ('id', 'sender_name', 'amount', 'status', 'created_at', 'resolved_at')
        read_only_fields = ('id', 'sender_name', 'status', 'created_at', 'resolved_at')
        extra_kwargs = {'amount': {'min_value': Decimal('0.01')}}
