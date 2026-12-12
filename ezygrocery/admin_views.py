"""
Custom Admin Views for Store Product Management
"""
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_protect
from django.db.models import Count
import json

from .models import Shop, MasterProduct, ShopProduct


@staff_member_required
def store_product_manager(request):
    """Store Product Manager - Add/Remove products from shops"""
    from django.contrib import admin
    
    # If user is superuser, show all shops
    # Otherwise, show only shops owned by the user
    if request.user.is_superuser:
        shops = Shop.objects.filter(is_active=True).select_related('moholla').order_by('name')
    else:
        shops = Shop.objects.filter(is_active=True, owner=request.user).select_related('moholla').order_by('name')
    
    context = {
        **admin.site.each_context(request),  # ⭐ REQUIRED for Unfold layout
        'title': 'দোকানে পণ্য যোগ করুন',
        'shops': shops,
        'is_superuser': request.user.is_superuser,
    }
    
    return render(request, 'admin/store_product_manager.html', context)


@staff_member_required
def store_products_api(request):
    """API: Get available and linked products for a shop"""
    shop_id = request.GET.get('shop_id')
    if not shop_id:
        return JsonResponse({'error': 'Shop ID required'}, status=400)
    
    try:
        shop = Shop.objects.get(id=shop_id)
        
        # Permission check: Non-superusers can only access their own shops
        if not request.user.is_superuser and shop.owner != request.user:
            return JsonResponse({'error': 'Permission denied'}, status=403)
            
    except Shop.DoesNotExist:
        return JsonResponse({'error': 'Shop not found'}, status=404)
    
    all_products = MasterProduct.objects.filter(is_active=True).select_related('category')
    linked_ids = set(ShopProduct.objects.filter(shop=shop).values_list('master_product_id', flat=True))
    
    available, linked = [], []
    for p in all_products:
        data = {
            'id': p.id,
            'name': p.name,
            'sku': p.sku,
            'category': p.category.name if p.category else 'N/A',
            'mrp': str(p.mrp),
            'image': p.image.url if p.image else None,
        }
        if p.id in linked_ids:
            sp = ShopProduct.objects.get(shop=shop, master_product=p)
            data['selling_price'] = str(sp.selling_price)
            data['stock'] = sp.stock
            data['shop_product_id'] = sp.id
            linked.append(data)
        else:
            available.append(data)
    
    return JsonResponse({
        'total_master_products': all_products.count(),
        'available_products': available,
        'linked_products': linked,
    })


@staff_member_required
@require_http_methods(["POST"])
@csrf_protect
def add_products_to_store(request):
    """API: Add products to store"""
    try:
        data = json.loads(request.body)
        shop_id = data.get('shop_id')
        product_ids = data.get('product_ids', [])
        
        if not shop_id or not product_ids:
            return JsonResponse({'success': False, 'error': 'Missing data'}, status=400)
        
        shop = Shop.objects.get(id=shop_id)
        
        # Permission check: Non-superusers can only manage their own shops
        if not request.user.is_superuser and shop.owner != request.user:
            return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)
        
        added = 0
        
        for pid in product_ids:
            try:
                mp = MasterProduct.objects.get(id=pid, is_active=True)
                if not ShopProduct.objects.filter(shop=shop, master_product=mp).exists():
                    ShopProduct.objects.create(
                        shop=shop,
                        master_product=mp,
                        cost_price=float(mp.mrp) * 0.7,
                        selling_price=float(mp.mrp),
                        stock=10,
                        is_active=True
                    )
                    added += 1
            except MasterProduct.DoesNotExist:
                continue
        
        return JsonResponse({'success': True, 'added': added})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_protect
def remove_products_from_store(request):
    """API: Remove products from store"""
    try:
        data = json.loads(request.body)
        ids = data.get('shop_product_ids', [])
        
        if not ids:
            return JsonResponse({'success': False, 'error': 'No IDs'}, status=400)
        
        # Get shop products and check ownership
        shop_products = ShopProduct.objects.filter(id__in=ids).select_related('shop')
        
        # Permission check: Non-superusers can only manage their own shops
        if not request.user.is_superuser:
            for sp in shop_products:
                if sp.shop.owner != request.user:
                    return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)
        
        # Products with order history can't be deleted (M11): deactivate them instead.
        sold = shop_products.filter(orderitem__isnull=False).distinct()
        deactivated = ShopProduct.objects.filter(id__in=sold.values('id')).update(is_active=False)
        removed = shop_products.exclude(id__in=sold.values('id')).delete()[0]
        return JsonResponse({'success': True, 'removed': removed, 'deactivated': deactivated})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
