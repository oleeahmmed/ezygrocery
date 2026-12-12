from rest_framework import serializers

from ezygrocery.models import MasterProduct


class MasterProductCatalogSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    product_image = serializers.SerializerMethodField()
    is_linked = serializers.SerializerMethodField()

    class Meta:
        model = MasterProduct
        fields = [
            'id', 'name', 'slug', 'sku', 'category', 'category_name', 'category_slug', 'brand',
            'mrp', 'product_image', 'product_image_url', 'short_description', 'is_linked',
        ]

    def get_product_image(self, obj):
        if obj.image:
            return obj.image.url
        return obj.product_image_url or None

    def get_is_linked(self, obj):
        linked_ids = self.context.get('linked_ids')
        if linked_ids is None:
            return False
        return obj.id in linked_ids


class BulkLinkItemSerializer(serializers.Serializer):
    master_product_id = serializers.IntegerField()
    selling_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    cost_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    stock = serializers.IntegerField(min_value=0, default=10)


class BulkLinkProductsSerializer(serializers.Serializer):
    items = BulkLinkItemSerializer(many=True)
