from decimal import Decimal

from django.db import transaction

from ezygrocery.models import Cart, CartItem, ShopProduct
from ezygrocery.qty_utils import (
    normalize_quantity,
    product_qty_context,
    quantity_exceeds_stock,
    to_decimal,
)


class CartService:
    @staticmethod
    def get_or_create_cart(user):
        return Cart.for_user(user)

    @staticmethod
    def get_cart_items(cart):
        return cart.items.select_related(
            'shop_product',
            'shop_product__shop',
            'shop_product__master_product',
        ).all()

    @classmethod
    def _product_rules(cls, shop_product):
        return product_qty_context(shop_product.master_product)

    @classmethod
    def _normalize_for_product(cls, shop_product, quantity):
        rules = cls._product_rules(shop_product)
        return normalize_quantity(
            quantity,
            sale_mode=rules['sale_mode'],
            min_order_qty=rules['min_order_qty'],
            qty_step=rules['qty_step'],
        )

    @classmethod
    def add_item(cls, user, shop_product_id, quantity=1):
        shop_product = ShopProduct.objects.available().select_related('master_product').filter(
            id=shop_product_id,
        ).first()
        if not shop_product:
            raise ValueError('Product not found')

        quantity = cls._normalize_for_product(shop_product, quantity)
        if quantity_exceeds_stock(quantity, shop_product.stock):
            raise ValueError(f'Only {shop_product.stock} items in stock')

        cart = cls.get_or_create_cart(user)
        with transaction.atomic():
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart,
                shop_product=shop_product,
                defaults={'quantity': quantity},
            )
            if not created:
                new_qty = cls._normalize_for_product(
                    shop_product,
                    to_decimal(cart_item.quantity) + quantity,
                )
                if quantity_exceeds_stock(new_qty, shop_product.stock):
                    raise ValueError(f'Only {shop_product.stock} items in stock')
                cart_item.quantity = new_qty
                cart_item.save()
        return cart_item

    @classmethod
    def update_item(cls, user, item_id, quantity):
        cart = cls.get_or_create_cart(user)
        cart_item = CartItem.objects.filter(id=item_id, cart=cart).select_related(
            'shop_product__master_product',
        ).first()
        if not cart_item:
            raise ValueError('Cart item not found')

        qty = to_decimal(quantity)
        if qty <= 0:
            cart_item.delete()
            return None

        quantity = cls._normalize_for_product(cart_item.shop_product, qty)
        if quantity_exceeds_stock(quantity, cart_item.shop_product.stock):
            raise ValueError(f'Only {cart_item.shop_product.stock} items in stock')

        cart_item.quantity = quantity
        cart_item.save()
        return cart_item

    @classmethod
    def remove_item(cls, user, item_id):
        cart = cls.get_or_create_cart(user)
        cart_item = CartItem.objects.filter(id=item_id, cart=cart).first()
        if not cart_item:
            raise ValueError('Cart item not found')
        cart_item.delete()

    @classmethod
    def clear_cart(cls, user):
        cart = cls.get_or_create_cart(user)
        cart.items.all().delete()

    @classmethod
    def get_summary(cls, user):
        cart = cls.get_or_create_cart(user)
        total_items = cart.total_items
        return {
            'cart_count': float(total_items) if total_items is not None else 0,
            'cart_total': float(cart.total_price),
        }
