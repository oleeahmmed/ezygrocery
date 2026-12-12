from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum, Q
from django.utils import timezone

from ezygrocery.models import Rider, Order, RiderEarning, RiderCashDeposit, Notification

from ..exceptions import success_response, error_response
from ..permissions import IsRider, IsRiderAccount
from ..serializers.common import OrderListSerializer, OrderDetailSerializer, NotificationSerializer
from ..serializers.rider import (
    RiderProfileSerializer, RiderOrderStatusSerializer,
    RiderEarningSerializer, RiderCashDepositSerializer, RiderCashDepositCreateSerializer,
)
from ..services.order_service import OrderService


class RiderProfileView(APIView):
    permission_classes = [IsAuthenticated, IsRiderAccount]

    def get(self, request):
        rider = request.user.rider_profile
        return success_response(RiderProfileSerializer(rider).data)


class RiderDashboardOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request):
        rider = request.user.rider_profile
        today = timezone.localdate()
        active = Order.objects.filter(rider=rider, status__in=['processing', 'shipped']).count()
        available = rider.open_orders().count()
        today_delivered = Order.objects.filter(
            rider=rider, status='delivered', updated_at__date=today,
        ).count()
        today_earnings = RiderEarning.objects.filter(
            rider=rider, date=today,
        ).aggregate(total=Sum('total'))['total'] or 0
        month_earnings = RiderEarning.objects.filter(
            rider=rider, date__year=today.year, date__month=today.month,
        ).aggregate(total=Sum('total'))['total'] or 0
        unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
        cod_today = Order.objects.filter(
            rider=rider,
            status='delivered',
            payment_method='cod',
            updated_at__date=today,
        ).aggregate(total=Sum('total_amount'))['total'] or 0
        return success_response({
            'active_deliveries': active,
            'available_orders': available,
            'today_deliveries': today_delivered,
            'today_earnings': today_earnings,
            'month_earnings': month_earnings,
            'unread_notifications': unread,
            'cod_collected_today': cod_today,
            'total_deliveries': rider.total_deliveries,
            'rating': rider.rating,
        })


class RiderOrderDetailView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request, pk):
        rider = request.user.rider_profile
        order = (
            Order.objects.filter(pk=pk, rider=rider) | rider.open_orders().filter(pk=pk)
        ).select_related('shop').prefetch_related('items').first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        return success_response(OrderDetailSerializer(order).data)


class RiderDeliveryHistoryView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request):
        rider = request.user.rider_profile
        orders = Order.objects.filter(
            rider=rider, status='delivered',
        ).select_related('shop').order_by('-updated_at')[:50]
        return success_response(OrderListSerializer(orders, many=True).data)


class RiderAvailableOrdersView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request):
        rider = request.user.rider_profile
        assigned = Order.objects.filter(rider=rider, status__in=['processing', 'shipped']).select_related('shop')
        available = rider.open_orders().select_related('shop')[:20]
        return success_response({
            'assigned': OrderListSerializer(assigned, many=True).data,
            'available': OrderListSerializer(available, many=True).data,
        })


class RiderAcceptOrderView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def post(self, request, pk):
        rider = request.user.rider_profile
        if not rider.open_orders().filter(pk=pk).exists():
            return error_response('Order not available', code='not_available', status_code=404)
        try:
            # M7: locks the order row so two riders can't both accept it.
            order = OrderService.assign_rider_by_id(pk, rider, by='rider')
        except ValueError as exc:
            return error_response(str(exc), code='invalid', status_code=400)
        return success_response(OrderDetailSerializer(order).data, message='Order accepted')


class RiderOrderStatusView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def patch(self, request, pk):
        rider = request.user.rider_profile
        order = Order.objects.filter(pk=pk, rider=rider).first()
        if not order:
            return error_response('Order not found', code='not_found', status_code=404)
        serializer = RiderOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = OrderService.change_status(order, serializer.validated_data['status'], by='rider')
        except ValueError as exc:
            return error_response(str(exc), code='invalid_status', status_code=400)
        return success_response(OrderDetailSerializer(order).data, message='Order status updated')


class RiderEarningListView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request):
        rider = request.user.rider_profile
        earnings = RiderEarning.objects.filter(rider=rider).select_related('order').order_by('-date')
        return success_response(RiderEarningSerializer(earnings, many=True).data)


class RiderNotificationListView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request):
        notifications = Notification.objects.filter(
            recipient=request.user,
        ).order_by('-created_at')[:50]
        unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return success_response({
            'unread_count': unread,
            'notifications': NotificationSerializer(notifications, many=True).data,
        })


class RiderNotificationReadView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def post(self, request, pk):
        notification = Notification.objects.filter(pk=pk, recipient=request.user).first()
        if not notification:
            return error_response('Notification not found', code='not_found', status_code=404)
        notification.mark_as_read()
        return success_response(message='Notification marked as read')


class RiderDepositListView(APIView):
    permission_classes = [IsAuthenticated, IsRider]

    def get(self, request):
        rider = request.user.rider_profile
        deposits = RiderCashDeposit.objects.filter(rider=rider).order_by('-date')
        return success_response(RiderCashDepositSerializer(deposits, many=True).data)

    def post(self, request):
        rider = request.user.rider_profile
        serializer = RiderCashDepositCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        discrepancy = data['total_collected'] - data['deposited_amount']
        deposit = RiderCashDeposit.objects.create(
            rider=rider,
            deposited_at=timezone.now(),
            discrepancy=discrepancy,
            **data,
        )
        return success_response(
            RiderCashDepositSerializer(deposit).data,
            message='Deposit recorded',
            status_code=status.HTTP_201_CREATED,
        )
