"""
Shop Owner Dashboard URLs
"""
from django.urls import path
from . import shop_views

app_name = 'shop'

urlpatterns = [
    # Dashboard Overview
    path('', shop_views.shop_dashboard, name='dashboard'),
    
    # Order Management
    path('orders/', shop_views.shop_orders, name='orders'),
    path('orders/<int:order_id>/', shop_views.shop_order_detail, name='order_detail'),
    path('orders/<int:order_id>/update-status/', shop_views.update_order_status, name='update_order_status'),
    
    # Product Management
    path('products/', shop_views.shop_products, name='products'),
    path('products/<int:product_id>/edit/', shop_views.shop_edit_product, name='edit_product'),
    
    # Shop Profile
    path('profile/', shop_views.shop_profile, name='profile'),
    
    # Notifications
    path('api/notifications/', shop_views.get_notifications_api, name='notifications_api'),
    path('api/notifications/<int:notification_id>/read/', shop_views.mark_notification_read, name='mark_notification_read'),
    path('api/notifications/read-all/', shop_views.mark_all_notifications_read, name='mark_all_notifications_read'),
]
