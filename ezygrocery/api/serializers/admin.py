from rest_framework import serializers
from django.contrib.auth import get_user_model

from ezygrocery.models import Shop, Order, Rider

from .common import UserSerializer, ShopListSerializer, OrderListSerializer, DistanceSlabSerializer, StoreSettingsSerializer

User = get_user_model()


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'first_name', 'last_name', 'phone', 'is_active', 'is_staff', 'is_superuser']


class AdminShopSerializer(serializers.ModelSerializer):
    owner = UserSerializer(read_only=True)
    moholla_name = serializers.CharField(source='moholla.name', read_only=True)

    class Meta:
        model = Shop
        fields = [
            'id', 'name', 'slug', 'owner', 'moholla', 'moholla_name', 'address', 'phone',
            'is_active', 'is_verified', 'suspended_until', 'commission_rate',
        ]


class AssignRiderSerializer(serializers.Serializer):
    rider_id = serializers.IntegerField()


class AdminAnalyticsSerializer(serializers.Serializer):
    total_orders = serializers.IntegerField()
    total_users = serializers.IntegerField()
    total_shops = serializers.IntegerField()
    total_riders = serializers.IntegerField()
    pending_orders = serializers.IntegerField()
    delivered_orders = serializers.IntegerField()
    total_revenue = serializers.DecimalField(max_digits=12, decimal_places=2)
