"""
Frontend Views for EzyGrocery
"""
from django.core.paginator import Paginator
from django.shortcuts import render, get_object_or_404, redirect
from django.http import Http404, JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth import authenticate, login, logout as auth_logout
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme
from django.db.models import Q
import json
import re
from .models import (
    Moholla, Shop, Category, MasterProduct, ShopProduct, 
    HeroSlider, Promotion, SpecialOffer, StoreSettings,
    Cart, CartItem, Customer, SearchQuery, Rider
)
from .qty_utils import normalize_quantity, quantity_exceeds_stock, to_decimal, product_qty_context


User = get_user_model()


def get_or_create_cart(request):
    """Get or create cart for user/session"""
    if request.user.is_authenticated:
        cart = Cart.for_user(request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart


def get_user_default_moholla(request):
    """Get user's default moholla from Customer profile or session"""
    if request.user.is_authenticated:
        try:
            customer = request.user.customer_profile
            if customer.default_moholla:
                return customer.default_moholla.slug
        except Customer.DoesNotExist:
            pass
    return request.session.get('default_moholla', None)


def home(request):
    """Home page - Show all areas and shops with sidebar categories"""
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    shops = Shop.objects.selling().filter(is_active=True).select_related('moholla').order_by('serial', 'name')
    
    # Get parent categories with children
    parent_categories = Category.objects.filter(parent__isnull=True, is_active=True).prefetch_related('children').order_by('serial', 'name')
    categories = Category.objects.filter(is_active=True).order_by('serial', 'name')
    
    sliders = HeroSlider.objects.filter(is_active=True).order_by('serial')
    promotions = Promotion.objects.filter(is_active=True).order_by('serial')[:6]
    offers = SpecialOffer.objects.filter(is_active=True).order_by('serial')[:4]
    
    # Get popular searches (top 5)
    popular_searches = SearchQuery.objects.all()[:5]
    
    # Get featured products
    featured_products = ShopProduct.objects.available().filter(
        is_active=True, is_featured=True
    ).select_related('shop', 'master_product', 'master_product__category')[:12]
    if not featured_products:
        # Nothing flagged featured yet: show the newest products instead of an empty section.
        featured_products = ShopProduct.objects.available().filter(is_active=True).select_related(
            'shop', 'master_product', 'master_product__category'
        ).order_by('-created_at')[:12]
    
    # Get default shop products for logged-in users
    default_shop_products = None
    default_shop = None
    if request.user.is_authenticated:
        try:
            customer = request.user.customer_profile
            if customer.default_shop:
                default_shop = customer.default_shop
                default_shop_products = ShopProduct.objects.available().filter(
                    shop=default_shop,
                    is_active=True
                ).select_related('master_product', 'master_product__category').order_by('-created_at')[:10]
        except Customer.DoesNotExist:
            pass
    
    # Filter by moholla - check URL param first, then default
    selected_moholla = request.GET.get('moholla')
    default_moholla = get_user_default_moholla(request)
    
    # If no moholla in URL but user has default, use it
    if not selected_moholla and default_moholla:
        selected_moholla = default_moholla
    
    if selected_moholla:
        shops = shops.filter(moholla__slug=selected_moholla)
    
    # Filter by category
    selected_category = request.GET.get('category')
    if selected_category:
        category = Category.objects.filter(slug=selected_category).first()
        if category:
            if category.is_parent:
                child_ids = category.children.values_list('id', flat=True)
                featured_products = ShopProduct.objects.available().filter(
                    Q(master_product__category=category) | Q(master_product__category__in=child_ids),
                    is_active=True
                ).select_related('shop', 'master_product')[:20]
            else:
                featured_products = ShopProduct.objects.available().filter(
                    master_product__category=category, is_active=True
                ).select_related('shop', 'master_product')[:20]
    
    # Handle search query tracking
    search_query = request.GET.get('q')
    if search_query:
        # Track search query
        search_obj, created = SearchQuery.objects.get_or_create(
            query=search_query.lower().strip()
        )
        if not created:
            search_obj.count += 1
            search_obj.save()
        
        # Search in products
        featured_products = ShopProduct.objects.available().filter(
            Q(master_product__name__icontains=search_query) |
            Q(master_product__description__icontains=search_query) |
            Q(shop__name__icontains=search_query),
            is_active=True
        ).select_related('shop', 'master_product')[:20]
    
    context = {
        'mohollas': mohollas,
        'shops': shops,
        'categories': categories,
        'parent_categories': parent_categories,
        'sliders': sliders,
        'promotions': promotions,
        'offers': offers,
        'featured_products': featured_products,
        'default_shop_products': default_shop_products,
        'default_shop': default_shop,
        'selected_moholla': selected_moholla,
        'selected_category': selected_category,
        'default_moholla': default_moholla,
        'popular_searches': popular_searches,
        'search_query': search_query,
    }
    return render(request, 'frontend/home.html', context)


def shop_detail(request, slug):
    """Shop detail page - Show products from selected shop"""
    shop = get_object_or_404(Shop.objects.selling(), slug=slug, is_active=True)
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    
    # Get parent categories with children for sidebar
    parent_categories = Category.objects.filter(parent__isnull=True, is_active=True).prefetch_related('children').order_by('serial', 'name')
    categories = Category.objects.filter(is_active=True).order_by('serial', 'name')
    
    # Get shop products
    products = ShopProduct.objects.available().filter(
        shop=shop, is_active=True
    ).select_related('master_product', 'master_product__category').order_by('-is_featured', '-created_at')
    
    # Filter by category (including subcategories)
    selected_category = request.GET.get('category')
    if selected_category:
        category = Category.objects.filter(slug=selected_category).first()
        if category:
            if category.is_parent:
                child_ids = category.children.values_list('id', flat=True)
                products = products.filter(
                    Q(master_product__category=category) | Q(master_product__category__in=child_ids)
                )
            else:
                products = products.filter(master_product__category=category)
    
    # Search
    search_query = request.GET.get('q')
    if search_query:
        products = products.filter(master_product__name__icontains=search_query)
    
    products = Paginator(products, 48).get_page(request.GET.get('page'))

    # Get other shops in same moholla
    related_shops = Shop.objects.selling().filter(
        moholla=shop.moholla, is_active=True
    ).exclude(id=shop.id)[:4]
    
    context = {
        'shop': shop,
        'products': products,
        'categories': categories,
        'parent_categories': parent_categories,
        'mohollas': mohollas,
        'selected_category': selected_category,
        'search_query': search_query,
        'related_shops': related_shops,
    }
    return render(request, 'frontend/shop.html', context)


def category_products(request, slug):
    """Category page - Show products from all shops in a category"""
    category = get_object_or_404(Category, slug=slug, is_active=True)
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    categories = Category.objects.filter(is_active=True).order_by('serial', 'name')
    
    products = ShopProduct.objects.available().filter(
        master_product__category=category, is_active=True
    ).select_related('shop', 'master_product').order_by('-is_featured', 'selling_price')
    
    # Filter by moholla
    selected_moholla = request.GET.get('moholla')
    if selected_moholla:
        products = products.filter(shop__moholla__slug=selected_moholla)
    
    products = Paginator(products, 48).get_page(request.GET.get('page'))
    context = {
        'category': category,
        'products': products,
        'categories': categories,
        'mohollas': mohollas,
        'selected_moholla': selected_moholla,
    }
    return render(request, 'frontend/category.html', context)


def product_detail(request, shop_slug, product_slug):
    """Product detail page"""
    shop = get_object_or_404(Shop.objects.selling(), slug=shop_slug, is_active=True)
    product = get_object_or_404(
        ShopProduct.objects.available(), 
        shop=shop, 
        master_product__slug=product_slug, 
        is_active=True
    )
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    
    # Related products from same shop
    related_products = ShopProduct.objects.available().filter(
        shop=shop,
        master_product__category=product.master_product.category,
        is_active=True
    ).exclude(id=product.id).select_related('master_product', 'master_product__category')[:4]
    
    # Same product in other shops
    other_shops = ShopProduct.objects.available().filter(
        master_product=product.master_product,
        is_active=True
    ).exclude(shop=shop).select_related('shop', 'shop__moholla').order_by('selling_price')[:5]
    
    # Get parent categories for sidebar
    parent_categories = Category.objects.filter(parent__isnull=True, is_active=True).prefetch_related('children').order_by('serial', 'name')
    
    context = {
        'shop': shop,
        'product': product,
        'mohollas': mohollas,
        'related_products': related_products,
        'other_shops': other_shops,
        'parent_categories': parent_categories,
    }
    return render(request, 'frontend/product.html', context)


def shops_by_area(request, slug):
    """Show all shops in a specific area"""
    moholla = get_object_or_404(Moholla, slug=slug, is_active=True)
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    shops = Shop.objects.selling().filter(moholla=moholla, is_active=True).order_by('serial', 'name')
    
    context = {
        'moholla': moholla,
        'mohollas': mohollas,
        'shops': shops,
    }
    return render(request, 'frontend/area.html', context)


# AJAX endpoints
def get_shops_by_moholla(request):
    """AJAX: Get shops by moholla"""
    moholla_slug = request.GET.get('moholla')
    if moholla_slug:
        shops = Shop.objects.selling().filter(moholla__slug=moholla_slug, is_active=True).values(
            'id', 'name', 'slug', 'logo', 'address'
        )
    else:
        shops = Shop.objects.selling().filter(is_active=True).values(
            'id', 'name', 'slug', 'logo', 'address'
        )
    return JsonResponse({'shops': list(shops)})


# ==================== CART VIEWS ====================

def cart_view(request):
    """Cart page - Show all cart items - Login required"""
    if not request.user.is_authenticated:
        return redirect('frontend:login')
    
    cart = get_or_create_cart(request)
    cart_items = cart.items.select_related(
        'shop_product', 'shop_product__shop', 'shop_product__master_product'
    ).order_by('shop_product__shop__name', 'id')
    
    parent_categories = Category.objects.filter(parent__isnull=True, is_active=True).prefetch_related('children').order_by('serial', 'name')
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    categories = Category.objects.filter(is_active=True).order_by('serial', 'name')
    
    context = {
        'cart': cart,
        'cart_items': cart_items,
        'parent_categories': parent_categories,
        'mohollas': mohollas,
        'categories': categories,
    }
    return render(request, 'frontend/cart.html', context)


@require_POST
def add_to_cart(request):
    """AJAX: Add product to cart - Login required"""
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False, 
            'message': 'কার্টে যোগ করতে লগইন করুন',
            'login_required': True
        }, status=401)
    
    try:
        data = json.loads(request.body)
        product_id = data.get('product_id')
        if not product_id:
            return JsonResponse({'success': False, 'message': 'পণ্য আইডি প্রয়োজন'}, status=400)

        shop_product = get_object_or_404(ShopProduct.objects.available(), id=product_id, is_active=True)
        rules = product_qty_context(shop_product.master_product)
        try:
            quantity = normalize_quantity(
                data.get('quantity', 1),
                sale_mode=rules['sale_mode'],
                min_order_qty=rules['min_order_qty'],
                qty_step=rules['qty_step'],
            )
        except ValueError as exc:
            return JsonResponse({'success': False, 'message': str(exc)}, status=400)
        
        # Check stock
        if quantity_exceeds_stock(quantity, shop_product.stock):
            return JsonResponse({
                'success': False, 
                'message': f'স্টকে মাত্র {shop_product.stock}টি আছে'
            }, status=400)
        
        cart = get_or_create_cart(request)
        
        # Check if item already in cart
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            shop_product=shop_product,
            defaults={'quantity': quantity}
        )
        
        if not created:
            new_qty = normalize_quantity(
                cart_item.quantity + quantity,
                sale_mode=rules['sale_mode'],
                min_order_qty=rules['min_order_qty'],
                qty_step=rules['qty_step'],
            )
            if quantity_exceeds_stock(new_qty, shop_product.stock):
                return JsonResponse({
                    'success': False,
                    'message': f'স্টকে মাত্র {shop_product.stock}টি আছে'
                }, status=400)
            cart_item.quantity = new_qty
            cart_item.save()
        
        return JsonResponse({
            'success': True,
            'message': 'কার্টে যোগ হয়েছে',
            'cart_count': float(cart.total_items),
            'cart_total': float(cart.total_price),
            'item_quantity': float(cart_item.quantity),
        })
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_POST
def update_cart_item(request):
    """AJAX: Update cart item quantity - Login required"""
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'লগইন প্রয়োজন',
            'login_required': True,
        }, status=401)
    try:
        data = json.loads(request.body)
        item_id = data.get('item_id')
        try:
            quantity = to_decimal(data.get('quantity', 1))
        except ValueError:
            return JsonResponse({'success': False, 'message': 'Invalid quantity'}, status=400)
        
        if not item_id:
            return JsonResponse({'success': False, 'message': 'আইটেম আইডি প্রয়োজন'}, status=400)
        
        cart = get_or_create_cart(request)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
        rules = product_qty_context(cart_item.shop_product.master_product)
        
        if quantity <= 0:
            cart_item.delete()
            return JsonResponse({
                'success': True,
                'message': 'আইটেম মুছে ফেলা হয়েছে',
                'cart_count': float(cart.total_items),
                'cart_total': float(cart.total_price),
                'removed': True,
            })
        
        try:
            quantity = normalize_quantity(
                quantity,
                sale_mode=rules['sale_mode'],
                min_order_qty=rules['min_order_qty'],
                qty_step=rules['qty_step'],
            )
        except ValueError as exc:
            return JsonResponse({'success': False, 'message': str(exc)}, status=400)

        if quantity_exceeds_stock(quantity, cart_item.shop_product.stock):
            return JsonResponse({
                'success': False,
                'message': f'স্টকে মাত্র {cart_item.shop_product.stock}টি আছে'
            }, status=400)
        
        cart_item.quantity = quantity
        cart_item.save()
        
        return JsonResponse({
            'success': True,
            'message': 'আপডেট হয়েছে',
            'cart_count': float(cart.total_items),
            'cart_total': float(cart.total_price),
            'item_total': float(cart_item.total_price),
            'item_quantity': float(cart_item.quantity),
        })
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@require_POST
def remove_from_cart(request):
    """AJAX: Remove item from cart - Login required"""
    if not request.user.is_authenticated:
        return JsonResponse({
            'success': False,
            'message': 'লগইন প্রয়োজন',
            'login_required': True,
        }, status=401)
    try:
        data = json.loads(request.body)
        item_id = data.get('item_id')
        
        if not item_id:
            return JsonResponse({'success': False, 'message': 'আইটেম আইডি প্রয়োজন'}, status=400)
        
        cart = get_or_create_cart(request)
        cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
        cart_item.delete()
        
        return JsonResponse({
            'success': True,
            'message': 'আইটেম মুছে ফেলা হয়েছে',
            'cart_count': float(cart.total_items),
            'cart_total': float(cart.total_price),
        })
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


def get_cart_count(request):
    """AJAX: Get cart item count"""
    cart = get_or_create_cart(request)
    return JsonResponse({
        'cart_count': cart.total_items,
        'cart_total': float(cart.total_price),
    })


# ==================== DEFAULT MOHOLLA ====================

@require_POST
def set_default_moholla(request):
    """AJAX: Set default moholla for user"""
    try:
        data = json.loads(request.body)
        moholla_slug = data.get('moholla_slug')
        
        if moholla_slug:
            moholla = Moholla.objects.filter(slug=moholla_slug, is_active=True).first()
            if not moholla:
                return JsonResponse({'success': False, 'message': 'এলাকা পাওয়া যায়নি'}, status=404)
            
            # Save to session for all users
            request.session['default_moholla'] = moholla_slug
            
            # If user is logged in, save to Customer profile
            if request.user.is_authenticated:
                customer, created = Customer.objects.get_or_create(
                    user=request.user,
                    defaults={'phone': '', 'address': ''}
                )
                customer.default_moholla = moholla
                customer.save()
            
            return JsonResponse({
                'success': True,
                'message': f'{moholla.name} ডিফল্ট এলাকা হিসেবে সেট হয়েছে',
                'moholla_name': moholla.name,
                'moholla_slug': moholla.slug,
            })
        else:
            # Clear default
            request.session.pop('default_moholla', None)
            if request.user.is_authenticated:
                try:
                    customer = request.user.customer_profile
                    customer.default_moholla = None
                    customer.save()
                except Customer.DoesNotExist:
                    pass
            
            return JsonResponse({
                'success': True,
                'message': 'ডিফল্ট এলাকা মুছে ফেলা হয়েছে',
            })
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


def get_default_moholla(request):
    """AJAX: Get user's default moholla"""
    default_slug = get_user_default_moholla(request)
    if default_slug:
        moholla = Moholla.objects.filter(slug=default_slug).first()
        if moholla:
            return JsonResponse({
                'has_default': True,
                'moholla_name': moholla.name,
                'moholla_slug': moholla.slug,
            })
    return JsonResponse({'has_default': False})


@require_POST
def detect_location(request):
    """AJAX: Detect nearest moholla based on GPS coordinates"""
    try:
        data = json.loads(request.body)
        latitude = float(data.get('latitude'))
        longitude = float(data.get('longitude'))
        
        if not latitude or not longitude:
            return JsonResponse({
                'success': False,
                'message': 'অবস্থান তথ্য প্রয়োজন'
            }, status=400)
        
        # Optimized: Find nearest moholla using database query with location
        from math import radians, sin, cos, sqrt, atan2
        from django.db.models import F, FloatField
        from django.db.models.functions import ACos, Cos, Radians, Sin
        
        def calculate_distance(lat1, lon1, lat2, lon2):
            """Fast Haversine distance calculation"""
            R = 6371.0  # Earth radius in km
            lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            return R * c
        
        # Get shops with location data (optimized query)
        shops_with_location = Shop.objects.selling().filter(
            is_active=True,
            latitude__isnull=False,
            longitude__isnull=False
        ).select_related('moholla').only(
            'id', 'latitude', 'longitude', 'moholla__id', 'moholla__name', 'moholla__slug'
        )[:50]  # Limit to 50 nearest shops for performance
        
        if not shops_with_location.exists():
            # Fallback: Return first active moholla
            first_moholla = Moholla.objects.filter(is_active=True).first()
            if first_moholla:
                request.session['default_moholla'] = first_moholla.slug
                return JsonResponse({
                    'success': True,
                    'message': f'এলাকা সেট করা হয়েছে: {first_moholla.name}',
                    'moholla_name': first_moholla.name,
                    'moholla_slug': first_moholla.slug,
                    'distance': 0
                })
            return JsonResponse({
                'success': False,
                'message': 'কোনো এলাকা পাওয়া যায়নি'
            }, status=404)
        
        # Find nearest shop
        nearest_moholla = None
        min_distance = float('inf')
        
        for shop in shops_with_location:
            try:
                distance = calculate_distance(
                    latitude, longitude,
                    float(shop.latitude), float(shop.longitude)
                )
                if distance < min_distance:
                    min_distance = distance
                    nearest_moholla = shop.moholla
            except (ValueError, TypeError):
                continue
        
        if nearest_moholla:
            # Save to session
            request.session['default_moholla'] = nearest_moholla.slug
            
            # If user is logged in, save to profile (async to avoid delay)
            if request.user.is_authenticated:
                try:
                    customer, created = Customer.objects.get_or_create(
                        user=request.user,
                        defaults={'phone': '', 'address': ''}
                    )
                    customer.default_moholla = nearest_moholla
                    customer.latitude = latitude
                    customer.longitude = longitude
                    customer.save(update_fields=['default_moholla', 'latitude', 'longitude'])
                except Exception:
                    pass  # Don't fail if customer update fails
            
            return JsonResponse({
                'success': True,
                'message': f'আপনার কাছের এলাকা: {nearest_moholla.name}',
                'moholla_name': nearest_moholla.name,
                'moholla_slug': nearest_moholla.slug,
                'distance': round(min_distance, 2)
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'কাছাকাছি কোনো এলাকা পাওয়া যায়নি'
            }, status=404)
            
    except (ValueError, TypeError) as e:
        return JsonResponse({
            'success': False,
            'message': 'অবৈধ অবস্থান তথ্য'
        }, status=400)
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Invalid data'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': 'সার্ভার সমস্যা হয়েছে'
        }, status=500)


# ==================== AUTHENTICATION VIEWS ====================

def validate_phone(phone):
    """Validate Bangladeshi phone number"""
    # Remove spaces and dashes
    phone = re.sub(r'[\s\-]', '', phone)
    # Check if it's a valid BD number (01XXXXXXXXX)
    pattern = r'^01[3-9]\d{8}$'
    return bool(re.match(pattern, phone))


def login_view(request):
    """Login user with username/phone and password"""
    if request.user.is_authenticated:
        return redirect('frontend:home')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        
        if not username or not password:
            messages.error(request, 'ইউজারনেম/ফোন এবং পাসওয়ার্ড দিন')
            return render(request, 'frontend/login.html')

        # D7: block password guessing — 10 failed tries per IP+login per 15 minutes.
        from django.core.cache import cache
        fail_key = f"login-fail:{request.META.get('REMOTE_ADDR', '')}:{username.lower()}"
        if cache.get(fail_key, 0) >= 10:
            messages.error(request, 'অনেকবার ভুল চেষ্টা হয়েছে। ১৫ মিনিট পর আবার চেষ্টা করুন।')
            return render(request, 'frontend/login.html', status=429)
        
        # Login identifier may be email or phone; User.USERNAME_FIELD is email.
        if '@' not in username:
            phone_user = (
                User.objects.filter(phone=username).first()
                or User.objects.filter(customer_profile__phone=username).first()
            )
            if phone_user:
                username = phone_user.email
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            if user.is_active:
                login(request, user)
                # Merge session cart with user cart
                merge_carts(request, user)
                messages.success(request, 'সফলভাবে লগইন হয়েছে')
                next_url = request.GET.get('next', '')
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                # Each role lands in its own app.
                if Rider.objects.filter(user=user, is_active=True).exists():
                    return redirect('rider:home')
                if Shop.objects.filter(owner=user, is_active=True).exists():
                    return redirect('shop:dashboard')
                return redirect('frontend:home')
            else:
                messages.error(request, 'আপনার একাউন্ট নিষ্ক্রিয়')
        else:
            cache.set(fail_key, cache.get(fail_key, 0) + 1, 15 * 60)
            messages.error(request, 'ইউজারনেম/ফোন বা পাসওয়ার্ড ভুল হয়েছে')
    
    return render(request, 'frontend/login.html')


def register_view(request):
    """Register new user"""
    if request.user.is_authenticated:
        return redirect('frontend:home')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')
        
        # Validation ("username" field holds the customer's name; login is by email/phone)
        if not username:
            messages.error(request, 'নাম দিন')
            return render(request, 'frontend/register.html')
        
        if not email:
            messages.error(request, 'ইমেইল দিন')
            return render(request, 'frontend/register.html')
        
        if len(password1) < 6:
            messages.error(request, 'পাসওয়ার্ড কমপক্ষে ৬ অক্ষরের হতে হবে')
            return render(request, 'frontend/register.html')
        
        if password1 != password2:
            messages.error(request, 'পাসওয়ার্ড মিলছে না')
            return render(request, 'frontend/register.html')
        
        # Check if email already exists
        if User.objects.filter(email=email).exists():
            messages.error(request, 'এই ইমেইল ইতিমধ্যে ব্যবহৃত হয়েছে')
            return render(request, 'frontend/register.html')
        
        try:
            # Create user
            user = User.objects.create_user(
                email=email,
                password=password1,
                first_name=username,
                phone=phone or '',
            )
            
            # Create customer profile
            Customer.objects.create(
                user=user,
                phone=phone if phone else '',
                address=''
            )
            
            # Login the user
            login(request, user)
            
            # Merge session cart with user cart
            merge_carts(request, user)
            
            messages.success(request, 'একাউন্ট তৈরি হয়েছে')
            return redirect('frontend:home')
            
        except Exception as e:
            messages.error(request, f'একাউন্ট তৈরি করতে সমস্যা হয়েছে: {str(e)}')
            return render(request, 'frontend/register.html')
    
    return render(request, 'frontend/register.html')


def logout_view(request):
    """Logout user and redirect to home"""
    auth_logout(request)
    messages.success(request, 'আপনি সফলভাবে লগআউট হয়েছেন')
    return redirect('frontend:home')


def merge_carts(request, user):
    """Merge session cart with user cart after login"""
    session_key = request.session.session_key
    if not session_key:
        return
    
    try:
        # Get session cart
        session_cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
        if not session_cart:
            return
        
        # Get or create user cart
        user_cart = Cart.for_user(user)
        
        # Move items from session cart to user cart
        for item in session_cart.items.all():
            existing_item = user_cart.items.filter(shop_product=item.shop_product).first()
            if existing_item:
                # Add quantities
                existing_item.quantity += item.quantity
                existing_item.save()
            else:
                # Move item to user cart
                item.cart = user_cart
                item.save()
        
        # Delete empty session cart
        session_cart.delete()
        
    except Exception as e:
        print(f"Error merging carts: {e}")


# ==================== CHECKOUT VIEW ====================

def checkout_view(request):
    """Checkout page - Login required"""
    if not request.user.is_authenticated:
        return redirect('frontend:login')
    
    cart = get_or_create_cart(request)
    cart_items = cart.items.select_related(
        'shop_product', 'shop_product__shop', 'shop_product__master_product',
        'shop_product__shop__moholla', 'shop_product__master_product__category'
    ).order_by('shop_product__shop__name', 'id')
    
    if not cart_items:
        return redirect('frontend:cart')
    
    parent_categories = Category.objects.filter(parent__isnull=True, is_active=True).prefetch_related('children').order_by('serial', 'name')
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    
    # Get distance slabs for display
    from .models import DistanceSlab
    distance_slabs = DistanceSlab.objects.filter(is_active=True).order_by('serial', 'min_distance')
    
    # Get customer profile data for pre-filling
    customer_data = {}
    initial_delivery_charge = 60  # Default
    
    if request.user.is_authenticated:
        try:
            customer = request.user.customer_profile
            customer_data = {
                'full_name': request.user.get_full_name() or request.user.email,
                'phone': customer.phone or '',
                'email': request.user.email or '',
                'address': customer.address or '',
                'latitude': float(customer.latitude) if customer.latitude else None,
                'longitude': float(customer.longitude) if customer.longitude else None,
                'default_moholla': customer.default_moholla,
            }
            
            # Delivery preview for every shop in the cart, not just the first (M12).
            if customer.latitude and customer.longitude:
                from ezygrocery.api.services.delivery_service import DeliveryService
                from .qty_utils import line_weight_kg
                payload = {}
                for item in cart_items:
                    sp = item.shop_product
                    entry = payload.setdefault(sp.shop_id, {'shop_id': sp.shop_id, 'subtotal': 0, 'weight_kg': 0})
                    entry['subtotal'] += float(sp.final_price * item.quantity)
                    entry['weight_kg'] += float(line_weight_kg(
                        item.quantity, sp.master_product.sale_mode, sp.master_product.weight_kg,
                    ))
                try:
                    estimate = DeliveryService.estimate_cart(
                        customer.latitude, customer.longitude, list(payload.values()),
                    )
                    initial_delivery_charge = estimate['total_delivery_charge']
                    distances = [r.get('distance') for r in estimate['shops'] if r.get('distance') is not None]
                    if distances:
                        customer_data['distance'] = max(distances)
                except ValueError:
                    pass
        except Customer.DoesNotExist:
            customer_data = {
                'full_name': request.user.get_full_name() or request.user.email,
                'email': request.user.email or '',
            }
    
    if request.method == 'POST':
        from ezygrocery.api.services.order_service import OrderService

        full_name = request.POST.get('full_name')
        phone = request.POST.get('phone')
        email = request.POST.get('email', '')
        moholla_id = request.POST.get('moholla')
        address = request.POST.get('address')
        special_instructions = request.POST.get('special_instructions', '')
        payment_method = request.POST.get('payment_method', 'cod')
        customer_latitude = request.POST.get('customer_latitude')
        customer_longitude = request.POST.get('customer_longitude')

        try:
            orders_created = OrderService.checkout(request.user, {
                'full_name': full_name,
                'phone': phone,
                'email': email,
                'address': address,
                'special_instructions': special_instructions,
                'payment_method': payment_method,
                'coupon_code': request.POST.get('coupon_code', '').strip(),
                'latitude': float(customer_latitude) if customer_latitude else None,
                'longitude': float(customer_longitude) if customer_longitude else None,
                'moholla_id': int(moholla_id) if moholla_id else None,
            })
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect('frontend:checkout')

        return redirect('frontend:order_success', order_number=orders_created[0].order_number)
    
    context = {
        'cart': cart,
        'cart_items': cart_items,
        'parent_categories': parent_categories,
        'mohollas': mohollas,
        'customer_data': customer_data,
        'initial_delivery_charge': initial_delivery_charge,
        'distance_slabs': distance_slabs,
    }
    return render(request, 'frontend/checkout.html', context)


def order_success_view(request, order_number):
    """Order success page"""
    from .models import Order
    order = get_object_or_404(Order, order_number=order_number)
    if not request.user.is_authenticated:
        return redirect('frontend:login')
    if order.user_id != request.user.id and not request.user.is_staff:
        raise Http404('Order not found')
    
    parent_categories = Category.objects.filter(parent__isnull=True, is_active=True).prefetch_related('children').order_by('serial', 'name')
    mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
    
    checkout_orders = [order]
    if order.checkout_ref:
        checkout_orders = list(
            Order.objects.filter(checkout_ref=order.checkout_ref, user_id=order.user_id)
            .select_related('shop').order_by('id')
        )
    context = {
        'order': order,
        'checkout_orders': checkout_orders,
        'checkout_total': sum(o.total_amount for o in checkout_orders),
        'parent_categories': parent_categories,
        'mohollas': mohollas,
    }
    return render(request, 'frontend/order_success.html', context)


def my_orders_view(request):
    """Customer orders page"""
    from django.core.paginator import Paginator
    from .models import Order
    
    if not request.user.is_authenticated:
        return redirect('frontend:login')
    
    orders = Order.objects.filter(user=request.user).select_related('shop').prefetch_related('items').order_by('-created_at')
    
    # Pagination
    paginator = Paginator(orders, 10)  # 10 orders per page
    page_number = request.GET.get('page')
    orders_page = paginator.get_page(page_number)
    
    context = {
        'orders': orders_page,
    }
    return render(request, 'frontend/my_orders.html', context)


def order_invoice_view(request, order_number):
    """Order invoice page"""
    from .models import Order
    
    order = get_object_or_404(Order, order_number=order_number)
    
    # Check if user owns this order
    if not request.user.is_authenticated or order.user != request.user:
        if not request.user.is_staff:
            return redirect('frontend:login')
    
    context = {
        'order': order,
    }
    return render(request, 'frontend/invoice.html', context)


def print_invoice_view(request, order_number):
    """Print-ready invoice page"""
    from .models import Order
    
    order = get_object_or_404(Order, order_number=order_number)
    
    # Check if user owns this order
    if not request.user.is_authenticated or order.user != request.user:
        if not request.user.is_staff:
            return redirect('frontend:login')
    
    context = {
        'order': order,
    }
    return render(request, 'frontend/print_invoice.html', context)



from django.contrib.auth.decorators import login_required
from .forms import CustomerProfileForm


@login_required
def customer_profile(request):
    """Customer Profile View - Display and Edit"""
    # Get or create customer profile
    customer, created = Customer.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        form = CustomerProfileForm(request.POST, request.FILES, instance=customer)
        if form.is_valid():
            form.save()
            return redirect('frontend:customer_profile')
    else:
        form = CustomerProfileForm(instance=customer)
    
    context = {
        'customer': customer,
        'form': form,
        'total_orders': customer.total_orders(),
        'completed_orders': customer.completed_orders(),
    }
    
    return render(request, 'frontend/customer_profile.html', context)



from django.http import JsonResponse
from django.views.decorators.http import require_POST
import json


@require_POST
def calculate_delivery_charge_ajax(request):
    """AJAX endpoint to calculate delivery charge based on customer location"""
    from ezygrocery.api.services.delivery_service import DeliveryService

    try:
        data = json.loads(request.body)
        customer_lat = data.get('customer_latitude')
        customer_lng = data.get('customer_longitude')
        shop_id = data.get('shop_id')

        if not customer_lat or not customer_lng:
            return JsonResponse({'success': False, 'error': 'Location coordinates required'}, status=400)

        shop = None
        if shop_id:
            shop = Shop.objects.selling().filter(id=shop_id, is_active=True).first()
        else:
            cart = get_or_create_cart(request)
            if cart.items.exists():
                shop = cart.items.first().shop_product.shop

        result = DeliveryService.estimate(
            customer_lat=float(customer_lat),
            customer_lng=float(customer_lng),
            shop=shop,
        )
        return JsonResponse({'success': True, **result})
    except ValueError as exc:
        return JsonResponse({'success': False, 'error': str(exc)}, status=400)
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid data'}, status=400)
    except Exception as exc:
        return JsonResponse({'success': False, 'error': str(exc)}, status=500)



@require_POST
def load_more_shop_products(request):
    """AJAX endpoint to load more products from default shop"""
    try:
        data = json.loads(request.body)
        offset = int(data.get('offset', 0))
        limit = int(data.get('limit', 10))
        
        if not request.user.is_authenticated:
            return JsonResponse({
                'success': False,
                'error': 'User not authenticated'
            }, status=401)
        
        try:
            customer = request.user.customer_profile
            if not customer.default_shop:
                return JsonResponse({
                    'success': False,
                    'error': 'No default shop set'
                }, status=404)
            
            # Get products
            products = ShopProduct.objects.available().filter(
                shop=customer.default_shop,
                is_active=True
            ).select_related(
                'master_product', 
                'master_product__category'
            ).order_by('-created_at')[offset:offset+limit]
            
            # Serialize products
            products_data = []
            for product in products:
                products_data.append({
                    'id': product.id,
                    'name': product.master_product.name,
                    'image': product.product_image or '',
                    'price': float(product.selling_price),
                    'discount_price': float(product.discount_price) if product.discount_price else None,
                    'final_price': float(product.final_price),
                    'is_on_sale': product.is_on_sale,
                    'discount_percentage': int(product.discount_percentage),
                    'stock': product.stock,
                    'is_out_of_stock': product.is_out_of_stock,
                    'category': product.master_product.category.name,
                    'shop_name': product.shop.name,
                    'shop_slug': product.shop.slug,
                    'product_slug': product.master_product.slug,
                })
            
            has_more = ShopProduct.objects.available().filter(
                shop=customer.default_shop,
                is_active=True
            ).count() > (offset + limit)
            
            return JsonResponse({
                'success': True,
                'products': products_data,
                'has_more': has_more,
                'total_count': ShopProduct.objects.available().filter(
                    shop=customer.default_shop,
                    is_active=True
                ).count()
            })
            
        except Customer.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Customer profile not found'
            }, status=404)
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


def web_manifest(request):
    """PWA manifest so the site installs to the home screen and opens like a native app."""
    from django.templatetags.static import static
    name = StoreSettings.get_settings().store_name or 'Ezygrocery'
    data = {
        'name': name,
        'short_name': name[:12],
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'orientation': 'portrait',
        'background_color': '#f2f4f3',
        'theme_color': '#047857',
        'icons': [
            {'src': static('ezy/icon-192.png'), 'sizes': '192x192', 'type': 'image/png'},
            {'src': static('ezy/icon-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any maskable'},
            {'src': static('ezy/icon.svg'), 'sizes': 'any', 'type': 'image/svg+xml'},
        ],
        'shortcuts': [
            {'name': 'My orders', 'url': '/my-orders/'},
            {'name': 'Shop dashboard', 'url': '/shop-dashboard/'},
            {'name': 'Rider', 'url': '/rider/'},
        ],
    }
    return JsonResponse(data, content_type='application/manifest+json')
