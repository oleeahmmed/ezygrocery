"""
Context processors for ezygrocery app
"""
from .models import StoreSettings, Category, Promotion, SpecialOffer, Coupon, SearchQuery, Order


def store_settings(request):
    """Add store settings to context"""
    try:
        settings = StoreSettings.get_settings()
        return {
            'store_settings': settings,
            'STORE_NAME': settings.store_name,
            'STORE_LOGO': settings.logo,
            'STORE_PHONE': settings.contact_phone,
            'STORE_EMAIL': settings.contact_email,
        }
    except Exception as e:
        print(f"[SEO Context] Error: {e}")
        return {
            'store_settings': None,
            'STORE_NAME': '',
            'STORE_LOGO': None,
            'STORE_PHONE': '',
            'STORE_EMAIL': '',
        }


def cart_items(request):
    """Add cart items count to context"""
    try:
        from .models import Cart
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        else:
            session_key = request.session.session_key
            if session_key:
                cart = Cart.objects.filter(session_key=session_key).first()
            else:
                cart = None
        
        if cart:
            return {
                'cart_items_count': cart.total_items,
                'cart_total': cart.total_price,
            }
        return {'cart_items_count': 0, 'cart_total': 0}
    except:
        return {'cart_items_count': 0, 'cart_total': 0}


def categories_processor(request):
    """Add active categories to context"""
    try:
        categories = Category.objects.filter(is_active=True)[:10]
        rail_categories = Category.objects.filter(
            parent__isnull=True, is_active=True
        ).prefetch_related('children').order_by('serial', 'name')
        from .models import Moholla
        header_mohollas = Moholla.objects.filter(is_active=True).order_by('serial', 'name')
        return {'categories': categories, 'rail_categories': rail_categories,
                'header_mohollas': header_mohollas}
    except:
        return {'categories': []}


def trending_searches(request):
    """Add trending searches to context"""
    try:
        searches = SearchQuery.objects.all()[:5]
        return {'trending_searches': searches}
    except:
        return {'trending_searches': []}


def promotions_processor(request):
    """Add active promotions to context"""
    try:
        from django.utils import timezone
        now = timezone.now()
        promotions = Promotion.objects.filter(
            is_active=True,
            start_date__lte=now,
            end_date__gte=now
        )[:5]
        return {'promotions': promotions}
    except:
        return {'promotions': []}


def special_offers_processor(request):
    """Add active special offers to context"""
    try:
        offers = SpecialOffer.objects.filter(is_active=True)[:3]
        return {'special_offers': offers}
    except:
        return {'special_offers': []}


def coupons_processor(request):
    """Add active coupons to context"""
    try:
        from django.utils import timezone
        now = timezone.now()
        coupons = Coupon.objects.filter(
            is_active=True,
            is_public=True,
            valid_from__lte=now,
            valid_to__gte=now
        )[:5]
        return {'active_coupons': coupons}
    except:
        return {'active_coupons': []}


def get_new_orders_badge(request):
    """Add new orders count for admin"""
    try:
        if request.user.is_authenticated and request.user.is_staff:
            count = Order.get_new_orders_count(request)
            return {'new_orders_count': count}
        return {'new_orders_count': None}
    except:
        return {'new_orders_count': None}


def pinned_moholla(request):
    """Add pinned moholla to context for header"""
    try:
        from .models import Moholla, Customer
        
        # Get default moholla slug
        default_slug = None
        
        # Check user profile first
        if request.user.is_authenticated:
            try:
                customer = request.user.customer_profile
                if customer.default_moholla:
                    default_slug = customer.default_moholla.slug
            except Customer.DoesNotExist:
                pass
        
        # Fallback to session
        if not default_slug:
            default_slug = request.session.get('default_moholla')
        
        # Get moholla object
        if default_slug:
            moholla = Moholla.objects.filter(slug=default_slug, is_active=True).first()
            if moholla:
                return {
                    'pinned_moholla': moholla,
                    'pinned_moholla_name': moholla.name,
                    'pinned_moholla_slug': moholla.slug,
                }
        
        return {
            'pinned_moholla': None,
            'pinned_moholla_name': None,
            'pinned_moholla_slug': None,
        }
    except Exception as e:
        print(f"[Pinned Moholla Context] Error: {e}")
        return {
            'pinned_moholla': None,
            'pinned_moholla_name': None,
            'pinned_moholla_slug': None,
        }



def unread_notifications(request):
    """Add unread notifications count to context"""
    try:
        if request.user.is_authenticated:
            from .models import Notification
            count = Notification.objects.filter(
                recipient=request.user,
                is_read=False
            ).count()
            return {'unread_notifications_count': count}
        return {'unread_notifications_count': 0}
    except:
        return {'unread_notifications_count': 0}
