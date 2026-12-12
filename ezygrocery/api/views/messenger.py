from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.contrib.auth import get_user_model
from django.db.models import F
from django.utils import timezone

from ezygrocery.models import DirectConversation, DirectMessage

from ..exceptions import success_response, error_response
from ..pagination import StandardPagination
from ..serializers.messenger import (
    DirectMessageSerializer, DirectConversationSerializer,
    StartDirectChatSerializer, StartInboxThreadSerializer, serialize_contact,
)
from ezygrocery.services.messenger_service import (
    get_contact_users, get_conversation_for_users, user_can_access_direct_conversation,
    can_message_user, get_inbox_threads, start_inbox_thread,
    ROLE_CUSTOMER, ROLE_SHOP_OWNER, ROLE_RIDER,
)

User = get_user_model()


class MessengerContactsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        role_tab = request.query_params.get('role', '')
        search = (request.query_params.get('q') or '').strip()
        if role_tab not in (ROLE_CUSTOMER, ROLE_SHOP_OWNER, ROLE_RIDER, ''):
            role_tab = ''

        shop_id = request.query_params.get('shop_id') or request.headers.get('X-Shop-Id')
        users = get_contact_users(
            request.user,
            role_tab=role_tab or None,
            search=search or None,
            shop_id=shop_id,
        )[:100]

        conv_map = {}
        for conv in DirectConversation.objects.filter(
            user_a=request.user,
        ).select_related('user_a', 'user_b'):
            conv_map[conv.user_b_id] = conv
        for conv in DirectConversation.objects.filter(
            user_b=request.user,
        ).select_related('user_a', 'user_b'):
            conv_map[conv.user_a_id] = conv

        contacts = [
            serialize_contact(u, request.user, conv_map.get(u.id))
            for u in users
        ]
        contacts.sort(key=lambda c: c.get('display_name', '').lower())
        contacts.sort(key=lambda c: c.get('updated_at') or '', reverse=True)
        return success_response(contacts)


class MessengerConversationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        convs = DirectConversation.objects.filter(
            user_a=request.user,
        ) | DirectConversation.objects.filter(
            user_b=request.user,
        )
        convs = convs.select_related('user_a', 'user_b').exclude(
            user_a_id=F('user_b_id'),
        ).order_by('-updated_at')[:50]
        data = DirectConversationSerializer(convs, many=True, context={'request': request}).data
        return success_response(data)


class MessengerStartChatView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = StartDirectChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_id = serializer.validated_data['user_id']
        if user_id == request.user.id:
            return error_response('Cannot message yourself', code='forbidden', status_code=403)
        shop_id = request.data.get('shop_id') or request.headers.get('X-Shop-Id')
        conv = get_conversation_for_users(
            request.user, user_id, shop_id=shop_id,
        )
        if not conv:
            return error_response('Cannot message this user', code='forbidden', status_code=403)
        return success_response(
            DirectConversationSerializer(conv, context={'request': request}).data,
            status_code=status.HTTP_201_CREATED,
        )


class MessengerMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        conv = user_can_access_direct_conversation(request.user, pk)
        if not conv:
            return error_response('Conversation not found', code='not_found', status_code=404)
        qs = DirectMessage.objects.filter(conversation=conv).select_related('sender').order_by('created_at')
        since_id = request.query_params.get('since_id', '')
        if since_id.isdigit():
            # Polling fallback (D2): WebSockets don't run on Passenger, so clients
            # poll ?since_id=<last id> every few seconds for new messages only.
            new = list(qs.filter(id__gt=int(since_id))[:100])
            DirectMessage.objects.filter(id__in=[m.id for m in new], is_read=False).exclude(
                sender=request.user,
            ).update(is_read=True)
            return success_response(DirectMessageSerializer(new, many=True, context={'request': request}).data)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = DirectMessageSerializer(page, many=True, context={'request': request})
        DirectMessage.objects.filter(conversation=conv, is_read=False).exclude(
            sender=request.user,
        ).update(is_read=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, pk):
        conv = user_can_access_direct_conversation(request.user, pk)
        if not conv:
            return error_response('Conversation not found', code='not_found', status_code=404)
        body = (request.data.get('body') or '').strip()
        if not body:
            return error_response('Message body is required', code='validation_error')
        other = conv.other_user(request.user)
        if not can_message_user(request.user, other) and not request.user.is_superuser:
            return error_response('Cannot message this user', code='forbidden', status_code=403)
        msg = DirectMessage.objects.create(conversation=conv, sender=request.user, body=body)
        DirectConversation.objects.filter(pk=conv.pk).update(updated_at=timezone.now())
        return success_response(
            DirectMessageSerializer(msg, context={'request': request}).data,
            status_code=status.HTTP_201_CREATED,
        )


class MessengerInboxView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tab = (request.query_params.get('role') or request.query_params.get('tab') or '').strip()
        search = (request.query_params.get('q') or '').strip() or None
        shop_id = request.query_params.get('shop_id') or request.headers.get('X-Shop-Id')
        threads = get_inbox_threads(request.user, tab=tab or None, search=search, shop_id=shop_id)
        return success_response(threads)


class MessengerInboxStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = StartInboxThreadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        shop_id = data.get('shop_id') or request.headers.get('X-Shop-Id')
        if data.get('user_id') == request.user.id:
            return error_response('Cannot message yourself', code='forbidden', status_code=403)
        result, err = start_inbox_thread(
            request.user,
            data['thread_type'],
            shop_id=shop_id,
            user_id=data.get('user_id'),
        )
        if err:
            code = 'not_found' if 'not found' in err.lower() else 'forbidden'
            status_code = 404 if code == 'not_found' else 403
            return error_response(err, code=code, status_code=status_code)
        return success_response(result, status_code=status.HTTP_201_CREATED)
