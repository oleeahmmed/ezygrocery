"""
Frontend URLs for EzyGrocery (legacy Django templates).
New customer experience lives in the React SPA at the same domain paths where deployed together.
Prefer React routes: /product/:slug, /search, /checkout, /rider-portal
"""
from django.urls import path
from . import frontend_views

app_name = 'frontend'

urlpatterns = [
    path('', frontend_views.home, name='home'),
    path('manifest.webmanifest', frontend_views.web_manifest, name='manifest'),
    path('shop/<slug:slug>/', frontend_views.shop_detail, name='shop_detail'),
    path('category/<slug:slug>/', frontend_views.category_products, name='category'),
    path('shop/<slug:shop_slug>/product/<slug:product_slug>/', frontend_views.product_detail, name='product_detail'),
    path('area/<slug:slug>/', frontend_views.shops_by_area, name='area'),
    
    # Authentication URLs
    path('login/', frontend_views.login_view, name='login'),
    path('register/', frontend_views.register_view, name='register'),
    path('logout/', frontend_views.logout_view, name='logout'),
    
    # Cart URLs
    path('cart/', frontend_views.cart_view, name='cart'),
    path('cart/add/', frontend_views.add_to_cart, name='add_to_cart'),
    path('cart/update/', frontend_views.update_cart_item, name='update_cart_item'),
    path('cart/remove/', frontend_views.remove_from_cart, name='remove_from_cart'),
    path('cart/count/', frontend_views.get_cart_count, name='cart_count'),
    
    # Checkout URLs
    path('checkout/', frontend_views.checkout_view, name='checkout'),
    path('order/success/<str:order_number>/', frontend_views.order_success_view, name='order_success'),
    
    # My Orders
    path('my-orders/', frontend_views.my_orders_view, name='my_orders'),
    path('order/invoice/<str:order_number>/', frontend_views.order_invoice_view, name='order_invoice'),
    path('order/print/<str:order_number>/', frontend_views.print_invoice_view, name='print_invoice'),
    
    # Customer Profile
    path('profile/', frontend_views.customer_profile, name='customer_profile'),
    
    # Default Moholla
    path('set-default-moholla/', frontend_views.set_default_moholla, name='set_default_moholla'),
    path('get-default-moholla/', frontend_views.get_default_moholla, name='get_default_moholla'),
    path('detect-location/', frontend_views.detect_location, name='detect_location'),
    
    # AJAX Delivery Charge Calculation
    path('ajax/calculate-delivery-charge/', frontend_views.calculate_delivery_charge_ajax, name='ajax_calculate_delivery_charge'),
    path('ajax/load-more-shop-products/', frontend_views.load_more_shop_products, name='ajax_load_more_shop_products'),
    
    # AJAX
    path('ajax/shops/', frontend_views.get_shops_by_moholla, name='ajax_shops'),
]
