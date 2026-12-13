"""Rider web app URLs (mounted at /rider/)."""
from django.urls import path

from . import rider_views

app_name = 'rider'

urlpatterns = [
    path('', rider_views.rider_home, name='home'),
    path('orders/<int:pk>/', rider_views.rider_order_detail, name='order_detail'),
    path('orders/<int:pk>/accept/', rider_views.rider_accept_order, name='accept'),
    path('orders/<int:pk>/status/', rider_views.rider_update_status, name='update_status'),
    path('history/', rider_views.rider_history, name='history'),
    path('earnings/', rider_views.rider_earnings, name='earnings'),
]
