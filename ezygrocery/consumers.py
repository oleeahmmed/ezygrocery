import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from ezygrocery.models import ChatMessage, ShopConversation, DirectMessage, DirectConversation
from ezygrocery.services.messenger_service import user_can_access_direct_conversation


@database_sync_to_async
def _user_can_access(user, conversation_id):
    if not user or user.is_anonymous:
        return False
    conv = ShopConversation.objects.select_related('shop', 'customer').filter(pk=conversation_id).first()
    if not conv:
        return False
    if conv.customer_id == conv.shop.owner_id:
        return False
    if conv.customer_id == user.id:
        return True
    return conv.shop.owner_id == user.id


@database_sync_to_async
def _save_message(conversation_id, user, body):
    conv = ShopConversation.objects.get(pk=conversation_id)
    msg = ChatMessage.objects.create(conversation=conv, sender=user, body=body.strip())
    ShopConversation.objects.filter(pk=conversation_id).update(updated_at=timezone.now())
    return {
        'id': msg.id,
        'body': msg.body,
        'sender_id': msg.sender_id,
        'sender_name': user.get_full_name() or user.email,
        'is_read': msg.is_read,
        'created_at': msg.created_at.isoformat(),
        'is_mine': True,
    }


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'
        user = self.scope.get('user', AnonymousUser())

        if user.is_anonymous or not await _user_can_access(user, self.conversation_id):
            await self.close()
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        user = self.scope.get('user', AnonymousUser())
        if user.is_anonymous:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return
        body = (payload.get('body') or '').strip()
        if not body:
            return

        message = await _save_message(self.conversation_id, user, body)
        message['is_mine'] = message['sender_id'] == user.id

        await self.channel_layer.group_send(
            self.room_group_name,
            {'type': 'chat_message', 'message': message},
        )

    async def chat_message(self, event):
        user = self.scope.get('user', AnonymousUser())
        message = dict(event['message'])
        message['is_mine'] = message.get('sender_id') == getattr(user, 'id', None)
        await self.send(text_data=json.dumps(message))


@database_sync_to_async
def _user_can_access_direct(user, conversation_id):
    if not user or user.is_anonymous:
        return False
    conv = user_can_access_direct_conversation(user, conversation_id)
    return conv is not None


@database_sync_to_async
def _save_direct_message(conversation_id, user, body):
    conv = DirectConversation.objects.get(pk=conversation_id)
    msg = DirectMessage.objects.create(conversation=conv, sender=user, body=body.strip())
    DirectConversation.objects.filter(pk=conversation_id).update(updated_at=timezone.now())
    return {
        'id': msg.id,
        'body': msg.body,
        'sender_id': msg.sender_id,
        'sender_name': user.get_full_name() or user.email,
        'is_read': msg.is_read,
        'created_at': msg.created_at.isoformat(),
        'is_mine': True,
    }


class MessengerConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'messenger_{self.conversation_id}'
        user = self.scope.get('user', AnonymousUser())

        if user.is_anonymous or not await _user_can_access_direct(user, self.conversation_id):
            await self.close()
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        user = self.scope.get('user', AnonymousUser())
        if user.is_anonymous:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return
        body = (payload.get('body') or '').strip()
        if not body:
            return

        message = await _save_direct_message(self.conversation_id, user, body)
        message['is_mine'] = message['sender_id'] == user.id

        await self.channel_layer.group_send(
            self.room_group_name,
            {'type': 'messenger_message', 'message': message},
        )

    async def messenger_message(self, event):
        user = self.scope.get('user', AnonymousUser())
        message = dict(event['message'])
        message['is_mine'] = message.get('sender_id') == getattr(user, 'id', None)
        await self.send(text_data=json.dumps(message))
