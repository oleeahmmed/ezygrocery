from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.db.models import Q
from django.utils import timezone
from decimal import Decimal

from ezygrocery.models import Shop, ShopConversation, ChatMessage, MasterProduct, ShopProduct

from ..exceptions import success_response, error_response
from ..permissions import IsShopOwner
from ..mixins import ShopContextMixin
from ..serializers.chat import (
    ShopConversationSerializer, ChatMessageSerializer, StartConversationSerializer,
)
from ..pagination import StandardPagination
from ezygrocery.services.messenger_service import can_start_shop_conversation


def _get_conversation_for_user(user, conversation_id):
    conv = ShopConversation.objects.select_related('shop', 'customer').filter(pk=conversation_id).first()
    if not conv:
        return None
    if conv.customer_id == conv.shop.owner_id:
        return None
    if conv.customer_id == user.id:
        return conv
    if conv.shop.owner_id == user.id:
        return conv
    return None


class StartConversationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = StartConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shop = Shop.objects.filter(
            pk=serializer.validated_data['shop_id'], is_active=True,
        ).first()
        if not shop:
            return error_response('Shop not found', code='not_found', status_code=404)
        if not can_start_shop_conversation(request.user, shop):
            return error_response('Cannot message this shop', code='forbidden', status_code=403)
        conv, _ = ShopConversation.objects.get_or_create(shop=shop, customer=request.user)
        return success_response(
            ShopConversationSerializer(conv, context={'request': request}).data,
            status_code=status.HTTP_201_CREATED,
        )


class ConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop_id = request.query_params.get('shop_id') or request.headers.get('X-Shop-Id')
        if shop_id:
            shop = Shop.objects.filter(pk=shop_id, owner=request.user, is_active=True).first()
            if not shop:
                return error_response('Shop not found', code='not_found', status_code=404)
            qs = ShopConversation.objects.filter(shop=shop)
        else:
            qs = ShopConversation.objects.filter(customer=request.user)
        qs = qs.select_related('shop', 'customer').order_by('-updated_at')[:50]
        data = ShopConversationSerializer(qs, many=True, context={'request': request}).data
        return success_response(data)


class ConversationMessagesView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardPagination

    def get(self, request, pk):
        conv = _get_conversation_for_user(request.user, pk)
        if not conv:
            return error_response('Conversation not found', code='not_found', status_code=404)
        qs = ChatMessage.objects.filter(conversation=conv).select_related('sender').order_by('created_at')
        since_id = request.query_params.get('since_id', '')
        if since_id.isdigit():
            # Polling fallback (D2): WebSockets don't run on Passenger, so clients
            # poll ?since_id=<last id> every few seconds for new messages only.
            new = list(qs.filter(id__gt=int(since_id))[:100])
            ChatMessage.objects.filter(id__in=[m.id for m in new], is_read=False).exclude(
                sender=request.user,
            ).update(is_read=True)
            return success_response(ChatMessageSerializer(new, many=True, context={'request': request}).data)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = ChatMessageSerializer(page, many=True, context={'request': request})
        ChatMessage.objects.filter(conversation=conv, is_read=False).exclude(
            sender=request.user,
        ).update(is_read=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, pk):
        conv = _get_conversation_for_user(request.user, pk)
        if not conv:
            return error_response('Conversation not found', code='not_found', status_code=404)
        body = (request.data.get('body') or '').strip()
        if not body:
            return error_response('Message body is required', code='validation_error')
        msg = ChatMessage.objects.create(conversation=conv, sender=request.user, body=body)
        ShopConversation.objects.filter(pk=conv.pk).update(updated_at=timezone.now())
        return success_response(
            ChatMessageSerializer(msg, context={'request': request}).data,
            status_code=status.HTTP_201_CREATED,
        )


class ShopAvailableMasterProductsView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def get(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)

        linked_ids = set(shop.shop_products.values_list('master_product_id', flat=True))
        exclude_linked = request.query_params.get('exclude_linked', '1') not in ('0', 'false', 'no')

        if exclude_linked:
            qs = shop.get_available_master_products().select_related('category')
        else:
            qs = MasterProduct.objects.filter(is_active=True).select_related('category')

        q = request.query_params.get('q')
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(brand__icontains=q) | Q(sku__icontains=q))
        category = request.query_params.get('category')
        if category:
            qs = qs.filter(category__slug=category)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        from ..serializers.shop_catalog import MasterProductCatalogSerializer
        serializer = MasterProductCatalogSerializer(
            page, many=True, context={'linked_ids': linked_ids},
        )
        return paginator.get_paginated_response(serializer.data)


class ShopBulkLinkProductsView(ShopContextMixin, APIView):
    permission_classes = [IsAuthenticated, IsShopOwner]

    def post(self, request):
        shop = self.get_active_shop()
        if not shop:
            return error_response('No shop found for this owner', code='no_shop', status_code=404)
        from ..serializers.shop_catalog import BulkLinkProductsSerializer
        from ..serializers.common import ShopProductSerializer
        serializer = BulkLinkProductsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = []
        skipped = 0
        for item in serializer.validated_data['items']:
            master = MasterProduct.objects.filter(
                pk=item['master_product_id'], is_active=True,
            ).first()
            if not master:
                skipped += 1
                continue
            if ShopProduct.objects.filter(shop=shop, master_product=master).exists():
                skipped += 1
                continue
            selling = item.get('selling_price')
            if selling in (None, ''):
                selling = master.mrp
            cost = item.get('cost_price')
            if cost in (None, ''):
                cost = selling * Decimal('0.70')
            product = ShopProduct.objects.create(
                shop=shop,
                master_product=master,
                selling_price=selling,
                cost_price=cost,
                stock=item.get('stock', 10),
                is_active=True,
            )
            created.append(ShopProductSerializer(product).data)
        return success_response(
            {'created': created, 'created_count': len(created), 'skipped_count': skipped},
            message=f'{len(created)} product(s) linked',
            status_code=status.HTTP_201_CREATED,
        )
