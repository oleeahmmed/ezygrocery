from django.urls import path

from .consumers import ChatConsumer, MessengerConsumer

websocket_urlpatterns = [
    path('ws/chat/<int:conversation_id>/', ChatConsumer.as_asgi()),
    path('ws/messenger/<int:conversation_id>/', MessengerConsumer.as_asgi()),
]
