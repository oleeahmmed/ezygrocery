import secrets
import uuid
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from ezygrocery.models import (
    Order, OrderItem, Customer, Moholla, Coupon, Payment, Notification, Rider, ShopProduct,
    order_link,
)
from ezygrocery.qty_utils import line_weight_kg

from .cart_service import CartService
from .delivery_service import DeliveryService


def _notify_order_created(order):
    """Notify shop owner and active riders about a new order."""
    shop = order.shop
    if shop.owner_id:
        Notification.objects.create(
            recipient=shop.owner,
            notification_type='new_order',
            title=f'New order #{order.order_number}',
            message=f'{order.full_name} placed an order — {order.total_amount} BDT',
            order=order,
            shop=shop,
            link_url=order_link(order, 'shop'),
        )
    if order.user_id:
        Notification.objects.create(
            recipient=order.user,
            notification_type='order_confirmed',
            title=f'Order placed #{order.order_number}',
            message=f'Your order at {shop.name} was received.',
            order=order,
            shop=shop,
            link_url=order_link(order, 'customer'),
        )
    for rider in Rider.objects.serving(shop.moholla_id).select_related('user')[:20]:
        Notification.objects.create(
            recipient=rider.user,
            notification_type='new_order',
            title=f'Delivery available #{order.order_number}',
            message=f'New order from {shop.name} — {order.address[:80] if order.address else "see details"}',
            order=order,
            shop=shop,
            link_url=order_link(order, 'rider'),
        )


class OrderService:
    @staticmethod
    def generate_order_number():
        """EZ + date + 6 random chars, e.g. EZ261212K7M2QX (M4).

        secrets (not random) so numbers can't be predicted; retried until unused.
        Ambiguous characters (0/O, 1/I) are left out so customers can read it out.
        """
        alphabet = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
        prefix = 'EZ' + timezone.localdate().strftime('%y%m%d')
        while True:
            number = prefix + ''.join(secrets.choice(alphabet) for _ in range(6))
            if not Order.objects.filter(order_number=number).exists():
                return number

    @staticmethod
    def _apply_coupon(code, subtotal):
        """Validate and consume one coupon use. Must run inside transaction.atomic()."""
        if not code:
            return Decimal('0'), ''
        coupon = Coupon.objects.select_for_update().filter(code__iexact=code.strip()).first()
        if not coupon or not coupon.is_valid():
            raise ValueError('Invalid or expired coupon code')
        discount = min(Decimal(str(coupon.calculate_discount(subtotal))), subtotal)
        if discount <= 0:
            raise ValueError('Coupon does not apply to this order amount')
        # Conditional update so two checkouts can't both take the last allowed use.
        limit_ok = Coupon.objects.filter(pk=coupon.pk)
        if coupon.usage_limit:
            limit_ok = limit_ok.filter(used_count__lt=coupon.usage_limit)
        if not limit_ok.update(used_count=F('used_count') + 1):
            raise ValueError('Coupon usage limit reached')
        return discount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP), coupon.code

    @staticmethod
    def _split_discount(total_discount, shop_subtotals):
        """Split a discount across shops in proportion to each shop's subtotal (M3)."""
        if not total_discount:
            return {shop_id: Decimal('0') for shop_id in shop_subtotals}
        cart_subtotal = sum(shop_subtotals.values())
        shares, remaining = {}, total_discount
        ids = list(shop_subtotals)
        for shop_id in ids[:-1]:
            share = (total_discount * shop_subtotals[shop_id] / cart_subtotal).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP,
            )
            shares[shop_id] = share
            remaining -= share
        shares[ids[-1]] = remaining
        return shares

    @staticmethod
    def _release_coupon_if_checkout_cancelled(order):
        """Give a coupon use back when every order of its checkout is cancelled."""
        if not order.coupon_code:
            return
        if order.checkout_ref and Order.objects.filter(
            checkout_ref=order.checkout_ref,
        ).exclude(status='cancelled').exclude(pk=order.pk).exists():
            return
        Coupon.objects.filter(code__iexact=order.coupon_code, used_count__gt=0).update(
            used_count=F('used_count') - 1,
        )

    @classmethod
    def checkout(cls, user, checkout_data):
        cart = CartService.get_or_create_cart(user)
        cart_items = list(CartService.get_cart_items(cart))
        if not cart_items:
            raise ValueError('Cart is empty')

        full_name = checkout_data['full_name']
        phone = checkout_data['phone']
        email = checkout_data.get('email', user.email or '')
        address = checkout_data['address']
        special_instructions = checkout_data.get('special_instructions', '')
        payment_method = checkout_data.get('payment_method', 'cod')
        coupon_code = checkout_data.get('coupon_code', '')
        customer_latitude = checkout_data.get('latitude')
        customer_longitude = checkout_data.get('longitude')
        delivery_distance_km = checkout_data.get('delivery_distance_km')
        moholla_id = checkout_data.get('moholla_id')

        moholla = None
        if moholla_id:
            moholla = Moholla.objects.filter(id=moholla_id, is_active=True).first()

        orders_created = []
        checkout_ref = uuid.uuid4().hex
        with transaction.atomic():
            # M1: lock the products (fixed order avoids deadlocks) and use fresh price/stock.
            locked = {
                sp.id: sp for sp in ShopProduct.objects.select_for_update(of=('self',))
                .select_related('shop', 'master_product')
                .filter(id__in=sorted({i.shop_product_id for i in cart_items}))
            }
            shop_items = {}
            for item in cart_items:
                sp = locked.get(item.shop_product_id)
                if not sp or not sp.is_active:
                    raise ValueError(f'{item.shop_product.master_product.name} is no longer available')
                if not sp.shop.can_sell:
                    raise ValueError(f'{sp.shop.name} is not taking orders right now')
                if item.quantity > sp.stock:
                    raise ValueError(f'Insufficient stock for {sp.master_product.name}')
                item.shop_product = sp
                shop_items.setdefault(sp.shop_id, {'shop': sp.shop, 'items': []})['items'].append(item)

            shop_subtotals = {
                shop_id: sum(i.shop_product.final_price * i.quantity for i in data['items'])
                for shop_id, data in shop_items.items()
            }
            DeliveryService.check_minimum_order(sum(shop_subtotals.values()))
            # M2: coupon is consumed inside the transaction, so a failed checkout rolls it back.
            total_discount, applied_coupon = cls._apply_coupon(
                coupon_code, sum(shop_subtotals.values()),
            )
            shop_discounts = cls._split_discount(total_discount, shop_subtotals)

            for shop_id, data in shop_items.items():
                shop_subtotal = shop_subtotals[shop_id]
                shop_discount = shop_discounts[shop_id]
                shop_weight = float(sum(
                    line_weight_kg(
                        i.quantity,
                        i.shop_product.master_product.sale_mode,
                        i.shop_product.master_product.weight_kg,
                    )
                    for i in data['items']
                ))

                order = Order.objects.create(
                    user=user,
                    shop=data['shop'],
                    moholla=moholla or data['shop'].moholla,
                    order_number=cls.generate_order_number(),
                    checkout_ref=checkout_ref,
                    total_amount=Decimal('0.00'),
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    address=address,
                    delivery_charge=Decimal('0.00'),
                    special_instructions=special_instructions,
                    payment_method=payment_method,
                    payment_status='pending' if payment_method != 'cod' else 'pending',
                    coupon_code=applied_coupon,
                    discount_amount=shop_discount,
                    customer_latitude=Decimal(str(customer_latitude)) if customer_latitude else None,
                    customer_longitude=Decimal(str(customer_longitude)) if customer_longitude else None,
                )

                for cart_item in data['items']:
                    OrderItem.objects.create(
                        order=order,
                        shop_product=cart_item.shop_product,
                        quantity=cart_item.quantity,
                        price=cart_item.shop_product.final_price,
                    )
                    cart_item.shop_product.decrement_stock(cart_item.quantity)

                delivery_kwargs = {
                    'items_subtotal': float(shop_subtotal - shop_discount),
                    'weight_kg': shop_weight,
                }
                if customer_latitude and customer_longitude:
                    delivery = DeliveryService.calculate(
                        data['shop'],
                        customer_latitude,
                        customer_longitude,
                        **delivery_kwargs,
                    )
                elif delivery_distance_km is not None:
                    delivery = DeliveryService.calculate(
                        data['shop'],
                        distance_km=delivery_distance_km,
                        **delivery_kwargs,
                    )
                else:
                    raise ValueError(
                        'Delivery GPS location is required. Enable location on checkout.'
                    )

                order.apply_delivery_breakdown(delivery)

                items_total = order.get_items_total()
                order.total_amount = items_total - shop_discount + order.delivery_charge + (order.additional_charge or Decimal('0'))
                order.save()

                Payment.objects.create(
                    order=order,
                    method=payment_method,
                    amount=order.total_amount,
                    status='pending',
                    transaction_id='',
                )

                _notify_order_created(order)
                orders_created.append(order)

            CartService.clear_cart(user)

            if customer_latitude and customer_longitude:
                customer, _ = Customer.objects.get_or_create(
                    user=user, defaults={'phone': phone or ''}
                )
                customer.latitude = Decimal(str(customer_latitude))
                customer.longitude = Decimal(str(customer_longitude))
                if address:
                    customer.address = address
                if phone:
                    customer.phone = phone
                if moholla:
                    customer.default_moholla = moholla
                customer.save()

        return orders_created

    @classmethod
    def update_order_delivery_weight(cls, order, total_weight_kg):
        """Recalculate delivery charges when shop confirms package weight."""
        if order.status not in ('pending', 'processing'):
            raise ValueError('Cannot update delivery for this order status')
        distance_km = float(order.delivery_distance) if order.delivery_distance else None
        items_subtotal = float(order.get_items_total() - (order.discount_amount or 0))
        delivery = DeliveryService.calculate(
            order.shop,
            customer_lat=order.customer_latitude,
            customer_lng=order.customer_longitude,
            items_subtotal=items_subtotal,
            weight_kg=float(total_weight_kg),
            distance_km=distance_km,
        )
        order.apply_delivery_breakdown(delivery)
        order.total_amount = (
            order.get_items_total()
            - (order.discount_amount or Decimal('0'))
            + order.delivery_charge
            + (order.additional_charge or Decimal('0'))
        )
        order.save()
        if order.user_id:
            Notification.objects.create(
                recipient=order.user,
                notification_type='order_processing',
                title=f'Order #{order.order_number} delivery updated',
                message=f'Confirmed weight {total_weight_kg} kg — delivery charge {order.delivery_charge} BDT',
                order=order,
                shop=order.shop,
                link_url=order_link(order, 'customer'),
            )
        return order

    @classmethod
    def assign_rider(cls, order, rider, *, by='shop'):
        """
        Assign a rider to an order.

        by='shop' | 'rider' — sets status to shipped (pending/processing only, no existing rider)
        by='admin' — override: can reassign; pending orders move to processing
        """
        if not rider.is_active:
            raise ValueError('Rider is not active')
        if order.status in ('delivered', 'cancelled'):
            raise ValueError('Cannot assign rider to this order')

        allow_override = by == 'admin'

        if order.rider_id and not allow_override:
            raise ValueError('Order already has a rider assigned')

        if by == 'rider':
            if order.status != 'processing':
                raise ValueError('Order not available for acceptance')
        elif by == 'shop':
            if order.status not in ('pending', 'processing'):
                raise ValueError('Cannot assign rider at this order status')
        elif by != 'admin':
            raise ValueError('Invalid assignment source')

        order.rider = rider
        update_fields = ['rider', 'updated_at']

        if by in ('shop', 'rider'):
            order.status = 'shipped'
            order.expected_delivery_time = timezone.now() + timezone.timedelta(hours=1)
            update_fields.extend(['status', 'expected_delivery_time'])
        elif order.status == 'pending':
            order.status = 'processing'
            update_fields.append('status')

        order.save(update_fields=update_fields)
        return order

    @classmethod
    def assign_rider_by_id(cls, order_id, rider, *, by='shop'):
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            return cls.assign_rider(order, rider, by=by)

    # M6: allowed status moves per actor. delivered/cancelled are final.
    STATUS_TRANSITIONS = {
        'shop': {
            'pending': {'processing', 'cancelled'},
            'processing': {'shipped', 'cancelled'},
            'shipped': {'delivered'},
        },
        'rider': {
            'processing': {'shipped', 'delivered'},
            'shipped': {'delivered'},
        },
        'customer': {
            'pending': {'cancelled'},
            'processing': {'cancelled'},
        },
        'admin': {
            'pending': {'processing', 'shipped', 'delivered', 'cancelled'},
            'processing': {'pending', 'shipped', 'delivered', 'cancelled'},
            'shipped': {'processing', 'delivered', 'cancelled'},
        },
    }

    @classmethod
    def change_status(cls, order, new_status, *, by, reason=''):
        """The only place an order's status should change. Locks the order row."""
        allowed_by_actor = cls.STATUS_TRANSITIONS.get(by)
        if allowed_by_actor is None:
            raise ValueError('Invalid status change source')
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order.pk)
            if new_status == order.status:
                return order
            if new_status not in allowed_by_actor.get(order.status, set()):
                raise ValueError(f'Cannot change order from {order.status} to {new_status}')

            update_fields = ['status', 'updated_at']
            if new_status == 'cancelled':
                for item in order.items.select_related('shop_product'):
                    item.shop_product.increment_stock(item.quantity)
                cls._release_coupon_if_checkout_cancelled(order)
                order.cancellation_reason = reason or order.cancellation_reason
                update_fields.append('cancellation_reason')
                if order.payment_status == 'pending':
                    order.payment_status = 'failed'
                    update_fields.append('payment_status')
                    order.payments.filter(status='pending').update(status='failed')
            elif new_status == 'delivered':
                order.actual_delivery_time = timezone.now()
                update_fields.append('actual_delivery_time')
                if order.payment_method == 'cod' and order.payment_status == 'pending':
                    order.payment_status = 'completed'  # cash collected on delivery
                    update_fields.append('payment_status')
                    order.payments.filter(status='pending').update(status='completed')

            order.status = new_status
            order.save(update_fields=update_fields)
        return order

    @classmethod
    def cancel_order(cls, order, user, reason=''):
        if order.user != user:
            raise ValueError('Not allowed to cancel this order')
        return cls.change_status(order, 'cancelled', by='customer', reason=reason)
