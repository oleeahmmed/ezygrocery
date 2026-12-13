from django.utils import timezone
from django.db.models import Prefetch, Q
from django.db.models.functions import Length
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from ezygrocery.models import (
    Moholla, Shop, Category, MasterProduct, ShopProduct,
    Promotion, HeroSlider, SpecialOffer, BlogPost, FAQ, StoreSettings, Coupon,
)

from ..exceptions import success_response, error_response
from ..serializers.common import (
    MohollaSerializer, ShopListSerializer, PublicShopDetailSerializer, CategorySerializer,
    CategoryTreeSerializer,
    MasterProductListSerializer, MasterProductDetailSerializer, PublicShopProductSerializer,
    PromotionSerializer, HeroSliderSerializer, SpecialOfferSerializer,
    BlogPostListSerializer, FAQSerializer, StoreSettingsSerializer, CouponSerializer,
    DeliveryEstimateSerializer, MasterProductReviewSerializer,
    DeliveryEstimateCartSerializer,
)
from ..services.delivery_service import DeliveryService
from ezygrocery.search_utils import product_search_q, product_rank


class PublicReadOnlyModelViewSet(viewsets.ReadOnlyModelViewSet):
    """Storefront read APIs — exempt from default anon throttle (100/hour)."""
    permission_classes = [AllowAny]
    throttle_classes = []


class PublicAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = []


class MohollaViewSet(PublicReadOnlyModelViewSet):
    queryset = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    serializer_class = MohollaSerializer
    lookup_field = 'slug'


class ShopViewSet(PublicReadOnlyModelViewSet):
    queryset = Shop.objects.select_related('moholla')
    lookup_field = 'slug'
    filterset_fields = ['moholla', 'is_verified']
    search_fields = ['name', 'address']

    def get_queryset(self):
        qs = super().get_queryset().selling()
        moholla_slug = self.request.query_params.get('moholla_slug')
        if moholla_slug:
            qs = qs.filter(moholla__slug=moholla_slug)
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return PublicShopDetailSerializer
        return ShopListSerializer

    @action(detail=True, methods=['get'])
    def products(self, request, slug=None):
        shop = self.get_object()
        products = ShopProduct.objects.available().filter(shop=shop).select_related(
            'master_product', 'master_product__category'
        )
        category = request.query_params.get('category')
        if category:
            products = products.filter(
                Q(master_product__category__slug=category) | Q(master_product__category__parent__slug=category)
            )
        q = request.query_params.get('q')
        if q:
            products = products.filter(product_search_q(q))
        if request.query_params.get('featured') in ('1', 'true', 'yes'):
            products = products.filter(is_featured=True)
        if request.query_params.get('on_sale') in ('1', 'true', 'yes'):
            products = products.filter(discount_price__isnull=False)
        sort = request.query_params.get('sort')
        if sort == 'price_asc':
            products = products.order_by('selling_price', 'id')
        elif sort == 'price_desc':
            products = products.order_by('-selling_price', 'id')
        elif sort == 'name':
            products = products.order_by('master_product__name', 'id')
        else:
            products = products.order_by('-is_featured', '-created_at')
        page = self.paginate_queryset(products)
        serializer = PublicShopProductSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=True, methods=['get'])
    def categories(self, request, slug=None):
        shop = self.get_object()
        category_ids = (
            ShopProduct.objects.available().filter(
                shop=shop,
                master_product__is_active=True,
            )
            .values_list('master_product__category_id', flat=True)
            .distinct()
        )
        categories = Category.objects.filter(
            id__in=category_ids,
            is_active=True,
        ).order_by('serial', 'name')
        serializer = CategorySerializer(categories, many=True, context={'request': request})
        return success_response(serializer.data)


def _category_descendant_ids(category):
    ids = {category.id}
    frontier = list(category.children.filter(is_active=True))
    while frontier:
        node = frontier.pop()
        ids.add(node.id)
        frontier.extend(node.children.filter(is_active=True))
    return ids


class CategoryViewSet(PublicReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True).order_by('serial', 'name')
    serializer_class = CategorySerializer
    lookup_field = 'slug'

    def get_queryset(self):
        qs = super().get_queryset()
        root = self.request.query_params.get('root')
        parent_slug = self.request.query_params.get('parent')
        if root in ('1', 'true', 'yes'):
            return qs.filter(parent__isnull=True)
        if parent_slug:
            return qs.filter(parent__slug=parent_slug)
        return qs

    @action(detail=False, methods=['get'])
    def tree(self, request):
        child_qs = Category.objects.filter(is_active=True).order_by('serial', 'name').prefetch_related(
            Prefetch(
                'children',
                queryset=Category.objects.filter(is_active=True).order_by('serial', 'name'),
            ),
        )
        roots = Category.objects.filter(
            parent__isnull=True, is_active=True,
        ).order_by('serial', 'name').prefetch_related(
            Prefetch('children', queryset=child_qs),
        )
        return success_response(
            CategoryTreeSerializer(roots, many=True, context={'request': request}).data,
        )

    @action(detail=True, methods=['get'])
    def products(self, request, slug=None):
        category = self.get_object()
        category_ids = _category_descendant_ids(category)
        moholla_slug = request.query_params.get('moholla')
        shop_slug = request.query_params.get('shop')
        group_by = request.query_params.get('group_by')

        if group_by == 'master':
            listing_qs = ShopProduct.objects.available().filter(
                master_product__category_id__in=category_ids,
            )
            if moholla_slug:
                listing_qs = listing_qs.filter(shop__moholla__slug=moholla_slug)
            if shop_slug:
                listing_qs = listing_qs.filter(shop__slug=shop_slug)
            master_ids = listing_qs.values_list('master_product_id', flat=True).distinct()
            masters = MasterProduct.objects.filter(
                id__in=master_ids, is_active=True,
            ).select_related('category').order_by('name')
            page = self.paginate_queryset(masters)
            serializer = MasterProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        products = ShopProduct.objects.available().filter(
            master_product__category_id__in=category_ids,
        ).select_related('shop', 'master_product')
        if moholla_slug:
            products = products.filter(shop__moholla__slug=moholla_slug)
        if shop_slug:
            products = products.filter(shop__slug=shop_slug)
        page = self.paginate_queryset(products)
        serializer = PublicShopProductSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class MasterProductViewSet(PublicReadOnlyModelViewSet):
    queryset = MasterProduct.objects.filter(is_active=True).select_related('category')
    lookup_field = 'slug'
    search_fields = ['name', 'brand', 'sku']
    filterset_fields = ['category']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return MasterProductDetailSerializer
        return MasterProductListSerializer

    @action(detail=True, methods=['get'])
    def shops(self, request, slug=None):
        product = self.get_object()
        listings = ShopProduct.objects.available().filter(
            master_product=product,
        ).select_related('shop')
        moholla_slug = request.query_params.get('moholla_slug')
        if moholla_slug:
            listings = listings.filter(shop__moholla__slug=moholla_slug)
        page = self.paginate_queryset(listings)
        serializer = PublicShopProductSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=True, methods=['get'])
    def reviews(self, request, slug=None):
        product = self.get_object()
        reviews = product.master_reviews.filter(is_approved=True).select_related('user')
        page = self.paginate_queryset(reviews)
        serializer = MasterProductReviewSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'])
    def featured(self, request):
        product_ids = ShopProduct.objects.available().filter(is_featured=True).values_list(
            'master_product_id', flat=True
        ).distinct()[:20]
        products = self.get_queryset().filter(id__in=product_ids)
        return success_response(MasterProductListSerializer(products, many=True).data)


class ShopProductViewSet(PublicReadOnlyModelViewSet):
    queryset = ShopProduct.objects.select_related('shop', 'master_product')
    serializer_class = PublicShopProductSerializer
    filterset_fields = ['shop', 'is_featured']
    # `search` is handled by product_search_q (Bangla/Banglish aware), not DRF SearchFilter.

    def get_queryset(self):
        qs = super().get_queryset().available()
        search = self.request.query_params.get('search', '').strip()
        if search:
            qs = qs.filter(product_search_q(search)).annotate(rank=product_rank(search)).order_by('-rank', 'id')
        moholla_slug = self.request.query_params.get('moholla_slug')
        if moholla_slug:
            qs = qs.filter(shop__moholla__slug=moholla_slug)
        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(
                Q(master_product__category__slug=category) | Q(master_product__category__parent__slug=category)
            )
        return qs


class PromotionViewSet(PublicReadOnlyModelViewSet):
    queryset = Promotion.objects.filter(is_active=True)
    serializer_class = PromotionSerializer

    @action(detail=False, methods=['get'])
    def active(self, request):
        promos = [p for p in self.get_queryset() if p.is_valid()]
        return success_response(PromotionSerializer(promos, many=True).data)


class HeroSliderViewSet(PublicReadOnlyModelViewSet):
    queryset = HeroSlider.objects.filter(is_active=True).order_by('serial')
    serializer_class = HeroSliderSerializer


class SpecialOfferViewSet(PublicReadOnlyModelViewSet):
    queryset = SpecialOffer.objects.filter(is_active=True).order_by('serial')
    serializer_class = SpecialOfferSerializer


class BlogPostViewSet(PublicReadOnlyModelViewSet):
    queryset = BlogPost.objects.filter(is_published=True).order_by('-published_at')
    serializer_class = BlogPostListSerializer
    lookup_field = 'slug'


class FAQViewSet(PublicReadOnlyModelViewSet):
    queryset = FAQ.objects.filter(is_active=True).order_by('serial')
    serializer_class = FAQSerializer


class CouponViewSet(PublicReadOnlyModelViewSet):
    """Only coupons the admin marked public and that are currently valid."""
    serializer_class = CouponSerializer

    def get_queryset(self):
        now = timezone.now()
        return Coupon.objects.filter(
            is_active=True, is_public=True, valid_from__lte=now, valid_to__gte=now,
        )


class StoreSettingsView(PublicAPIView):

    def get(self, request):
        settings = StoreSettings.get_settings()
        return success_response(
            StoreSettingsSerializer(settings, context={'request': request}).data,
        )


class DeliveryEstimateView(PublicAPIView):

    def post(self, request):
        serializer = DeliveryEstimateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = DeliveryService.estimate(**serializer.validated_data)
            return success_response(result)
        except ValueError as exc:
            return error_response(str(exc), code='delivery_error', status_code=400)


class DeliveryEstimateCartView(PublicAPIView):

    def post(self, request):
        serializer = DeliveryEstimateCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            result = DeliveryService.estimate_cart(
                customer_lat=data.get('customer_latitude'),
                customer_lng=data.get('customer_longitude'),
                delivery_distance_km=data.get('delivery_distance_km'),
                shops_payload=[
                    {
                        'shop_id': s['shop_id'],
                        'subtotal': float(s.get('subtotal') or 0),
                        'weight_kg': float(s.get('weight_kg') or 0),
                    }
                    for s in data['shops']
                ],
            )
            return success_response(result)
        except ValueError as exc:
            return error_response(str(exc), code='delivery_error', status_code=400)


class PublicLocationDetectView(PublicAPIView):

    def post(self, request):
        from ..serializers.customer import LocationDetectSerializer
        serializer = LocationDetectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            moholla, distance = DeliveryService.detect_nearest_moholla(
                serializer.validated_data['latitude'],
                serializer.validated_data['longitude'],
            )
            return success_response({
                'moholla_id': moholla.id,
                'moholla_slug': moholla.slug,
                'moholla_name': moholla.name,
                'distance': distance,
            })
        except ValueError as exc:
            return error_response(str(exc), code='location_error', status_code=404)


class SearchView(PublicAPIView):

    def get(self, request):
        q = request.query_params.get('q', '').strip()
        if not q:
            return error_response('Search query required', code='missing_query', status_code=400)
        products = MasterProduct.objects.filter(
            product_search_q(q, prefix='') | Q(sku__icontains=q),
            is_active=True,
        ).distinct()[:20]
        shops = Shop.objects.selling().filter(Q(name__icontains=q) | Q(address__icontains=q))[:10]
        return success_response({
            'products': MasterProductListSerializer(products, many=True).data,
            'shops': ShopListSerializer(shops, many=True).data,
        })


class SearchSuggestView(PublicAPIView):
    """Autocomplete: products (cheapest listing + shop count), shops and categories for `q`.

    Optional `moholla_slug` or `shop` narrows it to the customer's area / chosen shop.
    """

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:60]
        if len(q) < 2:
            return success_response({'products': [], 'shops': [], 'categories': []})
        moholla_slug = request.query_params.get('moholla_slug')
        shop_slug = request.query_params.get('shop')

        listings = ShopProduct.objects.available().filter(product_search_q(q)).select_related('master_product', 'shop')
        shops = Shop.objects.selling().filter(Q(name__icontains=q) | Q(address__icontains=q))
        if shop_slug:
            listings = listings.filter(shop__slug=shop_slug)
            shops = shops.none()
        elif moholla_slug:
            listings = listings.filter(shop__moholla__slug=moholla_slug)
            shops = shops.filter(moholla__slug=moholla_slug)

        # Best match first, then the shortest (most generic) name.
        listings = listings.annotate(rank=product_rank(q), name_len=Length('master_product__name')) \
            .order_by('-rank', 'name_len', 'master_product__name')

        products = {}
        for sp in listings[:200]:
            mp = sp.master_product
            row = products.get(mp.id)
            if row is None:
                if len(products) >= 8:
                    continue
                img = sp.product_image
                if img and img.startswith('/'):
                    img = request.build_absolute_uri(img)
                row = products[mp.id] = {
                    'id': sp.id, 'name': mp.name, 'name_bn': mp.name_bn, 'image': img,
                    'price': sp.final_price, 'shop_name': sp.shop.name if shop_slug else None, 'shop_count': 0,
                }
            row['shop_count'] += 1
            if sp.final_price < row['price']:
                row['price'], row['id'] = sp.final_price, sp.id

        cats = Category.objects.filter(is_active=True).filter(
            Q(name__icontains=q) | Q(slug__icontains=q.replace(' ', '-'))
        ).values('name', 'slug')[:4]
        return success_response({
            'products': [{**p, 'price': str(p['price'])} for p in products.values()],
            'shops': [{'name': s.name, 'slug': s.slug, 'moholla_name': s.moholla.name if s.moholla_id else ''}
                      for s in shops.select_related('moholla')[:4]],
            'categories': list(cats),
        })
