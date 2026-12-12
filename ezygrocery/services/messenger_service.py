"""Role-based contact discovery and unified inbox for messenger."""

from django.contrib.auth import get_user_model
from django.db.models import Q

from ezygrocery.models import Customer, Shop, Rider, Order, ShopConversation, DirectConversation

User = get_user_model()

ROLE_CUSTOMER = 'customer'
ROLE_SHOP_OWNER = 'shop_owner'
ROLE_RIDER = 'rider'
ROLE_ALL = 'all'

# Shop-owner inbox tabs
TAB_CUSTOMERS = 'customers'
TAB_DELIVERY = 'delivery'
TAB_DOKANDAR = 'dokandar'
TAB_ALL = 'all'

# Customer / rider tabs
TAB_DOKANDAR_CUSTOMER = 'dokandar'
TAB_DELIVERY_CUSTOMER = 'delivery'


def user_has_role(user, role):
    if role == ROLE_CUSTOMER:
        return Customer.objects.filter(user=user).exists()
    if role == ROLE_SHOP_OWNER:
        return Shop.objects.filter(owner=user, is_active=True).exists()
    if role == ROLE_RIDER:
        return Rider.objects.filter(user=user, is_active=True).exists()
    return False


def get_user_role_labels(user):
    roles = []
    if user.is_superuser:
        roles.append('superuser')
    if Customer.objects.filter(user=user).exists():
        roles.append(ROLE_CUSTOMER)
    if Shop.objects.filter(owner=user, is_active=True).exists():
        roles.append(ROLE_SHOP_OWNER)
    if Rider.objects.filter(user=user, is_active=True).exists():
        roles.append(ROLE_RIDER)
    return roles


def get_primary_role_label(user):
    if user.is_superuser:
        return 'superuser'
    if Shop.objects.filter(owner=user, is_active=True).exists():
        return ROLE_SHOP_OWNER
    if Rider.objects.filter(user=user, is_active=True).exists():
        return ROLE_RIDER
    if Customer.objects.filter(user=user).exists():
        return ROLE_CUSTOMER
    return None


def _owned_shops(user):
    return Shop.objects.filter(owner=user, is_active=True)


def _active_shop_for_user(user, shop_id=None):
    if shop_id:
        return _owned_shops(user).filter(pk=shop_id).first()
    return _owned_shops(user).first()


def _contact_role_filter(qs, role_tab):
    if role_tab == ROLE_CUSTOMER:
        return qs.filter(customer_profile__isnull=False)
    if role_tab == ROLE_SHOP_OWNER:
        return qs.filter(shops__is_active=True)
    if role_tab == ROLE_RIDER:
        return qs.filter(rider_profile__is_active=True)
    return qs


def get_allowed_contact_ids(user, shop_id=None):
    """Return set of user IDs the requester may message directly, or None for superuser."""
    if user.is_superuser:
        return None

    allowed = set()
    owned = _owned_shops(user)
    active_shop = _active_shop_for_user(user, shop_id) if owned.exists() else None

    if Customer.objects.filter(user=user).exists():
        allowed.update(
            User.objects.filter(shops__orders__user=user).values_list('id', flat=True)
        )
        allowed.update(
            User.objects.filter(shops__conversations__customer=user).values_list('id', flat=True)
        )
        allowed.update(
            User.objects.filter(
                rider_profile__orders__user=user,
                rider_profile__orders__rider__isnull=False,
            ).values_list('id', flat=True)
        )

    if owned.exists():
        shops_qs = owned.filter(pk=active_shop.pk) if active_shop else owned
        allowed.update(
            User.objects.filter(order__shop__in=shops_qs).values_list('id', flat=True)
        )
        allowed.update(
            User.objects.filter(shop_conversations__shop__in=shops_qs).values_list('id', flat=True)
        )
        # Riders who delivered for owned shop(s) only — not all platform riders
        allowed.update(
            User.objects.filter(
                rider_profile__orders__shop__in=shops_qs,
                rider_profile__orders__rider__isnull=False,
            ).values_list('id', flat=True)
        )
        # Other shop owners on the platform
        allowed.update(
            User.objects.filter(shops__is_active=True).exclude(id=user.id).values_list('id', flat=True)
        )

    rider = Rider.objects.filter(user=user, is_active=True).first()
    if rider:
        allowed.update(
            User.objects.filter(order__rider=rider).values_list('id', flat=True)
        )
        allowed.update(
            User.objects.filter(shops__orders__rider=rider).values_list('id', flat=True)
        )

    allowed.discard(user.id)
    return allowed


def can_message_user(sender, target, shop_id=None):
    if sender.id == target.id:
        return False
    if sender.is_superuser:
        return True
    allowed = get_allowed_contact_ids(sender, shop_id=shop_id)
    if allowed is None:
        return True
    return target.id in allowed


def can_start_shop_conversation(user, shop):
    """Any logged-in user may start inquiry chat with an active shop."""
    if not user.is_authenticated or not shop or not shop.is_active:
        return False
    if shop.owner_id == user.id:
        return False
    return True


def get_contact_users(user, role_tab=None, search=None, shop_id=None):
    qs = User.objects.filter(is_active=True).exclude(id=user.id)

    allowed = get_allowed_contact_ids(user, shop_id=shop_id)
    if allowed is not None:
        qs = qs.filter(id__in=allowed)

    if role_tab in (ROLE_CUSTOMER, ROLE_SHOP_OWNER, ROLE_RIDER):
        qs = _contact_role_filter(qs, role_tab)

    if search:
        qs = qs.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(shops__name__icontains=search)
        )

    return qs.select_related('customer_profile', 'rider_profile').prefetch_related('shops').distinct()


def get_conversation_for_users(user, other_user_id, shop_id=None):
    if other_user_id == user.id:
        return None
    other = User.objects.filter(pk=other_user_id, is_active=True).first()
    if not other or not can_message_user(user, other, shop_id=shop_id):
        return None
    return DirectConversation.between(user, other)


def user_can_access_direct_conversation(user, conversation_id):
    if user.is_superuser:
        conv = DirectConversation.objects.filter(pk=conversation_id).first()
    else:
        conv = DirectConversation.objects.filter(pk=conversation_id).first()
        if not conv or not conv.involves(user):
            return None
    if conv and conv.user_a_id == conv.user_b_id:
        return None
    return conv


def _serialize_message_preview(msg, request_user):
    if not msg:
        return None
    return {
        'id': msg.id,
        'body': msg.body,
        'sender_id': msg.sender_id,
        'is_mine': msg.sender_id == request_user.id,
        'created_at': msg.created_at.isoformat() if msg.created_at else None,
    }


def _shop_threads_for_owner(user, shop, search=None):
    if not shop:
        return []
    threads = []
    seen_customer_ids = set()

    qs = ShopConversation.objects.filter(shop=shop).select_related('shop', 'customer')
    if search:
        qs = qs.filter(
            Q(customer__first_name__icontains=search)
            | Q(customer__last_name__icontains=search)
            | Q(customer__email__icontains=search)
        )
    for conv in qs.order_by('-updated_at')[:100]:
        customer = conv.customer
        if customer.id == user.id:
            continue
        last = conv.messages.select_related('sender').order_by('-created_at').first()
        unread = conv.messages.filter(is_read=False).exclude(sender=user).count()
        display = customer.get_full_name().strip() or customer.email
        seen_customer_ids.add(customer.id)
        threads.append({
            'thread_type': 'shop',
            'thread_id': conv.id,
            'shop_id': shop.id,
            'shop_name': shop.name,
            'other_user_id': customer.id,
            'display_name': display,
            'role': ROLE_CUSTOMER,
            'last_message': _serialize_message_preview(last, user),
            'unread_count': unread,
            'updated_at': (conv.updated_at or conv.created_at).isoformat(),
        })

    order_customers = User.objects.filter(order__shop=shop).exclude(id=user.id).distinct()
    if search:
        order_customers = order_customers.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
        )
    for customer in order_customers.exclude(id__in=seen_customer_ids)[:50]:
        display = customer.get_full_name().strip() or customer.email
        threads.append({
            'thread_type': 'shop',
            'thread_id': None,
            'shop_id': shop.id,
            'shop_name': shop.name,
            'other_user_id': customer.id,
            'display_name': display,
            'role': ROLE_CUSTOMER,
            'last_message': None,
            'unread_count': 0,
            'updated_at': '',
        })
    return threads


def _shop_threads_for_customer(user, search=None):
    qs = ShopConversation.objects.filter(customer=user).select_related('shop', 'customer')
    if search:
        qs = qs.filter(
            Q(shop__name__icontains=search)
            | Q(shop__owner__first_name__icontains=search)
            | Q(shop__owner__last_name__icontains=search)
        )
    threads = []
    for conv in qs.order_by('-updated_at')[:100]:
        last = conv.messages.select_related('sender').order_by('-created_at').first()
        unread = conv.messages.filter(is_read=False).exclude(sender=user).count()
        shop = conv.shop
        owner = shop.owner
        if owner and owner.id == user.id:
            continue
        display = shop.name
        threads.append({
            'thread_type': 'shop',
            'thread_id': conv.id,
            'shop_id': shop.id,
            'shop_name': shop.name,
            'other_user_id': owner.id if owner else None,
            'display_name': display,
            'role': ROLE_SHOP_OWNER,
            'last_message': _serialize_message_preview(last, user),
            'unread_count': unread,
            'updated_at': (conv.updated_at or conv.created_at).isoformat(),
        })
    return threads


def _direct_threads_for_users(user, contact_users):
    threads = []
    conv_map = {}
    for conv in DirectConversation.objects.filter(user_a=user).select_related('user_a', 'user_b'):
        conv_map[conv.user_b_id] = conv
    for conv in DirectConversation.objects.filter(user_b=user).select_related('user_a', 'user_b'):
        conv_map[conv.user_a_id] = conv

    for u in contact_users:
        if u.id == user.id:
            continue
        conv = conv_map.get(u.id)
        last = conv.messages.select_related('sender').order_by('-created_at').first() if conv else None
        unread = 0
        if conv:
            unread = conv.messages.filter(is_read=False).exclude(sender=user).count()
        display = u.get_full_name().strip() or u.email
        shop = u.shops.filter(is_active=True).first()
        threads.append({
            'thread_type': 'direct',
            'thread_id': conv.id if conv else None,
            'shop_id': None,
            'shop_name': shop.name if shop else None,
            'other_user_id': u.id,
            'display_name': display,
            'role': get_primary_role_label(u) or 'user',
            'last_message': _serialize_message_preview(last, user),
            'unread_count': unread,
            'updated_at': (
                conv.updated_at.isoformat() if conv and conv.updated_at
                else (last.created_at.isoformat() if last else '')
            ),
        })
    return threads


def get_inbox_threads(user, tab=None, search=None, shop_id=None):
    """
    Build unified inbox for role-based tabs.
    tab values: customers, delivery, dokandar, all (shop owner)
                 dokandar, delivery (customer)
                 customer, dokandar (rider)
    """
    search = (search or '').strip() or None
    threads = []
    is_owner = Shop.objects.filter(owner=user, is_active=True).exists()
    is_customer = Customer.objects.filter(user=user).exists()
    is_rider = Rider.objects.filter(user=user, is_active=True).exists()
    active_shop = _active_shop_for_user(user, shop_id) if is_owner else None

    if is_owner:
        effective_tab = tab or TAB_CUSTOMERS
        if effective_tab == TAB_CUSTOMERS:
            threads.extend(_shop_threads_for_owner(user, active_shop, search))
        elif effective_tab == TAB_DELIVERY:
            users = get_contact_users(user, role_tab=ROLE_RIDER, search=search, shop_id=shop_id)
            threads.extend(_direct_threads_for_users(user, users))
        elif effective_tab == TAB_DOKANDAR:
            users = get_contact_users(user, role_tab=ROLE_SHOP_OWNER, search=search, shop_id=shop_id)
            users = users.exclude(id=user.id)
            threads.extend(_direct_threads_for_users(user, users))
        elif effective_tab == TAB_ALL:
            threads.extend(_shop_threads_for_owner(user, active_shop, search))
            users = get_contact_users(user, search=search, shop_id=shop_id)
            direct = _direct_threads_for_users(user, users)
            existing_shop_users = {t['other_user_id'] for t in threads if t.get('other_user_id')}
            for d in direct:
                if d['other_user_id'] not in existing_shop_users:
                    threads.append(d)
        else:
            threads.extend(_shop_threads_for_owner(user, active_shop, search))

    elif is_customer:
        effective_tab = tab or TAB_DOKANDAR_CUSTOMER
        if effective_tab == TAB_DOKANDAR_CUSTOMER:
            threads.extend(_shop_threads_for_customer(user, search))
            owner_ids_with_shop = {t['other_user_id'] for t in threads}
            users = get_contact_users(user, role_tab=ROLE_SHOP_OWNER, search=search)
            for u in users:
                if u.id not in owner_ids_with_shop:
                    threads.extend(_direct_threads_for_users(user, [u]))
        elif effective_tab == TAB_DELIVERY_CUSTOMER:
            users = get_contact_users(user, role_tab=ROLE_RIDER, search=search)
            threads.extend(_direct_threads_for_users(user, users))
        else:
            threads.extend(_shop_threads_for_customer(user, search))

    elif is_rider:
        effective_tab = tab or ROLE_CUSTOMER
        if effective_tab == ROLE_CUSTOMER:
            users = get_contact_users(user, role_tab=ROLE_CUSTOMER, search=search)
            threads.extend(_direct_threads_for_users(user, users))
        elif effective_tab == TAB_DOKANDAR:
            users = get_contact_users(user, role_tab=ROLE_SHOP_OWNER, search=search)
            threads.extend(_direct_threads_for_users(user, users))
        else:
            users = get_contact_users(user, search=search)
            threads.extend(_direct_threads_for_users(user, users))

    elif user.is_superuser:
        users = User.objects.filter(is_active=True).exclude(id=user.id)[:50]
        threads.extend(_direct_threads_for_users(user, users))

    threads.sort(key=lambda t: t.get('updated_at') or '', reverse=True)
    return [t for t in threads[:100] if t.get('other_user_id') != user.id]


def start_inbox_thread(user, thread_type, shop_id=None, user_id=None):
    if thread_type == 'shop':
        shop = Shop.objects.filter(pk=shop_id, is_active=True).first() if shop_id else None
        if not shop:
            return None, 'shop_id is required'

        owned = _owned_shops(user).filter(pk=shop.id).exists()
        if owned and user_id:
            if user_id == user.id:
                return None, 'Cannot message yourself'
            customer = User.objects.filter(pk=user_id, is_active=True).first()
            if not customer:
                return None, 'Customer not found'
            allowed = get_allowed_contact_ids(user, shop_id=shop.id)
            if allowed is not None and customer.id not in allowed:
                return None, 'Cannot message this customer'
            conv, _ = ShopConversation.objects.get_or_create(shop=shop, customer=customer)
            return {
                'thread_type': 'shop',
                'thread_id': conv.id,
                'shop_id': shop.id,
                'shop_name': shop.name,
                'other_user_id': customer.id,
            }, None

        if not can_start_shop_conversation(user, shop):
            return None, 'Cannot start shop conversation'
        conv, _ = ShopConversation.objects.get_or_create(shop=shop, customer=user)
        return {
            'thread_type': 'shop',
            'thread_id': conv.id,
            'shop_id': shop.id,
            'shop_name': shop.name,
        }, None

    if thread_type == 'direct':
        if not user_id:
            return None, 'user_id is required'
        if user_id == user.id:
            return None, 'Cannot message yourself'
        conv = get_conversation_for_users(user, user_id, shop_id=shop_id)
        if not conv:
            other = User.objects.filter(pk=user_id, is_active=True).first()
            if not other or not can_message_user(user, other, shop_id=shop_id):
                return None, 'Cannot message this user'
            conv = DirectConversation.between(user, other)
        return {
            'thread_type': 'direct',
            'thread_id': conv.id,
            'other_user_id': user_id,
        }, None

    return None, 'Invalid thread_type'
