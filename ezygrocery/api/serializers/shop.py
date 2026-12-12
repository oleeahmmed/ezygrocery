from decimal import Decimal

from django.db import IntegrityError, transaction
from rest_framework import serializers

from ezygrocery.models import ShopProduct, Order, ShopSalesReport, Shop

from .common import ShopProductSerializer, OrderDetailSerializer, OrderListSerializer


class ShopProductCreateUpdateSerializer(serializers.ModelSerializer):
    selling_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True,
    )
    cost_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True,
    )

    class Meta:
        model = ShopProduct
        fields = [
            'master_product', 'shop_sku', 'product_image_url', 'cost_price', 'selling_price',
            'discount_price', 'stock', 'low_stock_alert', 'location_in_shop', 'notes',
            'is_active', 'is_featured',
        ]

    def _resolve_master(self, attrs):
        master = attrs.get('master_product')
        if master:
            return master
        if self.instance:
            return self.instance.master_product
        return None

    def validate(self, attrs):
        master = self._resolve_master(attrs)
        shop = self.instance.shop if self.instance else self.context.get('shop')
        if shop and master:
            dupes = ShopProduct.objects.filter(shop=shop, master_product=master)
            if self.instance:
                dupes = dupes.exclude(pk=self.instance.pk)
            if dupes.exists():
                raise serializers.ValidationError({
                    'master_product': 'This product is already linked to your shop.',
                })
        selling = attrs.get('selling_price')
        if selling in (None, ''):
            if master:
                attrs['selling_price'] = master.mrp
            elif not self.instance:
                raise serializers.ValidationError({'selling_price': 'Selling price or master product required'})
        cost = attrs.get('cost_price')
        if cost in (None, ''):
            sp = attrs.get('selling_price')
            if sp is None and self.instance:
                sp = self.instance.selling_price
            if sp is not None:
                attrs['cost_price'] = Decimal(sp) * Decimal('0.70')
        return attrs

    _DUPLICATE_ERROR = {'master_product': 'This product is already linked to your shop.'}

    def create(self, validated_data):
        # validate() catches the normal case; this covers two requests racing.
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError:
            raise serializers.ValidationError(self._DUPLICATE_ERROR)

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                return super().update(instance, validated_data)
        except IntegrityError:
            raise serializers.ValidationError(self._DUPLICATE_ERROR)


class ShopOrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['pending', 'processing', 'shipped', 'delivered', 'cancelled'])
    cancellation_reason = serializers.CharField(required=False, allow_blank=True)


class ShopOrderDeliverySerializer(serializers.Serializer):
    total_weight_kg = serializers.DecimalField(max_digits=8, decimal_places=3, min_value=0)


class ShopAssignRiderSerializer(serializers.Serializer):
    rider_id = serializers.IntegerField()


class ShopRiderListSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    phone = serializers.CharField()
    rating = serializers.DecimalField(max_digits=3, decimal_places=2)
    total_deliveries = serializers.IntegerField()


class ShopSalesReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopSalesReport
        fields = ['id', 'shop', 'date', 'total_orders', 'total_sales', 'total_items_sold']


class ShopOwnerUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shop
        fields = [
            'name', 'address', 'phone', 'email', 'description', 'about_text',
            'business_type', 'opening_hours', 'logo', 'banner',
            'gallery_image_1', 'gallery_image_2', 'gallery_image_3', 'owner_photo',
            'latitude', 'longitude',
        ]
