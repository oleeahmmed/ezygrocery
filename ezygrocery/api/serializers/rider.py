from rest_framework import serializers

from ezygrocery.models import Rider, RiderEarning, RiderCashDeposit

from .common import UserSerializer, OrderListSerializer


class RiderProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = Rider
        fields = [
            'id', 'user', 'nid', 'phone', 'is_active', 'rating',
            'total_deliveries', 'on_time_rate',
        ]


class RiderOrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['shipped', 'delivered'])


class RiderEarningSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)

    class Meta:
        model = RiderEarning
        fields = [
            'id', 'order', 'order_number', 'base_payout', 'distance_bonus',
            'surge_bonus', 'incentive', 'total', 'date',
        ]


class RiderCashDepositSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiderCashDeposit
        fields = [
            'id', 'date', 'total_collected', 'deposited_amount',
            'discrepancy', 'deposited_at', 'verified',
        ]
        read_only_fields = ['id', 'discrepancy', 'deposited_at', 'verified']


class RiderCashDepositCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    total_collected = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    deposited_amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
