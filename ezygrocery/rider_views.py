"""
Rider web app (template pages). Mirrors the rider REST API; all status moves go
through OrderService so the same rules apply everywhere.
"""
from functools import wraps

from django.contrib import messages
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .api.services.order_service import OrderService
from .models import Order, Rider, RiderEarning


def rider_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"/login/?next={request.path}")
        rider = Rider.objects.filter(user=request.user, is_active=True).first()
        if not rider:
            messages.error(request, 'রাইডার একাউন্ট প্রয়োজন')
            return redirect('frontend:home')
        request.rider = rider
        request.rider_available = rider.open_orders().count()
        return view_func(request, *args, **kwargs)
    return wrapper


@rider_required
def rider_home(request):
    rider = request.rider
    today = timezone.localdate()
    delivered_today = Order.objects.filter(rider=rider, status='delivered', updated_at__date=today)
    context = {
        'active_orders': Order.objects.filter(rider=rider, status__in=['processing', 'shipped'])
                         .select_related('shop', 'moholla').order_by('created_at'),
        'available_orders': rider.open_orders().select_related('shop', 'moholla').order_by('created_at')[:20],
        'today_deliveries': delivered_today.count(),
        'cod_today': delivered_today.filter(payment_method='cod').aggregate(t=Sum('total_amount'))['t'] or 0,
        'today_earnings': RiderEarning.objects.filter(rider=rider, date=today).aggregate(t=Sum('total'))['t'] or 0,
    }
    return render(request, 'rider/home.html', context)


def _rider_order(rider, pk):
    """An order this rider may see: assigned to them, or open in their areas."""
    order = (Order.objects.filter(pk=pk, rider=rider) | rider.open_orders().filter(pk=pk)).first()
    if not order:
        from django.http import Http404
        raise Http404('Order not found')
    return order


@rider_required
def rider_order_detail(request, pk):
    order = _rider_order(request.rider, pk)
    context = {
        'order': order,
        'items': order.items.select_related('shop_product__master_product'),
        'is_mine': order.rider_id == request.rider.id,
    }
    return render(request, 'rider/order_detail.html', context)


@require_POST
@rider_required
def rider_accept_order(request, pk):
    if not request.rider.open_orders().filter(pk=pk).exists():
        return JsonResponse({'success': False, 'error': 'অর্ডারটি আর পাওয়া যাচ্ছে না'}, status=404)
    try:
        OrderService.assign_rider_by_id(pk, request.rider, by='rider')
    except ValueError as exc:
        return JsonResponse({'success': False, 'error': str(exc)}, status=400)
    return JsonResponse({'success': True, 'message': 'অর্ডার গ্রহণ করা হয়েছে'})


@require_POST
@rider_required
def rider_update_status(request, pk):
    order = get_object_or_404(Order, pk=pk, rider=request.rider)
    try:
        OrderService.change_status(order, request.POST.get('status', ''), by='rider')
    except ValueError as exc:
        return JsonResponse({'success': False, 'error': str(exc)}, status=400)
    return JsonResponse({'success': True, 'message': 'স্ট্যাটাস আপডেট হয়েছে'})


@rider_required
def rider_history(request):
    orders = Order.objects.filter(rider=request.rider, status='delivered').select_related('shop').order_by('-updated_at')[:50]
    return render(request, 'rider/history.html', {'orders': orders})


@rider_required
def rider_earnings(request):
    rider = request.rider
    today = timezone.localdate()
    earnings = RiderEarning.objects.filter(rider=rider).select_related('order').order_by('-date', '-id')
    context = {
        'earnings': earnings[:50],
        'today_total': earnings.filter(date=today).aggregate(t=Sum('total'))['t'] or 0,
        'month_total': earnings.filter(date__year=today.year, date__month=today.month).aggregate(t=Sum('total'))['t'] or 0,
        'all_total': earnings.aggregate(t=Sum('total'))['t'] or 0,
    }
    return render(request, 'rider/earnings.html', context)
