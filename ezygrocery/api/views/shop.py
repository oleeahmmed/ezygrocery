from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.db.models import Sum, Count, Q, F
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal

from ezygrocery.models import Shop, ShopProduct, Order, Notification, MasterProduct, OrderItem, Rider, order_link

from ..exceptions import success_response, error_response
from ..permissions import IsShopOwner
from ..mixins import ShopContextMixin
from ..serializers.common import (
    ShopListSerializer, ShopDetailSerializer, ShopProductSerializer,
    OrderListSerializer, OrderDetailSerializer, NotificationSerializer,
)
from ..serializers.shop import (
    ShopProductCreateUpdateSerializer, ShopOrderStatusSerializer, ShopOrderDeliverySerializer,
    ShopOwnerUpdateSerializer, ShopAssignRiderSerializer, ShopRiderListSerializer,
)
from ..services.order_service import OrderService
from ezygrocery.utils import get_available_riders


def _filter_shop_products(queryset, request):
    q = request.query_params.get('q')
    if q:
        queryset = queryset.filter(
            Q(master_product__name__icontains=q)
            | Q(master_product__sku__icontains=q)
            | Q(master_product__brand__icontains=q)
        )
    category = request.query_params.get('category')
    if category:
        queryset = queryset.filter(master_product__category__slug=category)
    stock = request.query_params.get('stock')
    if stock == 'low':
        queryset = queryset.filter(stock__lte=F('low_stock_alert'), stock__gt=0)
    elif stock == 'out':
        queryset = queryset.filter(stock=0)
    return queryset


class ShopOwnerShopListView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shops = self.get_owner_shops()
        return success_response(ShopListSerializer(shops, many=True).data)


class ShopOwnerShopDetailView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_shop_or_404(self, pk):
        return self.get_owner_shops().filter(pk=pk).first()

    def get(self, request, pk):
        shop = self.get_shop_or_404(pk)
        if not shop:
            return error_response('Shop not found', code='not_found', status_code=404)
        return success_response(ShopDetailSerializer(shop).data)

    def patch(self, request, pk):
        shop = self.get_shop_or_404(pk)
        if not shop:
            return error_response('Shop not found', code='not_found', status_code=404)
        serializer = ShopOwnerUpdateSerializer(shop, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        shop = serializer.save()
        return success_response(ShopDetailSerializer(shop).data, message='Shop updated')


class ShopProductViewSet(ShopContextMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get_shop(self):
        shop = self.get_active_shop()
        if not shop:
            return None
        return shop

    def get_queryset(self):
        shop = self.get_shop()
        if not shop:
            return ShopProduct.objects.none()
        qs = ShopProduct.objects.filter(shop=shop).select_related(
            'master_product', 'master_product__category',
        )
        return _filter_shop_products(qs, self.request)

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return ShopProductCreateUpdateSerializer
        return ShopProductSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['shop'] = self.get_shop()  # for duplicate-product validation
        return context

    def list(self, request, *args, **kwargs):
        if not self.get_shop():
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = ShopProductSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def create(self, request, *args, **kwargs):
        shop = self.get_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.save(shop=shop)
        return success_response(ShopProductSerializer(product).data, message='Product created', status_code=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(ShopProductSerializer(instance).data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        return success_response(ShopProductSerializer(product).data, message='Product updated')

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = False
        instance.save(update_fields=['is_active'])
        return success_response(message='Product deactivated')


class ShopProductStatsView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        active = shop.shop_products.filter(is_active=True)
        stock_profit = sum(
            float(p.profit_margin) * p.stock
            for p in active.select_related('master_product').iterator(chunk_size=500)
        )
        margins = [float(p.profit_percentage) for p in active[:500]]
        avg_margin = round(sum(margins) / len(margins), 1) if margins else 0
        return success_response({
            'total_products': active.count(),
            'low_stock_count': active.filter(stock__lte=F('low_stock_alert'), stock__gt=0).count(),
            'out_of_stock_count': active.filter(stock=0).count(),
            'featured_count': active.filter(is_featured=True).count(),
            'stock_profit_potential': round(stock_profit, 2),
            'avg_profit_margin_pct': avg_margin,
        })


class ShopOrderViewSet(ShopContextMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, IsShopOwner]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        shop = self.get_active_shop()
        if not shop:
            return Order.objects.none()
        qs = Order.objects.filter(shop=shop).select_related('user').order_by('-created_at')
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        q = self.request.query_params.get('q')
        if q:
            qs = qs.filter(
                Q(order_number__icontains=q) | Q(full_name__icontains=q) | Q(phone__icontains=q)
            )
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return OrderDetailSerializer
        return OrderListSerializer

    def list(self, request, *args, **kwargs):
        if not self.get_active_shop():
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(OrderDetailSerializer(instance).data)


class ShopOrderStatusCountsView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        orders = shop.orders
        return success_response({
            'all': orders.count(),
            'pending': orders.filter(status='pending').count(),
            'processing': orders.filter(status='processing').count(),
            'shipped': orders.filter(status='shipped').count(),
            'delivered': orders.filter(status='delivered').count(),
            'cancelled': orders.filter(status='cancelled').count(),
        })


class ShopOrderStatusView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def patch(self, request, pk):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        order = Order.objects.filter(pk=pk, shop=shop).first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        serializer = ShopOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data['status']
        try:
            # Customer notification is sent by the Order post_save signal.
            order = OrderService.change_status(
                order, new_status, by='shop',
                reason=serializer.validated_data.get('cancellation_reason', ''),
            )
        except ValueError as exc:
            return error_response(str(exc), code='invalid_status', status_code=400)
        if new_status == 'processing' and not order.rider_id:
            for rider in Rider.objects.serving(shop.moholla_id).select_related('user')[:20]:
                Notification.objects.create(
                    recipient=rider.user,
                    notification_type='new_order',
                    title=f'Ready for pickup #{order.order_number}',
                    message=f'Order from {shop.name} is ready for delivery.',
                    order=order,
                    shop=shop,
                    link_url=order_link(order, 'rider'),
                )
        return success_response(OrderDetailSerializer(order).data, message='Order status updated')


class ShopOrderDeliveryView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def patch(self, request, pk):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        order = Order.objects.filter(pk=pk, shop=shop).first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        serializer = ShopOrderDeliverySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = OrderService.update_order_delivery_weight(
                order, serializer.validated_data['total_weight_kg'],
            )
        except ValueError as exc:
            return error_response(str(exc), code='invalid', status_code=400)
        return success_response(OrderDetailSerializer(order).data, message='Delivery charge updated')


class ShopRiderListView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        riders = get_available_riders().select_related('user')
        data = [
            {
                'id': r.id,
                'name': r.user.get_full_name() or r.user.email,
                'phone': r.phone,
                'rating': r.rating,
                'total_deliveries': r.total_deliveries,
            }
            for r in riders
        ]
        return success_response(ShopRiderListSerializer(instance=data, many=True).data)


class ShopAssignRiderView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def post(self, request, pk):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        order = Order.objects.filter(pk=pk, shop=shop).first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        serializer = ShopAssignRiderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rider = Rider.objects.filter(
            pk=serializer.validated_data['rider_id'], is_active=True,
        ).first()
        if not rider:
            return error_response('Rider not found', code='not_found', status_code=404)
        try:
            with transaction.atomic():
                order = Order.objects.select_for_update().get(pk=order.pk)
                order = OrderService.assign_rider(order, rider, by='shop')
        except ValueError as exc:
            return error_response(str(exc), code='invalid', status_code=400)
        return success_response(OrderDetailSerializer(order).data, message='Rider assigned')


class ShopNotificationListView(APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop_id = request.headers.get('X-Shop-Id') or request.query_params.get('shop_id')
        qs = Notification.objects.filter(recipient=request.user)
        if shop_id and str(shop_id).isdigit():
            qs = qs.filter(Q(shop_id=shop_id) | Q(shop__isnull=True))
        unread_filter = request.query_params.get('unread')
        if unread_filter in ('1', 'true', 'yes'):
            qs = qs.filter(is_read=False)
        notifications = qs.order_by('-created_at')[:50]
        unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return success_response({
            'unread_count': unread,
            'notifications': NotificationSerializer(notifications, many=True).data,
        })


class ShopNotificationReadView(APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def post(self, request, pk):
        notification = Notification.objects.filter(pk=pk, recipient=request.user).first()
        if not notification:
            return error_response('Notification not found', code='not_found', status_code=404)
        notification.mark_as_read()
        return success_response(message='Notification marked as read')


class ShopNotificationReadAllView(APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def post(self, request):
        Notification.objects.filter(recipient=request.user, is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        return success_response(message='All notifications marked as read')


class ShopDailyReportView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        data = {
            'today_orders': shop.orders.filter(created_at__date=today).count(),
            'today_sales': shop.orders.filter(created_at__date=today, status='delivered').aggregate(
                total=Sum('total_amount')
            )['total'] or 0,
            'week_orders': shop.orders.filter(created_at__date__gte=week_ago).count(),
            'week_sales': shop.orders.filter(created_at__date__gte=week_ago, status='delivered').aggregate(
                total=Sum('total_amount')
            )['total'] or 0,
            'pending_orders': shop.orders.filter(status='pending').count(),
            'low_stock_products': shop.shop_products.filter(is_active=True, stock__lte=F('low_stock_alert')).count(),
        }
        return success_response(data)


class ShopOverviewReportView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        month_ago = today - timedelta(days=30)
        orders = shop.orders

        recent_orders = OrderListSerializer(
            orders.select_related('shop').order_by('-created_at')[:8], many=True,
        ).data

        low_stock = ShopProductSerializer(
            shop.shop_products.filter(
                is_active=True, stock__lte=F('low_stock_alert'),
            ).select_related('master_product')[:5],
            many=True,
        ).data

        top_selling = ShopProduct.objects.filter(
            shop=shop,
            is_active=True,
            orderitem__order__created_at__date__gte=month_ago,
            orderitem__order__status='delivered',
        ).annotate(
            total_sold=Sum('orderitem__quantity'),
        ).order_by('-total_sold')[:5]

        top_products = [
            {
                'id': p.id,
                'product_name': p.master_product.name,
                'product_image': p.product_image,
                'total_sold': p.total_sold or 0,
                'selling_price': p.selling_price,
            }
            for p in top_selling
        ]

        repeat_customers = (
            orders.exclude(user__isnull=True)
            .values('user_id', 'full_name', 'phone')
            .annotate(order_count=Count('id'))
            .filter(order_count__gt=1)
            .order_by('-order_count')[:10]
        )

        return success_response({
            'total_orders': orders.count(),
            'total_products': shop.shop_products.filter(is_active=True).count(),
            'total_sales': orders.filter(status='delivered').aggregate(t=Sum('total_amount'))['t'] or Decimal('0'),
            'today_orders': orders.filter(created_at__date=today).count(),
            'today_sales': orders.filter(created_at__date=today, status='delivered').aggregate(
                t=Sum('total_amount'),
            )['t'] or 0,
            'week_orders': orders.filter(created_at__date__gte=week_ago).count(),
            'week_sales': orders.filter(created_at__date__gte=week_ago, status='delivered').aggregate(
                t=Sum('total_amount'),
            )['t'] or 0,
            'status_counts': {
                'pending': orders.filter(status='pending').count(),
                'processing': orders.filter(status='processing').count(),
                'shipped': orders.filter(status='shipped').count(),
                'delivered': orders.filter(status='delivered').count(),
                'cancelled': orders.filter(status='cancelled').count(),
            },
            'pending_orders': orders.filter(status='pending').count(),
            'low_stock_products': shop.shop_products.filter(
                is_active=True, stock__lte=F('low_stock_alert'),
            ).count(),
            'recent_orders': recent_orders,
            'low_stock_items': low_stock,
            'top_products': top_products,
            'repeat_customers': list(repeat_customers),
            'shop_slug': shop.slug,
            'shop_name': shop.name,
        })
