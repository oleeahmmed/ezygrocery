from rest_framework import viewsets, status
from rest_framework.views import APIView
from django.db.models import Count
from django.utils import timezone

from ezygrocery.models import Moholla, Customer, Order, RefundRequest, Notification

from ..exceptions import success_response, error_response
from ..permissions import CUSTOMER_API_PERMISSIONS
from ..serializers.common import CartSerializer, OrderListSerializer, OrderDetailSerializer, NotificationSerializer
from ..serializers.customer import (
    CustomerSerializer, MohollaPinSerializer, LocationDetectSerializer,
    AddToCartSerializer, UpdateCartItemSerializer, CheckoutSerializer, RefundRequestSerializer,
)
from ..services.cart_service import CartService
from ..services.order_service import OrderService
from ..services.delivery_service import DeliveryService


class CartView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def get(self, request):
        cart = CartService.get_or_create_cart(request.user)
        return success_response(CartSerializer(cart).data)

    def delete(self, request):
        CartService.clear_cart(request.user)
        return success_response(message='Cart cleared')


class CartItemCreateView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            CartService.add_item(
                request.user,
                serializer.validated_data['shop_product_id'],
                serializer.validated_data['quantity'],
            )
            cart = CartService.get_or_create_cart(request.user)
            return success_response(CartSerializer(cart).data, message='Added to cart', status_code=status.HTTP_201_CREATED)
        except ValueError as exc:
            return error_response(str(exc), code='cart_error', status_code=400)


class CartItemDetailView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def patch(self, request, pk):
        serializer = UpdateCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            CartService.update_item(request.user, pk, serializer.validated_data['quantity'])
            cart = CartService.get_or_create_cart(request.user)
            return success_response(CartSerializer(cart).data, message='Cart updated')
        except ValueError as exc:
            return error_response(str(exc), code='cart_error', status_code=400)

    def delete(self, request, pk):
        try:
            CartService.remove_item(request.user, pk)
            cart = CartService.get_or_create_cart(request.user)
            return success_response(CartSerializer(cart).data, message='Item removed')
        except ValueError as exc:
            return error_response(str(exc), code='cart_error', status_code=404)


class CartCountView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def get(self, request):
        return success_response(CartService.get_summary(request.user))


class CheckoutView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            orders = OrderService.checkout(request.user, serializer.validated_data)
            return success_response(
                {
                    'orders': OrderListSerializer(orders, many=True).data,
                },
                message=f'{len(orders)} order(s) placed successfully',
                status_code=status.HTTP_201_CREATED,
            )
        except ValueError as exc:
            return error_response(str(exc), code='checkout_error', status_code=400)


class CustomerOrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = CUSTOMER_API_PERMISSIONS
    serializer_class = OrderListSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).select_related('shop').order_by('-created_at')

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return OrderDetailSerializer
        return OrderListSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(OrderDetailSerializer(instance).data)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class CustomerDashboardStatsView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def get(self, request):
        qs = Order.objects.filter(user=request.user)
        counts = qs.values('status').annotate(total=Count('id'))
        by_status = {row['status']: row['total'] for row in counts}
        return success_response({
            'total_orders': qs.count(),
            'pending_orders': by_status.get('pending', 0),
            'processing_orders': by_status.get('processing', 0) + by_status.get('shipped', 0),
            'completed_orders': by_status.get('delivered', 0),
            'cancelled_orders': by_status.get('cancelled', 0),
            'unread_notifications': Notification.objects.filter(
                recipient=request.user, is_read=False,
            ).count(),
        })


class CustomerNotificationListView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def get(self, request):
        notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:50]
        unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return success_response({
            'unread_count': unread,
            'notifications': NotificationSerializer(notifications, many=True).data,
        })


class CustomerNotificationReadView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request, pk):
        notification = Notification.objects.filter(pk=pk, recipient=request.user).first()
        if not notification:
            return error_response('Notification not found', code='not_found', status_code=404)
        notification.mark_as_read()
        return success_response(message='Notification marked as read')


class CustomerNotificationReadAllView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request):
        Notification.objects.filter(recipient=request.user, is_read=False).update(
            is_read=True, read_at=timezone.now(),
        )
        return success_response(message='All notifications marked as read')


class CancelOrderView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request, pk):
        order = Order.objects.filter(pk=pk, user=request.user).first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        try:
            order = OrderService.cancel_order(order, request.user, request.data.get('reason', ''))
            return success_response(OrderDetailSerializer(order).data, message='Order cancelled')
        except ValueError as exc:
            return error_response(str(exc), code='cancel_error', status_code=400)


class MohollaPinView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request):
        serializer = MohollaPinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slug = serializer.validated_data.get('moholla_slug')
        if not slug:
            customer, _ = Customer.objects.get_or_create(user=request.user, defaults={'phone': ''})
            customer.default_moholla = None
            customer.save(update_fields=['default_moholla'])
            return success_response(message='Default moholla cleared')

        moholla = Moholla.objects.filter(slug=slug, is_active=True).first()
        if not moholla:
            return error_response('Moholla not found', code='not_found', status_code=404)

        customer, _ = Customer.objects.get_or_create(user=request.user, defaults={'phone': ''})
        customer.default_moholla = moholla
        customer.save(update_fields=['default_moholla'])
        return success_response({'moholla_slug': moholla.slug, 'moholla_name': moholla.name})


class LocationDetectView(APIView):
    permission_classes = CUSTOMER_API_PERMISSIONS

    def post(self, request):
        serializer = LocationDetectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            moholla, distance = DeliveryService.detect_nearest_moholla(
                serializer.validated_data['latitude'],
                serializer.validated_data['longitude'],
            )
            customer, _ = Customer.objects.get_or_create(user=request.user, defaults={'phone': ''})
            customer.default_moholla = moholla
            customer.latitude = serializer.validated_data['latitude']
            customer.longitude = serializer.validated_data['longitude']
            customer.save(update_fields=['default_moholla', 'latitude', 'longitude'])
            return success_response({
                'moholla_slug': moholla.slug,
                'moholla_name': moholla.name,
                'distance': distance,
            })
        except ValueError as exc:
            return error_response(str(exc), code='location_error', status_code=404)


class RefundRequestViewSet(viewsets.ModelViewSet):
    permission_classes = CUSTOMER_API_PERMISSIONS
    serializer_class = RefundRequestSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        return RefundRequest.objects.filter(requested_by=self.request.user).select_related('order')

    def perform_create(self, serializer):
        order = serializer.validated_data['order']
        if order.user != self.request.user:
            raise ValueError('Invalid order')
        serializer.save(requested_by=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            self.perform_create(serializer)
            return success_response(serializer.data, message='Refund request submitted', status_code=status.HTTP_201_CREATED)
        except ValueError as exc:
            return error_response(str(exc), code='refund_error', status_code=400)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)
