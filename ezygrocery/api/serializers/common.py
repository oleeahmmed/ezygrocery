from rest_framework import serializers
from django.contrib.auth import get_user_model

from ezygrocery.models import (
    Moholla, Shop, Category, MasterProduct, ShopProduct, MasterProductReview,
    Cart, CartItem, Customer, Order, OrderItem, RefundRequest,
    Coupon, Promotion, HeroSlider, SpecialOffer, ContactMessage,
    BlogPost, FAQ, StoreSettings, Notification, DistanceSlab, WeightSlab,
)

from ezygrocery.qty_utils import (
    format_quantity_display,
    line_weight_kg,
    price_label_for,
    product_qty_context,
)

User = get_user_model()


class ProductSaleMetaMixin:
    """Shared sale_mode / qty metadata for product serializers."""

    def get_sale_fields(self, master):
        ctx = product_qty_context(master)
        return {
            'sale_mode': ctx['sale_mode'],
            'min_order_qty': ctx['min_order_qty'],
            'qty_step': ctx['qty_step'],
            'weight': master.weight or '',
            'weight_kg': master.weight_kg,
            'price_label': ctx['price_label'],
        }


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'first_name', 'last_name', 'phone', 'is_active']
        read_only_fields = ['id']


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, min_length=6)


class MohollaSerializer(serializers.ModelSerializer):
    shop_count = serializers.SerializerMethodField()

    class Meta:
        model = Moholla
        fields = ['id', 'name', 'slug', 'area_code', 'description', 'image', 'is_active', 'serial', 'shop_count']

    def get_shop_count(self, obj):
        return obj.shops.filter(is_active=True).count()


class ShopListSerializer(serializers.ModelSerializer):
    moholla_name = serializers.CharField(source='moholla.name', read_only=True)
    product_count = serializers.SerializerMethodField()

    class Meta:
        model = Shop
        fields = [
            'id', 'name', 'slug', 'moholla', 'moholla_name', 'address', 'phone',
            'logo', 'banner', 'is_active', 'is_verified', 'latitude', 'longitude', 'product_count',
        ]

    def get_product_count(self, obj):
        return obj.shop_products.filter(is_active=True).count()


class ShopDetailSerializer(serializers.ModelSerializer):
    moholla = MohollaSerializer(read_only=True)
    owner = UserSerializer(read_only=True)
    owner_name = serializers.SerializerMethodField()
    total_products = serializers.SerializerMethodField()
    total_orders = serializers.SerializerMethodField()

    class Meta:
        model = Shop
        fields = [
            'id', 'name', 'slug', 'owner', 'owner_name', 'moholla', 'address', 'phone', 'email',
            'logo', 'banner', 'gallery_image_1', 'gallery_image_2', 'gallery_image_3',
            'owner_photo', 'description', 'about_text',
            'meta_title', 'meta_description',
            'business_type', 'opening_hours', 'is_active', 'is_verified',
            'latitude', 'longitude', 'total_products', 'total_orders',
        ]

    def get_owner_name(self, obj):
        if obj.owner:
            name = f'{obj.owner.first_name} {obj.owner.last_name}'.strip()
            return name or obj.owner.get_full_name() or obj.owner.email
        return ''

    def get_total_products(self, obj):
        return obj.total_products()

    def get_total_orders(self, obj):
        return obj.total_orders()


class PublicShopDetailSerializer(ShopDetailSerializer):
    """Shop page for anyone: no owner account data, email or order volume."""

    class Meta(ShopDetailSerializer.Meta):
        fields = [
            f for f in ShopDetailSerializer.Meta.fields
            if f not in ('owner', 'owner_name', 'email', 'total_orders')
        ]


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()
    parent_slug = serializers.CharField(source='parent.slug', read_only=True, default=None)
    image = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'slug', 'image', 'image_url', 'icon', 'description', 'serial',
            'is_active', 'product_count', 'parent', 'parent_slug',
        ]

    def _category_image(self, obj):
        if obj.image:
            request = self.context.get('request')
            url = obj.image.url
            if request and url.startswith('/'):
                return request.build_absolute_uri(url)
            return url
        return obj.image_url or None

    def get_image(self, obj):
        return self._category_image(obj)

    def get_product_count(self, obj):
        return obj.get_product_count()


class CategoryTreeSerializer(serializers.ModelSerializer):
    children = serializers.SerializerMethodField()
    product_count = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    icon = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'image', 'image_url', 'icon', 'description', 'serial', 'product_count', 'children']

    def _abs_url(self, file_field):
        if not file_field:
            return None
        request = self.context.get('request')
        url = file_field.url
        if request and url.startswith('/'):
            return request.build_absolute_uri(url)
        return url

    def get_image(self, obj):
        if obj.image:
            return self._abs_url(obj.image)
        return obj.image_url or None

    def get_icon(self, obj):
        if not obj.icon:
            return None
        if obj.icon.startswith('http://') or obj.icon.startswith('https://'):
            return obj.icon
        return obj.icon

    def get_product_count(self, obj):
        return obj.get_product_count()

    def get_children(self, obj):
        children = obj.children.filter(is_active=True).order_by('serial', 'name')
        return CategoryTreeSerializer(children, many=True, context=self.context).data


class MasterProductListSerializer(ProductSaleMetaMixin, serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    product_image = serializers.SerializerMethodField()
    lowest_price = serializers.SerializerMethodField()
    shop_count = serializers.SerializerMethodField()
    avg_rating = serializers.SerializerMethodField()
    sale_mode = serializers.CharField(read_only=True)
    min_order_qty = serializers.DecimalField(max_digits=10, decimal_places=3, read_only=True)
    qty_step = serializers.DecimalField(max_digits=10, decimal_places=3, read_only=True)
    price_label = serializers.SerializerMethodField()

    class Meta:
        model = MasterProduct
        fields = [
            'id', 'name', 'slug', 'sku', 'category', 'category_name', 'image',
            'product_image', 'product_image_url', 'brand', 'mrp', 'weight', 'weight_kg',
            'sale_mode', 'min_order_qty', 'qty_step', 'price_label', 'is_active',
            'lowest_price', 'shop_count', 'avg_rating',
        ]

    def get_product_image(self, obj):
        if obj.image:
            return obj.image.url
        return obj.product_image_url or None

    def get_lowest_price(self, obj):
        return obj.lowest_price()

    def get_shop_count(self, obj):
        return obj.total_shops_selling()

    def get_avg_rating(self, obj):
        return obj.average_rating()

    def get_price_label(self, obj):
        return price_label_for(obj.sale_mode)


class MasterProductDetailSerializer(MasterProductListSerializer):
    class Meta(MasterProductListSerializer.Meta):
        fields = MasterProductListSerializer.Meta.fields + [
            'description', 'barcode', 'short_description',
        ]


class ShopProductSerializer(ProductSaleMetaMixin, serializers.ModelSerializer):
    product_name = serializers.CharField(source='master_product.name', read_only=True)
    product_slug = serializers.CharField(source='master_product.slug', read_only=True)
    product_image = serializers.SerializerMethodField()
    shop_name = serializers.CharField(source='shop.name', read_only=True)
    shop_slug = serializers.CharField(source='shop.slug', read_only=True)
    category = serializers.CharField(source='master_product.category.name', read_only=True)
    category_slug = serializers.CharField(source='master_product.category.slug', read_only=True)
    short_description = serializers.CharField(source='master_product.short_description', read_only=True)
    product_description = serializers.SerializerMethodField()
    shop_phone = serializers.CharField(source='shop.phone', read_only=True)
    final_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    is_on_sale = serializers.BooleanField(read_only=True)
    discount_percentage = serializers.FloatField(read_only=True)
    profit_margin = serializers.SerializerMethodField()
    profit_percentage = serializers.SerializerMethodField()
    master_mrp = serializers.DecimalField(source='master_product.mrp', read_only=True, max_digits=10, decimal_places=2)
    sale_mode = serializers.CharField(source='master_product.sale_mode', read_only=True)
    min_order_qty = serializers.DecimalField(source='master_product.min_order_qty', max_digits=10, decimal_places=3, read_only=True)
    qty_step = serializers.DecimalField(source='master_product.qty_step', max_digits=10, decimal_places=3, read_only=True)
    weight = serializers.CharField(source='master_product.weight', read_only=True)
    weight_kg = serializers.DecimalField(source='master_product.weight_kg', max_digits=8, decimal_places=3, read_only=True, allow_null=True)
    price_label = serializers.SerializerMethodField()

    class Meta:
        model = ShopProduct
        fields = [
            'id', 'shop', 'shop_name', 'shop_slug', 'master_product', 'product_name', 'product_slug',
            'product_image', 'product_image_url', 'category', 'category_slug', 'short_description', 'product_description',
            'shop_phone', 'shop_sku', 'cost_price', 'selling_price', 'master_mrp',
            'discount_price', 'stock', 'low_stock_alert', 'location_in_shop', 'notes',
            'is_active', 'is_featured', 'final_price',
            'is_on_sale', 'discount_percentage', 'profit_margin', 'profit_percentage',
            'sale_mode', 'min_order_qty', 'qty_step', 'weight', 'weight_kg', 'price_label',
        ]

    def get_profit_margin(self, obj):
        return obj.profit_margin

    def get_profit_percentage(self, obj):
        return round(float(obj.profit_percentage), 1)

    def get_product_image(self, obj):
        return obj.product_image

    def get_product_description(self, obj):
        master = obj.master_product
        return master.description or master.short_description or ''

    def get_price_label(self, obj):
        return price_label_for(obj.master_product.sale_mode)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Alias for quick-view / frontend compatibility
        data['description'] = data.get('product_description') or ''
        return data


# Shop-private fields: never sent to customers / anonymous users.
SHOP_PRIVATE_PRODUCT_FIELDS = {
    'cost_price', 'profit_margin', 'profit_percentage',
    'low_stock_alert', 'location_in_shop', 'notes',
}


class PublicShopProductSerializer(ShopProductSerializer):
    """ShopProductSerializer without cost/profit and internal shop notes."""

    class Meta(ShopProductSerializer.Meta):
        fields = [f for f in ShopProductSerializer.Meta.fields if f not in SHOP_PRIVATE_PRODUCT_FIELDS]


class MasterProductReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = MasterProductReview
        fields = [
            'id', 'master_product', 'user', 'user_name', 'shop', 'rating', 'title',
            'comment', 'is_verified_purchase', 'is_approved', 'created_at',
        ]
        read_only_fields = ['user', 'is_verified_purchase', 'is_approved']


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='shop_product.master_product.name', read_only=True)
    product_image = serializers.SerializerMethodField()
    unit_price = serializers.DecimalField(source='shop_product.final_price', max_digits=10, decimal_places=2, read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    shop_name = serializers.CharField(source='shop_product.shop.name', read_only=True)
    shop_id = serializers.IntegerField(source='shop_product.shop_id', read_only=True)
    weight_kg = serializers.DecimalField(
        source='shop_product.master_product.weight_kg', max_digits=8, decimal_places=3,
        read_only=True, allow_null=True,
    )
    weight_label = serializers.CharField(source='shop_product.master_product.weight', read_only=True)
    sale_mode = serializers.CharField(source='shop_product.master_product.sale_mode', read_only=True)
    min_order_qty = serializers.DecimalField(
        source='shop_product.master_product.min_order_qty', max_digits=10, decimal_places=3, read_only=True,
    )
    qty_step = serializers.DecimalField(
        source='shop_product.master_product.qty_step', max_digits=10, decimal_places=3, read_only=True,
    )
    price_label = serializers.SerializerMethodField()
    quantity_display = serializers.SerializerMethodField()
    line_weight_kg = serializers.SerializerMethodField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=3)

    class Meta:
        model = CartItem
        fields = [
            'id', 'shop_product', 'product_name', 'product_image', 'shop_name',
            'shop_id', 'weight_kg', 'weight_label', 'sale_mode', 'min_order_qty', 'qty_step',
            'price_label', 'quantity', 'quantity_display', 'line_weight_kg',
            'unit_price', 'total_price',
        ]

    def get_product_image(self, obj):
        return obj.shop_product.product_image

    def get_price_label(self, obj):
        return price_label_for(obj.shop_product.master_product.sale_mode)

    def get_quantity_display(self, obj):
        master = obj.shop_product.master_product
        return format_quantity_display(
            obj.quantity,
            sale_mode=master.sale_mode,
            weight_label=master.weight or '',
        )

    def get_line_weight_kg(self, obj):
        master = obj.shop_product.master_product
        return line_weight_kg(obj.quantity, master.sale_mode, master.weight_kg)


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_items = serializers.DecimalField(max_digits=10, decimal_places=3, read_only=True)

    class Meta:
        model = Cart
        fields = ['id', 'items', 'total_price', 'total_items', 'created_at']


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='shop_product.master_product.name', read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'shop_product', 'product_name', 'quantity', 'price', 'subtotal']


class OrderListSerializer(serializers.ModelSerializer):
    shop_name = serializers.CharField(source='shop.name', read_only=True)
    items_count = serializers.SerializerMethodField()
    rider_name = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'shop', 'shop_name', 'full_name', 'phone', 'address',
            'total_amount', 'status', 'payment_method', 'delivery_location', 'delivery_charge',
            'customer_latitude', 'customer_longitude', 'items_count', 'rider', 'rider_name',
            'created_at',
        ]

    def get_items_count(self, obj):
        return obj.items.count()

    def get_rider_name(self, obj):
        if obj.rider:
            return obj.rider.user.get_full_name() or obj.rider.user.email
        return None


class OrderDetailSerializer(serializers.ModelSerializer):
    shop = ShopListSerializer(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    rider_name = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'shop', 'moholla', 'status', 'payment_method',
            'full_name', 'email', 'phone', 'address', 'special_instructions',
            'delivery_location', 'delivery_charge', 'delivery_fee', 'delivery_distance',
            'total_weight_kg', 'distance_charge', 'weight_charge',
            'distance_slab_name', 'weight_slab_name',
            'customer_latitude', 'customer_longitude', 'total_amount', 'rider',
            'rider_name', 'expected_delivery_time', 'actual_delivery_time',
            'cancellation_reason', 'items', 'created_at', 'updated_at',
        ]

    def get_rider_name(self, obj):
        if obj.rider:
            return obj.rider.user.get_full_name() or obj.rider.user.email
        return None


class CouponSerializer(serializers.ModelSerializer):
    is_valid = serializers.SerializerMethodField()

    class Meta:
        model = Coupon
        fields = [
            'id', 'code', 'discount_type', 'discount_value', 'minimum_amount',
            'maximum_discount', 'valid_from', 'valid_to', 'is_active', 'is_valid',
        ]

    def get_is_valid(self, obj):
        return obj.is_valid()


class PromotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Promotion
        fields = ['id', 'title', 'description', 'image', 'link_url', 'is_active', 'start_date', 'end_date', 'serial']


class HeroSliderSerializer(serializers.ModelSerializer):
    class Meta:
        model = HeroSlider
        fields = ['id', 'title', 'subtitle', 'description', 'image', 'button_text', 'button_link', 'is_active', 'serial']


class SpecialOfferSerializer(serializers.ModelSerializer):
    class Meta:
        model = SpecialOffer
        fields = [
            'id', 'title', 'subtitle', 'description', 'discount_percentage',
            'background_color', 'button_text', 'button_link', 'is_active', 'serial',
        ]


class BlogPostListSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.get_full_name', read_only=True)

    class Meta:
        model = BlogPost
        fields = ['id', 'title', 'slug', 'author_name', 'featured_image', 'excerpt', 'published_at', 'view_count']


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = ['id', 'question', 'answer', 'category', 'is_active', 'serial']


class StoreSettingsSerializer(serializers.ModelSerializer):
    logo = serializers.SerializerMethodField()
    logo_dark = serializers.SerializerMethodField()
    favicon = serializers.SerializerMethodField()
    og_image = serializers.SerializerMethodField()

    class Meta:
        model = StoreSettings
        fields = [
            'store_name', 'logo', 'logo_dark', 'favicon', 'contact_email', 'contact_phone', 'address',
            'store_description', 'currency', 'currency_symbol',
            'facebook_url', 'twitter_url', 'instagram_url', 'linkedin_url', 'youtube_url', 'whatsapp_number',
            'base_delivery_charge', 'per_km_charge', 'free_distance_km', 'minimum_order_amount',
            'about_us', 'privacy_policy', 'terms_conditions', 'shipping_policy', 'return_policy', 'refund_policy',
            'meta_title', 'meta_description', 'og_image', 'maintenance_mode',
        ]

    def _abs_url(self, file_field):
        if not file_field:
            return None
        request = self.context.get('request')
        url = file_field.url
        if request and url.startswith('/'):
            return request.build_absolute_uri(url)
        return url

    def get_logo(self, obj):
        return self._abs_url(obj.logo)

    def get_logo_dark(self, obj):
        return self._abs_url(obj.logo_dark)

    def get_favicon(self, obj):
        return self._abs_url(obj.favicon)

    def get_og_image(self, obj):
        return self._abs_url(obj.og_image)


class AdminStoreSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoreSettings
        fields = [
            'store_name', 'logo', 'logo_dark', 'favicon', 'contact_email', 'contact_phone', 'address',
            'store_description', 'currency', 'currency_symbol', 'maintenance_mode',
            'facebook_url', 'twitter_url', 'instagram_url', 'linkedin_url', 'youtube_url', 'whatsapp_number',
            'base_delivery_charge', 'per_km_charge', 'free_distance_km', 'minimum_order_amount',
            'shipping_policy', 'return_policy', 'privacy_policy', 'terms_conditions', 'about_us', 'refund_policy',
            'meta_title', 'meta_description', 'meta_keywords',
            'og_title', 'og_description', 'og_image', 'canonical_url',
        ]


class ContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ['id', 'name', 'email', 'phone', 'subject', 'message', 'created_at']
        read_only_fields = ['created_at']


class DeliveryEstimateSerializer(serializers.Serializer):
    customer_latitude = serializers.FloatField(required=False)
    customer_longitude = serializers.FloatField(required=False)
    delivery_distance_km = serializers.FloatField(required=False, min_value=0)
    shop_id = serializers.IntegerField(required=False)
    items_subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    weight_kg = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, default=0)

    def validate(self, data):
        has_coords = (
            data.get('customer_latitude') is not None
            and data.get('customer_longitude') is not None
        )
        has_distance = data.get('delivery_distance_km') is not None
        if not has_coords and not has_distance:
            raise serializers.ValidationError(
                'Provide GPS coordinates or delivery distance in km.',
            )
        return data


class ShopDeliveryEstimateSerializer(serializers.Serializer):
    shop_id = serializers.IntegerField()
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    weight_kg = serializers.DecimalField(max_digits=8, decimal_places=3, required=False, default=0)


class DeliveryEstimateCartSerializer(serializers.Serializer):
    customer_latitude = serializers.FloatField(required=False)
    customer_longitude = serializers.FloatField(required=False)
    delivery_distance_km = serializers.FloatField(required=False, min_value=0)
    shops = ShopDeliveryEstimateSerializer(many=True)

    def validate(self, data):
        if not data.get('shops'):
            raise serializers.ValidationError({'shops': 'At least one shop is required.'})
        return data


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            'id', 'notification_type', 'title', 'message', 'order', 'shop',
            'is_read', 'read_at', 'link_url', 'created_at',
        ]
        read_only_fields = fields


class DistanceSlabSerializer(serializers.ModelSerializer):
    class Meta:
        model = DistanceSlab
        fields = ['id', 'name', 'min_distance', 'max_distance', 'delivery_charge', 'is_active', 'serial']


class WeightSlabSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeightSlab
        fields = ['id', 'name', 'min_weight_kg', 'max_weight_kg', 'surcharge', 'is_active', 'serial']
