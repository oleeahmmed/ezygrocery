from decimal import Decimal

from rest_framework import serializers

from ezygrocery.models import Customer, RefundRequest

from .common import UserSerializer


class CustomerSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    moholla_name = serializers.CharField(source='default_moholla.name', read_only=True)
    default_moholla_slug = serializers.CharField(source='default_moholla.slug', read_only=True)
    default_shop_name = serializers.CharField(source='default_shop.name', read_only=True)
    default_shop_slug = serializers.CharField(source='default_shop.slug', read_only=True)
    total_orders = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            'id', 'user', 'default_moholla', 'moholla_name', 'default_moholla_slug',
            'default_shop', 'default_shop_name', 'default_shop_slug',
            'phone', 'alt_phone', 'address', 'address_label', 'city', 'avatar', 'date_of_birth',
            'latitude', 'longitude', 'preferred_payment', 'total_orders',
        ]

    def get_total_orders(self, obj):
        return obj.total_orders()


class CustomerUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            'default_moholla', 'default_shop', 'phone', 'alt_phone', 'address',
            'address_label', 'city', 'avatar', 'date_of_birth', 'latitude', 'longitude',
            'preferred_payment',
        ]


class MohollaPinSerializer(serializers.Serializer):
    moholla_slug = serializers.CharField(required=False, allow_blank=True)


class LocationDetectSerializer(serializers.Serializer):
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class AddToCartSerializer(serializers.Serializer):
    shop_product_id = serializers.IntegerField()
    quantity = serializers.DecimalField(
        max_digits=10, decimal_places=3, min_value=Decimal('0.001'), default=Decimal('1'),
        coerce_to_string=False,
    )

    def validate_quantity(self, value):
        return Decimal(str(value))


class UpdateCartItemSerializer(serializers.Serializer):
    quantity = serializers.DecimalField(
        max_digits=10, decimal_places=3, min_value=Decimal('0'), coerce_to_string=False,
    )

    def validate_quantity(self, value):
        return Decimal(str(value))


class CheckoutSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=100)
    phone = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    address = serializers.CharField()
    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)
    delivery_distance_km = serializers.FloatField(required=False, min_value=0)
    payment_method = serializers.ChoiceField(choices=['cod', 'bkash', 'nagad'], default='cod')
    special_instructions = serializers.CharField(required=False, allow_blank=True)
    moholla_id = serializers.IntegerField(required=False)
    coupon_code = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        has_coords = data.get('latitude') is not None and data.get('longitude') is not None
        has_distance = data.get('delivery_distance_km') is not None
        if not has_coords and not has_distance:
            raise serializers.ValidationError(
                'Provide delivery GPS location or approximate distance in km.',
            )
        return data


class RefundRequestSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)

    class Meta:
        model = RefundRequest
        fields = ['id', 'order', 'order_number', 'reason', 'amount', 'is_approved', 'processed_at', 'created_at']
        read_only_fields = ['is_approved', 'processed_at']
