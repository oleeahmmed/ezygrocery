from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from .views.auth import (
    RegisterView, ProfileView, ChangePasswordView, CustomerProfileView, MeView,
    TokenObtainPairWrappedView, TokenRefreshWrappedView,
)
from .views.public import (
    MohollaViewSet, ShopViewSet, CategoryViewSet, MasterProductViewSet,
    ShopProductViewSet,     PromotionViewSet, HeroSliderViewSet, SpecialOfferViewSet,
    BlogPostViewSet, FAQViewSet, CouponViewSet, StoreSettingsView,
    DeliveryEstimateView, DeliveryEstimateCartView, PublicLocationDetectView, SearchView, SearchSuggestView,
)
from .views.customer import (
    CartView, CartItemCreateView, CartItemDetailView, CartCountView, CheckoutView,
    CustomerOrderViewSet, CancelOrderView, MohollaPinView, LocationDetectView,
    RefundRequestViewSet, CustomerDashboardStatsView,
    CustomerNotificationListView, CustomerNotificationReadView, CustomerNotificationReadAllView,
)
from .views.shop import (
    ShopOwnerShopListView, ShopOwnerShopDetailView, ShopProductViewSet as ShopOwnerProductViewSet,
    ShopProductStatsView, ShopOrderViewSet, ShopOrderStatusView, ShopOrderDeliveryView,
    ShopAssignRiderView, ShopRiderListView, ShopOrderStatusCountsView,
    ShopNotificationListView, ShopNotificationReadView, ShopNotificationReadAllView,
    ShopDailyReportView, ShopOverviewReportView,
)
from .views.chat import (
    StartConversationView, ConversationListView, ConversationMessagesView,
    ShopAvailableMasterProductsView, ShopBulkLinkProductsView,
)
from .views.messenger import (
    MessengerContactsView, MessengerConversationsView,
    MessengerStartChatView, MessengerMessagesView,
    MessengerInboxView, MessengerInboxStartView,
)
from .views.rider import (
    RiderProfileView, RiderDashboardOverviewView, RiderAvailableOrdersView,
    RiderOrderDetailView, RiderDeliveryHistoryView, RiderAcceptOrderView,
    RiderOrderStatusView, RiderEarningListView, RiderDepositListView,
    RiderNotificationListView, RiderNotificationReadView,
)
from .views.admin import (
    AdminUserViewSet, AdminShopViewSet, AdminOrderViewSet, AdminAssignRiderView,
    AdminDistanceSlabViewSet, AdminStoreSettingsView, AdminAnalyticsView, AdminRiderListView,
    AdminRiderUpdateView,
)

public_router = DefaultRouter()
public_router.register(r'mohollas', MohollaViewSet, basename='public-moholla')
public_router.register(r'shops', ShopViewSet, basename='public-shop')
public_router.register(r'categories', CategoryViewSet, basename='public-category')
public_router.register(r'products', MasterProductViewSet, basename='public-product')
public_router.register(r'shop-products', ShopProductViewSet, basename='public-shop-product')
public_router.register(r'promotions', PromotionViewSet, basename='public-promotion')
public_router.register(r'sliders', HeroSliderViewSet, basename='public-slider')
public_router.register(r'offers', SpecialOfferViewSet, basename='public-offer')
public_router.register(r'blogs', BlogPostViewSet, basename='public-blog')
public_router.register(r'faqs', FAQViewSet, basename='public-faq')
public_router.register(r'coupons', CouponViewSet, basename='public-coupon')

customer_router = DefaultRouter()
customer_router.register(r'orders', CustomerOrderViewSet, basename='customer-order')
customer_router.register(r'refunds', RefundRequestViewSet, basename='customer-refund')

shop_router = DefaultRouter()
shop_router.register(r'products', ShopOwnerProductViewSet, basename='shop-product')
shop_router.register(r'orders', ShopOrderViewSet, basename='shop-order')

admin_router = DefaultRouter()
admin_router.register(r'users', AdminUserViewSet, basename='admin-user')
admin_router.register(r'shops', AdminShopViewSet, basename='admin-shop')
admin_router.register(r'orders', AdminOrderViewSet, basename='admin-order')
admin_router.register(r'delivery/slabs', AdminDistanceSlabViewSet, basename='admin-slab')

urlpatterns = [
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),

    path('auth/register/', RegisterView.as_view(), name='auth-register'),
    path('auth/token/', TokenObtainPairWrappedView.as_view(), name='auth-token'),
    path('auth/token/refresh/', TokenRefreshWrappedView.as_view(), name='auth-token-refresh'),
    path('auth/profile/', ProfileView.as_view(), name='auth-profile'),
    path('auth/change-password/', ChangePasswordView.as_view(), name='auth-change-password'),
    path('auth/customer-profile/', CustomerProfileView.as_view(), name='auth-customer-profile'),
    path('auth/me/', MeView.as_view(), name='auth-me'),

    path('public/', include(public_router.urls)),
    path('public/settings/', StoreSettingsView.as_view(), name='public-settings'),
    path('public/delivery/estimate/', DeliveryEstimateView.as_view(), name='public-delivery-estimate'),
    path('public/delivery/estimate-cart/', DeliveryEstimateCartView.as_view(), name='public-delivery-estimate-cart'),
    path('public/location/detect/', PublicLocationDetectView.as_view(), name='public-location-detect'),
    path('public/search/', SearchView.as_view(), name='public-search'),
    path('public/search/suggest/', SearchSuggestView.as_view(), name='public-search-suggest'),

    path('customer/cart/', CartView.as_view(), name='customer-cart'),
    path('customer/cart/items/', CartItemCreateView.as_view(), name='customer-cart-item-create'),
    path('customer/cart/items/<int:pk>/', CartItemDetailView.as_view(), name='customer-cart-item-detail'),
    path('customer/cart/count/', CartCountView.as_view(), name='customer-cart-count'),
    path('customer/checkout/', CheckoutView.as_view(), name='customer-checkout'),
    path('customer/orders/<int:pk>/cancel/', CancelOrderView.as_view(), name='customer-order-cancel'),
    path('customer/moholla/pin/', MohollaPinView.as_view(), name='customer-moholla-pin'),
    path('customer/location/detect/', LocationDetectView.as_view(), name='customer-location-detect'),
    path('customer/dashboard/stats/', CustomerDashboardStatsView.as_view(), name='customer-dashboard-stats'),
    path('customer/notifications/', CustomerNotificationListView.as_view(), name='customer-notifications'),
    path('customer/notifications/read-all/', CustomerNotificationReadAllView.as_view(), name='customer-notifications-read-all'),
    path('customer/notifications/<int:pk>/read/', CustomerNotificationReadView.as_view(), name='customer-notification-read'),
    path('customer/', include(customer_router.urls)),

    path('shop/shops/', ShopOwnerShopListView.as_view(), name='shop-shops'),
    path('shop/shops/<int:pk>/', ShopOwnerShopDetailView.as_view(), name='shop-shop-detail'),
    path('shop/master-products/', ShopAvailableMasterProductsView.as_view(), name='shop-master-products'),
    path('shop/products/bulk-link/', ShopBulkLinkProductsView.as_view(), name='shop-bulk-link'),
    path('shop/products/stats/', ShopProductStatsView.as_view(), name='shop-product-stats'),
    path('shop/orders/status-counts/', ShopOrderStatusCountsView.as_view(), name='shop-order-status-counts'),
    path('shop/orders/<int:pk>/status/', ShopOrderStatusView.as_view(), name='shop-order-status'),
    path('shop/orders/<int:pk>/delivery/', ShopOrderDeliveryView.as_view(), name='shop-order-delivery'),
    path('shop/orders/<int:pk>/assign-rider/', ShopAssignRiderView.as_view(), name='shop-order-assign-rider'),
    path('shop/riders/', ShopRiderListView.as_view(), name='shop-riders'),
    path('shop/notifications/', ShopNotificationListView.as_view(), name='shop-notifications'),
    path('shop/notifications/<int:pk>/read/', ShopNotificationReadView.as_view(), name='shop-notification-read'),
    path('shop/notifications/read-all/', ShopNotificationReadAllView.as_view(), name='shop-notification-read-all'),
    path('shop/reports/daily/', ShopDailyReportView.as_view(), name='shop-daily-report'),
    path('shop/reports/overview/', ShopOverviewReportView.as_view(), name='shop-overview-report'),
    path('shop/', include(shop_router.urls)),

    path('chat/conversations/', ConversationListView.as_view(), name='chat-conversations'),
    path('chat/conversations/start/', StartConversationView.as_view(), name='chat-start'),
    path('chat/conversations/<int:pk>/messages/', ConversationMessagesView.as_view(), name='chat-messages'),

    path('messenger/inbox/', MessengerInboxView.as_view(), name='messenger-inbox'),
    path('messenger/inbox/start/', MessengerInboxStartView.as_view(), name='messenger-inbox-start'),
    path('messenger/contacts/', MessengerContactsView.as_view(), name='messenger-contacts'),
    path('messenger/conversations/', MessengerConversationsView.as_view(), name='messenger-conversations'),
    path('messenger/conversations/start/', MessengerStartChatView.as_view(), name='messenger-start'),
    path('messenger/conversations/<int:pk>/messages/', MessengerMessagesView.as_view(), name='messenger-messages'),

    path('rider/profile/', RiderProfileView.as_view(), name='rider-profile'),
    path('rider/overview/', RiderDashboardOverviewView.as_view(), name='rider-overview'),
    path('rider/orders/available/', RiderAvailableOrdersView.as_view(), name='rider-orders-available'),
    path('rider/orders/history/', RiderDeliveryHistoryView.as_view(), name='rider-orders-history'),
    path('rider/orders/<int:pk>/', RiderOrderDetailView.as_view(), name='rider-order-detail'),
    path('rider/orders/<int:pk>/accept/', RiderAcceptOrderView.as_view(), name='rider-order-accept'),
    path('rider/orders/<int:pk>/status/', RiderOrderStatusView.as_view(), name='rider-order-status'),
    path('rider/earnings/', RiderEarningListView.as_view(), name='rider-earnings'),
    path('rider/notifications/', RiderNotificationListView.as_view(), name='rider-notifications'),
    path('rider/notifications/<int:pk>/read/', RiderNotificationReadView.as_view(), name='rider-notification-read'),
    path('rider/deposits/', RiderDepositListView.as_view(), name='rider-deposits'),

    path('admin/orders/<int:pk>/assign-rider/', AdminAssignRiderView.as_view(), name='admin-assign-rider'),
    path('admin/settings/', AdminStoreSettingsView.as_view(), name='admin-settings'),
    path('admin/analytics/overview/', AdminAnalyticsView.as_view(), name='admin-analytics'),
    path('admin/riders/', AdminRiderListView.as_view(), name='admin-riders'),
    path('admin/riders/<int:pk>/', AdminRiderUpdateView.as_view(), name='admin-rider-update'),
    path('admin/', include(admin_router.urls)),
]
