from rest_framework import serializers
from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='booking.customer.username', read_only=True)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=2000, trim_whitespace=True, allow_blank=False)

    class Meta:
        model = Review
        fields = ('id', 'target', 'rating', 'comment', 'created_at', 'customer_name')
        read_only_fields = ('id', 'target', 'created_at', 'customer_name')

    def validate(self, attrs):
        if set(self.initial_data) - {'rating', 'comment'}:
            raise serializers.ValidationError('Only rating and comment are accepted.')
        return attrs
