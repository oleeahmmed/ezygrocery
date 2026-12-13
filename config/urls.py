
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# Import custom admin views
from ezygrocery.admin_views import (
    store_product_manager,
    store_products_api,
    add_products_to_store,
    remove_products_from_store,
)

urlpatterns = [
    # Custom Admin Views - Must be before admin.site.urls
    path('admin/ezygrocery/store-product-manager/', store_product_manager, name='store_product_manager'),
    path('admin/ezygrocery/store-products-api/', store_products_api, name='store_products_api'),
    path('admin/ezygrocery/add-products-to-store/', add_products_to_store, name='add_products_to_store'),
    path('admin/ezygrocery/remove-products-from-store/', remove_products_from_store, name='remove_products_from_store'),
    
    path('admin/', admin.site.urls),
    
    # Shop Owner Dashboard
    path('shop-dashboard/', include('ezygrocery.shop_urls')),
    path('rider/', include('ezygrocery.rider_urls')),
    
    # REST API
    path('api/v1/', include('ezygrocery.api.urls')),

    # Frontend Routes
    path('', include('ezygrocery.frontend_urls')),
]

# Media: dev always; production when DJANGO_SERVE_MEDIA=true (typical cPanel setup).
if settings.DEBUG or getattr(settings, 'SERVE_MEDIA', False):
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
