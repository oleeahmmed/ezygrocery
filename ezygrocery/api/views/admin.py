from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.contrib.auth import get_user_model
from django.db.models import Sum, Count
from django.utils import timezone

from ezygrocery.models import Shop, Order, Rider, DistanceSlab, StoreSettings

from ..exceptions import success_response, error_response
from ..permissions import IsSuperAdmin
from ..serializers.admin import AdminUserSerializer, AdminShopSerializer, AssignRiderSerializer, AdminAnalyticsSerializer
from ..serializers.common import (
    OrderListSerializer, OrderDetailSerializer, DistanceSlabSerializer,
    StoreSettingsSerializer, AdminStoreSettingsSerializer,
)
from ..services.order_service import OrderService

User = get_user_model()


class AdminUserViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = AdminUserSerializer
    http_method_names = ['get', 'patch', 'head', 'options']
    search_fields = ['email', 'first_name', 'last_name', 'phone']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(serializer.data, message='User updated')


class AdminShopViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    queryset = Shop.objects.select_related('owner', 'moholla').order_by('-created_at')
    serializer_class = AdminShopSerializer
    http_method_names = ['get', 'patch', 'head', 'options']
    search_fields = ['name', 'address']
    filterset_fields = ['is_active', 'is_verified', 'moholla']

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(serializer.data, message='Shop updated')


class AdminOrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    queryset = Order.objects.select_related('shop', 'user', 'rider').order_by('-created_at')
    filterset_fields = ['status', 'shop']
    search_fields = ['order_number', 'full_name', 'phone']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return OrderDetailSerializer
        return OrderListSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        return success_response(OrderDetailSerializer(instance).data)


class AdminAssignRiderView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        order = Order.objects.filter(pk=pk).first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        serializer = AssignRiderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rider = Rider.objects.filter(pk=serializer.validated_data['rider_id'], is_active=True).first()
        if not rider:
            return error_response('Rider not found', code='not_found', status_code=404)
        try:
            order = OrderService.assign_rider(order, rider, by='admin')
        except ValueError as exc:
            return error_response(str(exc), code='invalid', status_code=400)
        return success_response(OrderDetailSerializer(order).data, message='Rider assigned')


class AdminDistanceSlabViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    queryset = DistanceSlab.objects.all().order_by('serial', 'min_distance')
    serializer_class = DistanceSlabSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        return success_response(DistanceSlabSerializer(queryset, many=True).data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slab = serializer.save()
        return success_response(DistanceSlabSerializer(slab).data, status_code=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        slab = serializer.save()
        return success_response(DistanceSlabSerializer(slab).data, message='Slab updated')

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = False
        instance.save(update_fields=['is_active'])
        return success_response(message='Slab deactivated')


class AdminStoreSettingsView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        settings = StoreSettings.get_settings()
        return success_response(
            StoreSettingsSerializer(settings, context={'request': request}).data,
        )

    def patch(self, request):
        settings = StoreSettings.get_settings()
        serializer = AdminStoreSettingsSerializer(settings, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            StoreSettingsSerializer(settings, context={'request': request}).data,
            message='Settings updated',
        )


class AdminAnalyticsView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        data = {
            'total_orders': Order.objects.count(),
            'total_users': User.objects.count(),
            'total_shops': Shop.objects.filter(is_active=True).count(),
            'total_riders': Rider.objects.filter(is_active=True).count(),
            'pending_orders': Order.objects.filter(status='pending').count(),
            'delivered_orders': Order.objects.filter(status='delivered').count(),
            'total_revenue': Order.objects.filter(status='delivered').aggregate(
                total=Sum('total_amount')
            )['total'] or 0,
        }
        return success_response(AdminAnalyticsSerializer(data).data)


class AdminRiderListView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        from ..serializers.rider import RiderProfileSerializer
        include_inactive = request.query_params.get('all', '1') not in ('0', 'false', 'no')
        qs = Rider.objects.select_related('user')
        if not include_inactive:
            qs = qs.filter(is_active=True)
        riders = qs.order_by('-is_active', '-total_deliveries')
        return success_response(RiderProfileSerializer(riders, many=True).data)


class AdminRiderUpdateView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def patch(self, request, pk):
        from ..serializers.rider import RiderProfileSerializer
        rider = Rider.objects.filter(pk=pk).select_related('user').first()
        if not rider:
            return error_response('Rider not found', code='not_found', status_code=404)
        is_active = request.data.get('is_active')
        if is_active is not None:
            rider.is_active = bool(is_active)
            rider.save(update_fields=['is_active'])
        return success_response(RiderProfileSerializer(rider).data, message='Rider updated')
