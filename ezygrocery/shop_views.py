"""
Shop Owner Dashboard Views
"""
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db.models import Sum, Count, Q, F
from django.utils import timezone
from datetime import timedelta
from functools import wraps
from decimal import Decimal

from .models import Shop, Order, ShopProduct, MasterProduct, OrderItem, Customer


# ==================== DECORATOR ====================

def shop_owner_required(view_func):
    """Decorator to check if user owns a shop"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'অনুগ্রহ করে লগইন করুন')
            return redirect('frontend:login')
        
        owner_shops = list(Shop.objects.filter(owner=request.user, is_active=True))
        if not owner_shops:
            messages.error(request, 'আপনার কোনো দোকান নেই')
            return redirect('frontend:home')

        # M9: owners with several shops pick one (?shop=<id>), remembered in the session.
        by_id = {s.id: s for s in owner_shops}
        requested = request.GET.get('shop')
        if requested and requested.isdigit() and int(requested) in by_id:
            request.session['active_shop_id'] = int(requested)
        shop = by_id.get(request.session.get('active_shop_id')) or owner_shops[0]
        request.session['active_shop_id'] = shop.id

        # Add shop to request for easy access
        request.shop = shop
        request.owner_shops = owner_shops
        request.shop_pending = shop.orders.filter(status='pending').count()
        return view_func(request, *args, **kwargs)
    
    return wrapper


# ==================== DASHBOARD OVERVIEW ====================

@login_required
@shop_owner_required
def shop_dashboard(request):
    """Shop Owner Dashboard - Overview"""
    shop = request.shop
    
    # Date ranges
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # Total metrics
    total_orders = shop.orders.count()
    total_products = shop.shop_products.filter(is_active=True).count()
    total_sales = shop.orders.filter(status='delivered').aggregate(
        total=Sum('total_amount')
    )['total'] or Decimal('0.00')
    
    # Today's metrics
    today_orders = shop.orders.filter(created_at__date=today).count()
    today_sales = shop.orders.filter(
        created_at__date=today,
        status='delivered'
    ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    
    # This week's metrics
    week_orders = shop.orders.filter(created_at__date__gte=week_ago).count()
    week_sales = shop.orders.filter(
        created_at__date__gte=week_ago,
        status='delivered'
    ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    
    # Order status counts
    pending_orders = shop.orders.filter(status='pending').count()
    processing_orders = shop.orders.filter(status='processing').count()
    delivered_orders = shop.orders.filter(status='delivered').count()
    cancelled_orders = shop.orders.filter(status='cancelled').count()
    
    # Recent orders (last 10)
    recent_orders = shop.orders.select_related('user').order_by('-created_at')[:10]
    
    # Low stock products (stock <= low_stock_alert)
    low_stock_products = shop.shop_products.filter(
        is_active=True,
        stock__lte=F('low_stock_alert')
    ).select_related('master_product')[:10]
    
    # Top selling products (this month)
    top_products = ShopProduct.objects.filter(
        shop=shop,
        is_active=True,
        orderitem__order__created_at__gte=month_ago,
        orderitem__order__status='delivered'
    ).annotate(
        total_sold=Sum('orderitem__quantity')
    ).order_by('-total_sold')[:5]
    
    context = {
        'shop': shop,
        'total_orders': total_orders,
        'total_products': total_products,
        'total_sales': total_sales,
        'today_orders': today_orders,
        'today_sales': today_sales,
        'week_orders': week_orders,
        'week_sales': week_sales,
        'pending_orders': pending_orders,
        'processing_orders': processing_orders,
        'delivered_orders': delivered_orders,
        'cancelled_orders': cancelled_orders,
        'recent_orders': recent_orders,
        'low_stock_products': low_stock_products,
        'top_products': top_products,
    }
    
    return render(request, 'shop_dashboard/overview.html', context)


# ==================== ORDER MANAGEMENT ====================

@login_required
@shop_owner_required
def shop_orders(request):
    """Shop Orders List"""
    shop = request.shop
    
    # Get filter parameters
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '')
    
    # Base queryset
    orders = shop.orders.select_related('user').order_by('-created_at')
    
    # Apply filters
    if status_filter != 'all':
        orders = orders.filter(status=status_filter)
    
    if search_query:
        orders = orders.filter(
            Q(order_number__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(phone__icontains=search_query)
        )
    
    # Status counts for tabs
    status_counts = {
        'all': shop.orders.count(),
        'pending': shop.orders.filter(status='pending').count(),
        'processing': shop.orders.filter(status='processing').count(),
        'shipped': shop.orders.filter(status='shipped').count(),
        'delivered': shop.orders.filter(status='delivered').count(),
        'cancelled': shop.orders.filter(status='cancelled').count(),
    }
    
    orders = Paginator(orders, 30).get_page(request.GET.get('page'))
    context = {
        'shop': shop,
        'orders': orders,
        'status_filter': status_filter,
        'search_query': search_query,
        'status_counts': status_counts,
    }
    
    return render(request, 'shop_dashboard/orders.html', context)


@login_required
@shop_owner_required
def shop_order_detail(request, order_id):
    """Shop Order Detail"""
    shop = request.shop
    order = get_object_or_404(Order, id=order_id, shop=shop)
    
    # Get order items
    order_items = order.items.select_related(
        'shop_product',
        'shop_product__master_product'
    ).all()
    
    context = {
        'shop': shop,
        'order': order,
        'order_items': order_items,
    }
    
    return render(request, 'shop_dashboard/order_detail.html', context)


@login_required
@shop_owner_required
def update_order_status(request, order_id):
    """Update Order Status - AJAX"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid method'}, status=405)
    
    shop = request.shop
    order = get_object_or_404(Order, id=order_id, shop=shop)
    
    new_status = request.POST.get('status')
    cancellation_reason = request.POST.get('cancellation_reason', '')
    
    from ezygrocery.api.services.order_service import OrderService
    try:
        OrderService.change_status(order, new_status, by='shop', reason=cancellation_reason)
    except ValueError as exc:
        return JsonResponse({'success': False, 'error': str(exc)}, status=400)
    
    return JsonResponse({
        'success': True,
        'message': 'অর্ডার স্ট্যাটাস আপডেট হয়েছে',
        'new_status': new_status
    })


# ==================== PRODUCT MANAGEMENT ====================

@login_required
@shop_owner_required
def shop_products(request):
    """Shop Products List"""
    shop = request.shop
    
    # Get filter parameters
    search_query = request.GET.get('q', '')
    stock_filter = request.GET.get('stock', 'all')
    
    # Base queryset
    products = shop.shop_products.select_related(
        'master_product',
        'master_product__category'
    ).order_by('-created_at')
    
    # Apply filters
    if search_query:
        products = products.filter(
            Q(master_product__name__icontains=search_query) |
            Q(master_product__sku__icontains=search_query)
        )
    
    if stock_filter == 'low':
        products = products.filter(stock__lte=F('low_stock_alert'))
    elif stock_filter == 'out':
        products = products.filter(stock=0)
    
    # Stats
    total_products = shop.shop_products.filter(is_active=True).count()
    low_stock_count = shop.shop_products.filter(
        is_active=True,
        stock__lte=F('low_stock_alert')
    ).count()
    out_of_stock_count = shop.shop_products.filter(
        is_active=True,
        stock=0
    ).count()
    
    products = Paginator(products, 40).get_page(request.GET.get('page'))
    context = {
        'shop': shop,
        'products': products,
        'search_query': search_query,
        'stock_filter': stock_filter,
        'total_products': total_products,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
    }
    
    return render(request, 'shop_dashboard/products.html', context)


@login_required
@shop_owner_required
def shop_edit_product(request, product_id):
    """Edit Shop Product"""
    shop = request.shop
    product = get_object_or_404(ShopProduct, id=product_id, shop=shop)
    
    if request.method == 'POST':
        # Update product
        product.selling_price = request.POST.get('selling_price')
        product.discount_price = request.POST.get('discount_price') or None
        product.stock = request.POST.get('stock')
        product.low_stock_alert = request.POST.get('low_stock_alert', 10)
        product.is_featured = request.POST.get('is_featured') == 'on'
        product.is_active = request.POST.get('is_active') == 'on'
        product.notes = request.POST.get('notes', '')
        
        product.save()
        
        messages.success(request, 'পণ্য আপডেট হয়েছে')
        return redirect('shop:products')
    
    context = {
        'shop': shop,
        'product': product,
    }
    
    return render(request, 'shop_dashboard/edit_product.html', context)


# ==================== SHOP PROFILE ====================

@login_required
@shop_owner_required
def shop_profile(request):
    """Shop Profile Edit"""
    shop = request.shop
    
    if request.method == 'POST':
        # Update shop details
        shop.name = request.POST.get('name')
        shop.description = request.POST.get('description', '')
        shop.address = request.POST.get('address')
        shop.phone = request.POST.get('phone')
        shop.email = request.POST.get('email', '')
        shop.opening_hours = request.POST.get('opening_hours', '')
        shop.business_type = request.POST.get('business_type', '')
        
        # Handle file uploads
        if 'logo' in request.FILES:
            shop.logo = request.FILES['logo']
        if 'banner' in request.FILES:
            shop.banner = request.FILES['banner']
        
        # Location
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')
        if latitude and longitude:
            shop.latitude = Decimal(latitude)
            shop.longitude = Decimal(longitude)
        
        shop.save()
        
        messages.success(request, 'দোকানের তথ্য আপডেট হয়েছে')
        return redirect('shop:profile')
    
    context = {
        'shop': shop,
    }
    
    return render(request, 'shop_dashboard/profile.html', context)



# ==================== NOTIFICATION VIEWS ====================

@login_required
def get_notifications_api(request):
    """Get unread notifications for current user"""
    from .models import Notification
    
    notifications = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).select_related('order', 'shop')[:10]
    
    data = []
    for notif in notifications:
        data.append({
            'id': notif.id,
            'type': notif.notification_type,
            'title': notif.title,
            'message': notif.message,
            'link': notif.link_url,
            'created_at': notif.created_at.strftime('%H:%M'),
            'order_number': notif.order.order_number if notif.order else None,
        })
    
    return JsonResponse({
        'success': True,
        'count': notifications.count(),
        'notifications': data
    })


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    """Mark notification as read"""
    from .models import Notification
    
    try:
        notification = Notification.objects.get(
            id=notification_id,
            recipient=request.user
        )
        notification.mark_as_read()
        
        return JsonResponse({
            'success': True,
            'message': 'Notification marked as read'
        })
    except Notification.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Notification not found'
        }, status=404)


@login_required
def mark_all_notifications_read(request):
    """Mark all notifications as read"""
    from .models import Notification
    from django.utils import timezone
    
    updated = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).update(is_read=True, read_at=timezone.now())
    
    return JsonResponse({
        'success': True,
        'updated': updated
    })
