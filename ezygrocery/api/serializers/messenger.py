from rest_framework import serializers

from ezygrocery.models import DirectConversation, DirectMessage
from ezygrocery.services.messenger_service import get_primary_role_label, get_user_role_labels


class DirectMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = DirectMessage
        fields = ['id', 'body', 'sender_id', 'sender_name', 'is_read', 'created_at', 'is_mine']
        read_only_fields = fields

    def get_sender_name(self, obj):
        return obj.sender.get_full_name() or obj.sender.email

    def get_is_mine(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return obj.sender_id == request.user.id


class MessengerContactSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    display_name = serializers.CharField()
    role = serializers.CharField()
    roles = serializers.ListField(child=serializers.CharField())
    shop_name = serializers.CharField(allow_null=True)
    conversation_id = serializers.IntegerField(allow_null=True)
    last_message = serializers.DictField(allow_null=True)
    unread_count = serializers.IntegerField()


def serialize_contact(user, request_user, conversation=None):
    roles = get_user_role_labels(user)
    role = get_primary_role_label(user) or (roles[0] if roles else 'user')
    shop = user.shops.filter(is_active=True).first()
    display = user.get_full_name().strip() or user.email

    last_message = None
    unread = 0
    conv_id = None
    if conversation:
        conv_id = conversation.id
        msg = conversation.messages.order_by('-created_at').first()
        if msg:
            last_message = DirectMessageSerializer(msg, context={'request': type('Req', (), {'user': request_user})()}).data
        unread = conversation.messages.filter(is_read=False).exclude(sender=request_user).count()

    return {
        'id': user.id,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'display_name': display,
        'role': role,
        'roles': roles,
        'shop_name': shop.name if shop else None,
        'conversation_id': conv_id,
        'last_message': last_message,
        'unread_count': unread,
        'updated_at': conversation.updated_at.isoformat() if conversation else None,
    }


class DirectConversationSerializer(serializers.ModelSerializer):
    other_user = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = DirectConversation
        fields = ['id', 'other_user', 'last_message', 'unread_count', 'created_at', 'updated_at']

    def get_other_user(self, obj):
        request = self.context.get('request')
        other = obj.other_user(request.user)
        conv = obj
        return serialize_contact(other, request.user, conv)

    def get_last_message(self, obj):
        msg = obj.messages.order_by('-created_at').first()
        if not msg:
            return None
        return DirectMessageSerializer(msg, context=self.context).data

    def get_unread_count(self, obj):
        request = self.context.get('request')
        return obj.messages.filter(is_read=False).exclude(sender=request.user).count()


class StartDirectChatSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()


class InboxThreadSerializer(serializers.Serializer):
    thread_type = serializers.CharField()
    thread_id = serializers.IntegerField(allow_null=True)
    shop_id = serializers.IntegerField(allow_null=True)
    shop_name = serializers.CharField(allow_null=True)
    other_user_id = serializers.IntegerField(allow_null=True)
    display_name = serializers.CharField()
    role = serializers.CharField()
    last_message = serializers.DictField(allow_null=True)
    unread_count = serializers.IntegerField()
    updated_at = serializers.CharField(allow_blank=True)


class StartInboxThreadSerializer(serializers.Serializer):
    thread_type = serializers.ChoiceField(choices=['shop', 'direct'])
    shop_id = serializers.IntegerField(required=False, allow_null=True)
    user_id = serializers.IntegerField(required=False, allow_null=True)
