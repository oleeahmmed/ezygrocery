from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from ezygrocery.models import (
    Moholla, Shop, Category, MasterProduct, ShopProduct,
    Customer, Cart, CartItem, Order, Rider, DistanceSlab, WeightSlab, StoreSettings,
)

User = get_user_model()


class APITestBase(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # cached StoreSettings must not leak between tests
        self.client = APIClient()
        self.moholla = Moholla.objects.create(
            name='Test Moholla', slug='test-moholla', area_code='TM01', is_active=True
        )
        self.category = Category.objects.create(name='Grocery', slug='grocery', is_active=True)
        self.master_product = MasterProduct.objects.create(
            name='Rice', slug='rice', sku='RICE001', category=self.category,
            description='Test rice', mrp=Decimal('100.00'), is_active=True,
            weight_kg=Decimal('1.000'),
        )
        self.shop_owner = User.objects.create(
            email='owner@test.com', first_name='Owner',
        )
        self.shop_owner.set_password('pass12345')
        self.shop_owner.save()
        self.shop = Shop.objects.create(
            name='Test Shop', slug='test-shop', owner=self.shop_owner,
            moholla=self.moholla, address='Test address', phone='01700000001',
            latitude=Decimal('23.8103000'), longitude=Decimal('90.4125000'), is_active=True,
            is_verified=True,
        )
        self.shop_product = ShopProduct.objects.create(
            shop=self.shop, master_product=self.master_product,
            cost_price=Decimal('70.00'), selling_price=Decimal('100.00'), stock=10, is_active=True,
        )
        self.customer_user = User.objects.create(
            email='customer@test.com', first_name='Customer',
        )
        self.customer_user.set_password('pass12345')
        self.customer_user.save()
        Customer.objects.create(user=self.customer_user, phone='01700000002')
        self.rider_user = User.objects.create(
            email='rider@test.com', first_name='Rider',
        )
        self.rider_user.set_password('pass12345')
        self.rider_user.save()
        Rider.objects.create(
            user=self.rider_user, nid='1234567890123', driving_license='DL001',
            bike_registration='BIKE001', phone='01700000003', is_active=True,
        )
        self.admin_user = User.objects.create(
            email='admin@test.com', first_name='Admin', is_superuser=True, is_staff=True,
        )
        self.admin_user.set_password('pass12345')
        self.admin_user.save()


class PublicAPITests(APITestBase):
    def test_public_mohollas(self):
        response = self.client.get('/api/v1/public/mohollas/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertGreaterEqual(len(response.data['data']), 1)

    def test_shop_products_parent_category_includes_children(self):
        parent = Category.objects.create(name='Food', slug='food', is_active=True)
        self.category.parent = parent
        self.category.save()
        for slug in ('food', 'grocery'):
            response = self.client.get(f'/api/v1/public/shops/test-shop/products/?category={slug}')
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual([p['id'] for p in response.data['data']], [self.shop_product.id], slug)

    def test_public_shop_detail_hides_owner_data(self):
        response = self.client.get('/api/v1/public/shops/test-shop/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data.get('data', response.data)
        self.assertEqual(data['name'], 'Test Shop')
        for key in ('owner', 'owner_name', 'email', 'total_orders'):
            self.assertNotIn(key, data)
        self.assertNotIn('owner@test.com', str(data))

    def test_public_search(self):
        response = self.client.get('/api/v1/public/search/?q=rice')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])

    def test_master_product_detail(self):
        response = self.client.get('/api/v1/public/products/rice/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = response.data.get('data', response.data)
        self.assertEqual(payload['slug'], 'rice')

    def test_delivery_estimate(self):
        response = self.client.post('/api/v1/public/delivery/estimate/', {
            'customer_latitude': 23.82,
            'customer_longitude': 90.42,
            'shop_id': self.shop.id,
            'items_subtotal': 500,
            'weight_kg': 2,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('delivery_charge', response.data['data'])

    def test_delivery_estimate_by_distance_km(self):
        response = self.client.post('/api/v1/public/delivery/estimate/', {
            'delivery_distance_km': 3.5,
            'shop_id': self.shop.id,
            'items_subtotal': 500,
            'weight_kg': 2,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertIn('delivery_charge', data)
        self.assertEqual(data['distance'], 3.5)
        self.assertIn('distance_charge', data)
        self.assertIn('weight_charge', data)


class DeliveryChargeTests(APITestBase):
    def setUp(self):
        super().setUp()
        DistanceSlab.objects.all().delete()
        WeightSlab.objects.all().delete()
        DistanceSlab.objects.create(
            name='0-2 km', min_distance=Decimal('0'), max_distance=Decimal('2'),
            delivery_charge=Decimal('40'), is_active=True, serial=1,
        )
        DistanceSlab.objects.create(
            name='2-5 km', min_distance=Decimal('2'), max_distance=Decimal('5'),
            delivery_charge=Decimal('60'), is_active=True, serial=2,
        )
        WeightSlab.objects.create(
            name='Up to 10 kg', min_weight_kg=Decimal('0'), max_weight_kg=Decimal('10'),
            surcharge=Decimal('0'), is_active=True, serial=1,
        )
        WeightSlab.objects.create(
            name='10-20 kg', min_weight_kg=Decimal('10'), max_weight_kg=Decimal('20'),
            surcharge=Decimal('25'), is_active=True, serial=2,
        )
        settings = StoreSettings.get_settings()
        settings.free_delivery_minimum_amount = Decimal('0')
        settings.base_delivery_charge = Decimal('60')
        settings.save()

    def test_distance_slab_applied(self):
        response = self.client.post('/api/v1/public/delivery/estimate/', {
            'delivery_distance_km': 1.5,
            'shop_id': self.shop.id,
            'items_subtotal': 500,
            'weight_kg': 5,
        }, format='json')
        data = response.data['data']
        self.assertEqual(float(data['distance_charge']), 40.0)
        self.assertEqual(data['distance_slab']['name'], '0-2 km')

    def test_weight_slab_applied(self):
        response = self.client.post('/api/v1/public/delivery/estimate/', {
            'delivery_distance_km': 1.5,
            'shop_id': self.shop.id,
            'items_subtotal': 500,
            'weight_kg': 12,
        }, format='json')
        data = response.data['data']
        self.assertEqual(float(data['weight_charge']), 25.0)
        self.assertEqual(data['weight_slab']['name'], '10-20 kg')

    def test_no_free_delivery_on_high_subtotal(self):
        settings = StoreSettings.get_settings()
        settings.free_delivery_minimum_amount = Decimal('100')
        settings.save()
        response = self.client.post('/api/v1/public/delivery/estimate/', {
            'delivery_distance_km': 1.5,
            'shop_id': self.shop.id,
            'items_subtotal': 5000,
            'weight_kg': 5,
        }, format='json')
        data = response.data['data']
        self.assertGreater(float(data['delivery_charge']), 0)

    def test_shop_updates_order_weight(self):
        order = Order.objects.create(
            user=self.customer_user,
            shop=self.shop,
            moholla=self.moholla,
            order_number='ORDTEST01',
            total_amount=Decimal('200'),
            full_name='Customer',
            email='customer@test.com',
            phone='01700000002',
            address='Test',
            delivery_distance=Decimal('1.5'),
            distance_charge=Decimal('40'),
            weight_charge=Decimal('0'),
            delivery_charge=Decimal('40'),
            total_weight_kg=Decimal('5'),
            status='pending',
        )
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.patch(
            f'/api/v1/shop/orders/{order.id}/delivery/',
            {'total_weight_kg': 15},
            format='json',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(float(order.total_weight_kg), 15.0)
        self.assertEqual(float(order.weight_charge), 25.0)
        self.assertEqual(float(order.delivery_charge), 65.0)


class RiderAssignmentTests(APITestBase):
    def _create_processing_order(self):
        return Order.objects.create(
            user=self.customer_user,
            shop=self.shop,
            moholla=self.moholla,
            order_number='ORDASSIGN1',
            total_amount=Decimal('200'),
            full_name='Customer',
            email='customer@test.com',
            phone='01700000002',
            address='Test',
            delivery_distance=Decimal('1.5'),
            distance_charge=Decimal('40'),
            weight_charge=Decimal('0'),
            delivery_charge=Decimal('40'),
            total_weight_kg=Decimal('5'),
            status='processing',
        )

    def test_shop_assigns_rider(self):
        order = self._create_processing_order()
        rider = Rider.objects.get(user=self.rider_user)
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.post(
            f'/api/v1/shop/orders/{order.id}/assign-rider/',
            {'rider_id': rider.id},
            format='json',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.rider_id, rider.id)
        self.assertEqual(order.status, 'shipped')
        self.assertIsNotNone(order.expected_delivery_time)

    def test_shop_cannot_assign_other_shops_order(self):
        other_owner = User.objects.create(email='other@test.com')
        other_owner.set_password('pass12345')
        other_owner.save()
        other_shop = Shop.objects.create(
            name='Other Shop', slug='other-shop', owner=other_owner,
            moholla=self.moholla, address='Other', phone='01700000099', is_active=True,
        )
        order = Order.objects.create(
            user=self.customer_user,
            shop=other_shop,
            moholla=self.moholla,
            order_number='ORDOTHER1',
            total_amount=Decimal('100'),
            full_name='Customer',
            email='customer@test.com',
            phone='01700000002',
            address='Test',
            status='processing',
        )
        rider = Rider.objects.get(user=self.rider_user)
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.post(
            f'/api/v1/shop/orders/{order.id}/assign-rider/',
            {'rider_id': rider.id},
            format='json',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_rider_self_accept_when_unassigned(self):
        order = self._create_processing_order()
        self.client.force_authenticate(user=self.rider_user)
        response = self.client.post(f'/api/v1/rider/orders/{order.id}/accept/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.rider.user, self.rider_user)
        self.assertEqual(order.status, 'shipped')

    def test_rider_cannot_accept_already_assigned_order(self):
        order = self._create_processing_order()
        rider = Rider.objects.get(user=self.rider_user)
        order.rider = rider
        order.status = 'shipped'
        order.save()
        other_rider_user = User.objects.create(email='rider2@test.com')
        other_rider_user.set_password('pass12345')
        other_rider_user.save()
        Rider.objects.create(
            user=other_rider_user, nid='9876543210987', driving_license='DL002',
            bike_registration='BIKE002', phone='01700000004', is_active=True,
        )
        self.client.force_authenticate(user=other_rider_user)
        response = self.client.post(f'/api/v1/rider/orders/{order.id}/accept/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_shop_list_riders(self):
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.get(
            '/api/v1/shop/riders/',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data['data']), 1)


class AuthAPITests(APITestBase):
    def test_login(self):
        login = self.client.post('/api/v1/auth/token/', {
            'email': 'customer@test.com',
            'password': 'pass12345',
        }, format='json')
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn('access', login.data.get('data', login.data))


# ==================== Audit fixes C1–C8 (docs/ISSUES.md) ====================

from datetime import timedelta  # noqa: E402

from django.test import Client  # noqa: E402
from django.utils import timezone  # noqa: E402

from ezygrocery.models import Coupon, OrderItem  # noqa: E402


class AuditFixTests(APITestBase):
    def _order(self, **extra):
        data = dict(
            user=self.customer_user, shop=self.shop, moholla=self.moholla,
            order_number='ORDAUDIT1', total_amount=Decimal('0'),
            full_name='Customer', email='customer@test.com', phone='01700000002',
            address='Test',
        )
        data.update(extra)
        return Order.objects.create(**data)

    def test_c1_total_keeps_coupon_discount(self):
        order = self._order(delivery_charge=Decimal('40'), discount_amount=Decimal('30'),
                            delivery_distance=Decimal('1'))
        OrderItem.objects.create(order=order, shop_product=self.shop_product,
                                 quantity=Decimal('2'), price=Decimal('100'))
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.total_amount, Decimal('210.00'))  # 200 - 30 + 40

    def test_c2_save_without_gps_does_not_crash_and_keeps_free_delivery(self):
        order = self._order()  # no GPS, no distance
        self.assertEqual(order.delivery_charge, Decimal('0'))
        order.status = 'processing'
        order.save()  # used to raise ValueError
        order.refresh_from_db()
        self.assertEqual(order.delivery_charge, Decimal('0'))

    def test_c3_order_success_hidden_from_other_users(self):
        order = self._order(delivery_distance=Decimal('1'), delivery_charge=Decimal('40'))
        url = f'/order/success/{order.order_number}/'
        c = Client()
        self.assertEqual(c.get(url).status_code, 302)  # anonymous → login
        c.force_login(self.shop_owner)
        self.assertEqual(c.get(url).status_code, 404)  # other user
        c.force_login(self.customer_user)
        self.assertEqual(c.get(url).status_code, 200)

    def test_c4_public_products_hide_cost_and_profit(self):
        response = self.client.get('/api/v1/public/shop-products/')
        self.assertEqual(response.status_code, 200)
        body = str(response.data)
        for field in ('cost_price', 'profit_margin', 'profit_percentage'):
            self.assertNotIn(field, body)

    def test_c4_shop_owner_still_sees_cost(self):
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.get('/api/v1/shop/products/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('cost_price', str(response.data))

    def test_c5_template_register_and_phone_login(self):
        c = Client()
        response = c.post('/register/', {
            'username': 'New Customer', 'email': 'new@test.com', 'phone': '01711111111',
            'password1': 'secret123', 'password2': 'secret123',
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email='new@test.com')
        self.assertEqual(user.first_name, 'New Customer')
        c.logout()
        response = c.post('/login/', {'username': '01711111111', 'password': 'secret123'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(int(c.session['_auth_user_id']), user.id)

    def test_c5_login_rejects_offsite_next(self):
        c = Client()
        response = c.post('/login/?next=https://evil.example/', {
            'username': 'customer@test.com', 'password': 'pass12345',
        })
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('evil.example', response['Location'])

    def test_c6_my_orders_anonymous_redirects_to_login(self):
        response = Client().get('/my-orders/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])

    def test_c8_public_coupon_list_only_public(self):
        now = timezone.now()
        common = dict(discount_type='percentage', discount_value=Decimal('10'),
                      valid_from=now - timedelta(days=1), valid_to=now + timedelta(days=1))
        Coupon.objects.create(code='PUBLIC10', is_public=True, **common)
        Coupon.objects.create(code='SECRET10', **common)
        body = str(self.client.get('/api/v1/public/coupons/').data)
        self.assertIn('PUBLIC10', body)
        self.assertNotIn('SECRET10', body)


# ==================== M1–M3: stock race, coupon, discount split ====================

from ezygrocery.api.services.cart_service import CartService  # noqa: E402
from ezygrocery.api.services.order_service import OrderService  # noqa: E402


class CheckoutTestBase(APITestBase):
    def setUp(self):
        super().setUp()
        DistanceSlab.objects.all().delete()
        DistanceSlab.objects.create(
            name='0-5 km', min_distance=Decimal('0'), max_distance=Decimal('5'),
            delivery_charge=Decimal('40'), is_active=True, serial=1,
        )
        self.shop2 = Shop.objects.create(
            name='Shop Two', slug='shop-two', owner=self.shop_owner, moholla=self.moholla,
            address='Addr 2', phone='01700000009',
            latitude=Decimal('23.8103000'), longitude=Decimal('90.4125000'), is_active=True,
            is_verified=True,
        )
        self.sp2 = ShopProduct.objects.create(
            shop=self.shop2, master_product=self.master_product,
            cost_price=Decimal('70'), selling_price=Decimal('100'), stock=10, is_active=True,
        )
        store = StoreSettings.get_settings()
        store.minimum_order_amount = Decimal('0')
        store.free_delivery_minimum_amount = Decimal('0')
        store.save()
        now = timezone.now()
        self.coupon = Coupon.objects.create(
            code='SAVE40', discount_type='fixed', discount_value=Decimal('40'),
            valid_from=now - timedelta(days=1), valid_to=now + timedelta(days=1),
        )

    def _checkout(self, **extra):
        data = {'full_name': 'C', 'phone': '01700000002', 'address': 'X',
                'delivery_distance_km': 1}
        data.update(extra)
        return OrderService.checkout(self.customer_user, data)


class CheckoutIntegrityTests(CheckoutTestBase):
    def test_m1_stale_object_cannot_oversell(self):
        a = ShopProduct.objects.get(pk=self.shop_product.pk)
        b = ShopProduct.objects.get(pk=self.shop_product.pk)
        a.decrement_stock(Decimal('8'))
        with self.assertRaises(ValueError):
            b.decrement_stock(Decimal('8'))  # stale copy still "sees" 10
        self.shop_product.refresh_from_db()
        self.assertEqual(self.shop_product.stock, Decimal('2'))

    def test_m1_checkout_rechecks_stock_inside_transaction(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 5)
        ShopProduct.objects.filter(pk=self.shop_product.pk).update(stock=2)  # sold elsewhere
        with self.assertRaises(ValueError):
            self._checkout()

    def test_m2_failed_checkout_does_not_consume_coupon(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        with self.assertRaises(ValueError):
            OrderService.checkout(self.customer_user, {
                'full_name': 'C', 'phone': '1', 'address': 'X', 'coupon_code': 'SAVE40',
            })  # no location → fails after coupon was applied
        self.coupon.refresh_from_db()
        self.assertEqual(self.coupon.used_count, 0)

    def test_m2_usage_limit_enforced(self):
        Coupon.objects.filter(pk=self.coupon.pk).update(usage_limit=1, used_count=1)
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        with self.assertRaises(ValueError):
            self._checkout(coupon_code='SAVE40')

    def test_m2_cancel_releases_coupon_only_when_whole_checkout_cancelled(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 3)
        CartService.add_item(self.customer_user, self.sp2.id, 1)
        o1, o2 = self._checkout(coupon_code='SAVE40')
        OrderService.cancel_order(o1, self.customer_user)
        self.coupon.refresh_from_db()
        self.assertEqual(self.coupon.used_count, 1)
        OrderService.cancel_order(o2, self.customer_user)
        self.coupon.refresh_from_db()
        self.assertEqual(self.coupon.used_count, 0)

    def test_m3_discount_split_by_shop_subtotal(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 3)  # 300
        CartService.add_item(self.customer_user, self.sp2.id, 1)           # 100
        orders = {o.shop_id: o for o in self._checkout(coupon_code='SAVE40')}
        self.assertEqual(orders[self.shop.id].discount_amount, Decimal('30.00'))
        self.assertEqual(orders[self.shop2.id].discount_amount, Decimal('10.00'))
        self.assertEqual(orders[self.shop.id].total_amount, Decimal('310.00'))  # 300-30+40
        self.assertEqual(orders[self.shop.id].checkout_ref, orders[self.shop2.id].checkout_ref)

    def test_percentage_coupon_checkout_works(self):
        Coupon.objects.filter(pk=self.coupon.pk).update(
            discount_type='percentage', discount_value=Decimal('10'))
        CartService.add_item(self.customer_user, self.shop_product.id, 2)
        (order,) = self._checkout(coupon_code='SAVE40')
        self.assertEqual(order.discount_amount, Decimal('20.00'))


# ==================== M6–M7: status state machine, rider accept ====================

class OrderStatusFlowTests(CheckoutTestBase):
    def _placed_order(self, qty=3, coupon=''):
        CartService.add_item(self.customer_user, self.shop_product.id, qty)
        extra = {'coupon_code': coupon} if coupon else {}
        (order,) = self._checkout(**extra)
        return order

    def test_m6_final_status_cannot_be_reopened(self):
        order = self._placed_order()
        for status_ in ('processing', 'shipped', 'delivered'):
            OrderService.change_status(order, status_, by='shop')
        with self.assertRaises(ValueError):
            OrderService.change_status(order, 'pending', by='shop')

    def test_m6_shop_cannot_skip_steps(self):
        order = self._placed_order()
        with self.assertRaises(ValueError):
            OrderService.change_status(order, 'delivered', by='shop')

    def test_m6_shop_cancel_restores_stock_and_coupon(self):
        order = self._placed_order(qty=3, coupon='SAVE40')
        self.shop_product.refresh_from_db()
        self.assertEqual(self.shop_product.stock, Decimal('7'))
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.patch(
            f'/api/v1/shop/orders/{order.id}/status/',
            {'status': 'cancelled', 'cancellation_reason': 'out of stock'}, format='json',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.shop_product.refresh_from_db()
        self.coupon.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(self.shop_product.stock, Decimal('10'))
        self.assertEqual(self.coupon.used_count, 0)
        self.assertEqual(order.payment_status, 'failed')

    def test_m6_shop_api_rejects_invalid_transition(self):
        order = self._placed_order()
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.patch(
            f'/api/v1/shop/orders/{order.id}/status/', {'status': 'delivered'}, format='json',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, 400)

    def test_m6_cod_delivery_marks_payment_completed(self):
        order = self._placed_order()
        OrderService.change_status(order, 'processing', by='shop')
        OrderService.change_status(order, 'shipped', by='shop')
        order = OrderService.change_status(order, 'delivered', by='shop')
        self.assertEqual(order.payment_status, 'completed')
        self.assertIsNotNone(order.actual_delivery_time)
        self.assertEqual(order.payments.get().status, 'completed')

    def test_m6_customer_cannot_cancel_shipped(self):
        order = self._placed_order()
        OrderService.change_status(order, 'processing', by='shop')
        OrderService.change_status(order, 'shipped', by='shop')
        with self.assertRaises(ValueError):
            OrderService.cancel_order(order, self.customer_user)

    def test_m7_second_rider_cannot_accept(self):
        order = self._placed_order()
        OrderService.change_status(order, 'processing', by='shop')
        rider1 = Rider.objects.get(user=self.rider_user)
        user2 = User.objects.create(email='rider2@test.com', first_name='R2')
        rider2 = Rider.objects.create(
            user=user2, nid='9999999999999', driving_license='DL2',
            bike_registration='B2', phone='01700000008', is_active=True,
        )
        self.client.force_authenticate(user=self.rider_user)
        self.assertEqual(self.client.post(f'/api/v1/rider/orders/{order.id}/accept/').status_code, 200)
        self.client.force_authenticate(user=user2)
        self.assertNotEqual(self.client.post(f'/api/v1/rider/orders/{order.id}/accept/').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.rider, rider1)
        self.assertNotEqual(order.rider, rider2)


# ==================== M5, M10: non-selling shops, duplicate products ====================

class ShopAvailabilityTests(CheckoutTestBase):
    def _suspend(self, shop):
        Shop.objects.filter(pk=shop.pk).update(suspended_until=timezone.now() + timedelta(days=1))

    def test_m5_suspended_shop_hidden_from_public_api(self):
        self._suspend(self.shop2)
        shops = str(self.client.get('/api/v1/public/shops/').data)
        self.assertIn('test-shop', shops)
        self.assertNotIn('shop-two', shops)
        products = self.client.get('/api/v1/public/shop-products/').data
        self.assertNotIn("'shop_slug': 'shop-two'", str(products))
        self.assertEqual(self.client.get('/api/v1/public/shops/shop-two/').status_code, 404)

    def test_shop_products_filtered_by_area(self):
        other = Moholla.objects.create(name='Other', slug='other', area_code='OT01', is_active=True)
        Shop.objects.filter(pk=self.shop2.pk).update(moholla=other)
        here = str(self.client.get('/api/v1/public/shop-products/?moholla_slug=test-moholla&search=rice').data)
        self.assertIn("'shop_slug': 'test-shop'", here)
        self.assertNotIn("'shop_slug': 'shop-two'", here)
        there = str(self.client.get('/api/v1/public/products/rice/shops/?moholla_slug=other').data)
        self.assertIn('shop-two', there)
        self.assertNotIn("'shop_slug': 'test-shop'", there)
        cat = str(self.client.get('/api/v1/public/shop-products/?moholla_slug=test-moholla&category=grocery').data)
        self.assertIn("'shop_slug': 'test-shop'", cat)
        self.assertNotIn('Rice', str(self.client.get('/api/v1/public/shop-products/?category=nope').data))

    def test_m5_suspension_expires(self):
        Shop.objects.filter(pk=self.shop2.pk).update(
            suspended_until=timezone.now() - timedelta(minutes=1))
        self.assertIn('shop-two', str(self.client.get('/api/v1/public/shops/').data))

    def test_m5_inactive_shop_products_hidden(self):
        Shop.objects.filter(pk=self.shop2.pk).update(is_active=False)
        self.assertNotIn(self.sp2.id, ShopProduct.objects.available().values_list('id', flat=True))
        self.assertEqual(Client().get('/shop/shop-two/').status_code, 404)

    def test_m5_cannot_add_to_cart_or_checkout_suspended_shop(self):
        CartService.add_item(self.customer_user, self.sp2.id, 1)  # added while open
        self._suspend(self.shop2)
        with self.assertRaises(ValueError):
            CartService.add_item(self.customer_user, self.sp2.id, 1)
        with self.assertRaises(ValueError):
            self._checkout()
        self.sp2.refresh_from_db()
        self.assertEqual(self.sp2.stock, Decimal('10'))  # nothing sold

    def test_m10_duplicate_product_create_returns_400(self):
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.post('/api/v1/shop/products/', {
            'master_product': self.master_product.id, 'selling_price': '90', 'stock': '5',
        }, format='json', HTTP_X_SHOP_ID=str(self.shop.id))
        self.assertEqual(response.status_code, 400)

    def test_m10_update_to_already_linked_product_returns_400(self):
        other = MasterProduct.objects.create(
            name='Dal', slug='dal', sku='DAL001', category=self.category,
            mrp=Decimal('120'), is_active=True,
        )
        sp_other = ShopProduct.objects.create(
            shop=self.shop, master_product=other,
            cost_price=Decimal('80'), selling_price=Decimal('120'), stock=5,
        )
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.patch(
            f'/api/v1/shop/products/{sp_other.id}/',
            {'master_product': self.master_product.id}, format='json',
            HTTP_X_SHOP_ID=str(self.shop.id),
        )
        self.assertEqual(response.status_code, 400)

    def test_m10_same_product_in_other_shop_is_fine(self):
        other = MasterProduct.objects.create(
            name='Oil', slug='oil', sku='OIL001', category=self.category,
            mrp=Decimal('200'), is_active=True,
        )
        ShopProduct.objects.create(shop=self.shop2, master_product=other,
                                   cost_price=Decimal('150'), selling_price=Decimal('200'), stock=5)
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.post('/api/v1/shop/products/', {
            'master_product': other.id, 'selling_price': '190', 'stock': '5',
        }, format='json', HTTP_X_SHOP_ID=str(self.shop.id))
        self.assertEqual(response.status_code, 201, response.data)


# ==================== M11, M9: order history protection, multi-shop owners ====================

from django.db.models import ProtectedError  # noqa: E402


class OrderHistoryAndShopChoiceTests(CheckoutTestBase):
    def test_m11_sold_product_and_shop_cannot_be_deleted(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        (order,) = self._checkout()
        with self.assertRaises(ProtectedError):
            self.shop_product.delete()
        with self.assertRaises(ProtectedError):
            self.shop.delete()
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_m11_deleting_customer_keeps_order(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        (order,) = self._checkout()
        self.customer_user.delete()
        order.refresh_from_db()
        self.assertIsNone(order.user_id)

    def test_m11_admin_remove_deactivates_sold_products(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        self._checkout()
        c = Client()
        c.force_login(self.admin_user)
        response = c.post('/admin/ezygrocery/remove-products-from-store/',
                          data=f'{{"shop_product_ids": [{self.shop_product.id}, {self.sp2.id}]}}',
                          content_type='application/json')
        self.assertEqual(response.json(), {'success': True, 'removed': 1, 'deactivated': 1})
        self.shop_product.refresh_from_db()
        self.assertFalse(self.shop_product.is_active)
        self.assertFalse(ShopProduct.objects.filter(pk=self.sp2.pk).exists())

    def test_m9_multi_shop_owner_must_choose_shop(self):
        self.client.force_authenticate(user=self.shop_owner)  # owns shop + shop2
        response = self.client.get('/api/v1/shop/products/')
        self.assertEqual(response.status_code, 400)
        response = self.client.get('/api/v1/shop/products/', HTTP_X_SHOP_ID=str(self.shop2.id))
        self.assertEqual(response.status_code, 200)
        self.assertIn('shop-two', str(response.data))
        self.assertNotIn("'shop_slug': 'test-shop'", str(response.data))

    def test_m9_cannot_pick_someone_elses_shop(self):
        other = User.objects.create(email='other@test.com', first_name='O')
        self.client.force_authenticate(user=other)
        Shop.objects.create(name='Other', slug='other', owner=other, moholla=self.moholla,
                            address='a', phone='1')
        response = self.client.get('/api/v1/shop/products/', HTTP_X_SHOP_ID=str(self.shop.id))
        self.assertNotEqual(response.status_code, 200)

    def test_m9_dashboard_switches_and_remembers_shop(self):
        c = Client()
        c.force_login(self.shop_owner)
        response = c.get(f'/shop-dashboard/?shop={self.shop2.id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['shop'], self.shop2)
        self.assertContains(response, 'shop-switcher')
        response = c.get('/shop-dashboard/')
        self.assertEqual(response.context['shop'], self.shop2)


# ==================== M8, M12–M16, D2, D5–D7 ====================

from ezygrocery.models import ChatMessage, Notification, ShopConversation  # noqa: E402


class RemainingFixesTests(CheckoutTestBase):
    def test_m15_minimum_is_per_cart_not_per_shop(self):
        store = StoreSettings.get_settings()
        store.minimum_order_amount = Decimal('350')
        store.save()
        CartService.add_item(self.customer_user, self.shop_product.id, 3)  # 300
        CartService.add_item(self.customer_user, self.sp2.id, 1)           # 100 → cart 400
        self.assertEqual(len(self._checkout()), 2)

    def test_m15_small_cart_rejected(self):
        store = StoreSettings.get_settings()
        store.minimum_order_amount = Decimal('350')
        store.save()
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        with self.assertRaises(ValueError):
            self._checkout()

    def _second_rider(self, moholla=None):
        user = User.objects.create(email='far@test.com', first_name='Far')
        rider = Rider.objects.create(user=user, nid='5555555555555', driving_license='D',
                                     bike_registration='B', phone='017', is_active=True)
        if moholla:
            rider.service_mohollas.add(moholla)
        return rider

    def test_m8_only_riders_of_the_area_are_notified(self):
        far = Moholla.objects.create(name='Far', slug='far', area_code='FAR', is_active=True)
        far_rider = self._second_rider(far)
        local_rider = Rider.objects.get(user=self.rider_user)  # no areas = all areas
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        (order,) = self._checkout()
        notified = set(Notification.objects.filter(order=order, notification_type='new_order')
                       .values_list('recipient_id', flat=True))
        self.assertIn(local_rider.user_id, notified)
        self.assertNotIn(far_rider.user_id, notified)
        OrderService.change_status(order, 'processing', by='shop')
        self.assertFalse(far_rider.open_orders().filter(pk=order.pk).exists())
        self.assertTrue(local_rider.open_orders().filter(pk=order.pk).exists())

    def test_m12_success_page_lists_all_shop_orders(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 3)
        CartService.add_item(self.customer_user, self.sp2.id, 1)
        o1, o2 = self._checkout()
        c = Client()
        c.force_login(self.customer_user)
        response = c.get(f'/order/success/{o1.order_number}/')
        self.assertEqual(len(response.context['checkout_orders']), 2)
        self.assertContains(response, o2.order_number)
        self.assertEqual(response.context['checkout_total'], o1.total_amount + o2.total_amount)

    def test_m13_one_cart_per_user(self):
        from django.db import IntegrityError, transaction
        Cart.for_user(self.customer_user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Cart.objects.create(user=self.customer_user)
        self.assertEqual(Cart.for_user(self.customer_user), Cart.objects.get(user=self.customer_user))

    def test_m14_links_follow_setting(self):
        from ezygrocery.models import order_link
        CartService.add_item(self.customer_user, self.shop_product.id, 1)
        (order,) = self._checkout()
        self.assertEqual(order_link(order, 'customer'), '/dashboard/orders')
        with self.settings(NOTIFICATION_LINK_TARGET='django'):
            self.assertEqual(order_link(order, 'customer'), '/my-orders/')
            self.assertEqual(order_link(order, 'shop'), f'/shop-dashboard/orders/{order.id}/')

    def test_m16_admin_status_edit_uses_state_machine(self):
        CartService.add_item(self.customer_user, self.shop_product.id, 3)
        (order,) = self._checkout()
        c = Client()
        c.force_login(self.admin_user)
        c.post('/admin/ezygrocery/order/', {
            'action': 'mark_as_cancelled', '_selected_action': [order.pk],
        })
        order.refresh_from_db()
        self.shop_product.refresh_from_db()
        self.assertEqual(order.status, 'cancelled')
        self.assertEqual(self.shop_product.stock, Decimal('10'))

    def test_d2_chat_polling_since_id(self):
        conv = ShopConversation.objects.create(shop=self.shop, customer=self.customer_user)
        m1 = ChatMessage.objects.create(conversation=conv, sender=self.customer_user, body='hi')
        m2 = ChatMessage.objects.create(conversation=conv, sender=self.shop_owner, body='hello')
        self.client.force_authenticate(user=self.customer_user)
        response = self.client.get(f'/api/v1/chat/conversations/{conv.id}/messages/?since_id={m1.id}')
        self.assertEqual(response.status_code, 200, response.data)
        ids = [m['id'] for m in response.data['data']]
        self.assertEqual(ids, [m2.id])

    def test_d5_store_settings_cache_cleared_on_save(self):
        store = StoreSettings.get_settings()
        store.minimum_order_amount = Decimal('123')
        store.save()
        self.assertEqual(StoreSettings.get_settings().minimum_order_amount, Decimal('123'))

    def test_d6_admin_shop_list_loads(self):
        c = Client()
        c.force_login(self.admin_user)
        self.assertEqual(c.get('/admin/ezygrocery/shop/').status_code, 200)
        self.assertEqual(c.get('/admin/ezygrocery/rider/?q=rider').status_code, 200)

    def test_d7_template_login_locks_after_failures(self):
        c = Client()
        for _ in range(10):
            c.post('/login/', {'username': 'customer@test.com', 'password': 'wrong'})
        response = c.post('/login/', {'username': 'customer@test.com', 'password': 'pass12345'})
        self.assertEqual(response.status_code, 429)

    def test_m12_checkout_page_previews_delivery_for_every_shop(self):
        Customer.objects.filter(user=self.customer_user).update(
            latitude=Decimal('23.8150000'), longitude=Decimal('90.4125000'))
        CartService.add_item(self.customer_user, self.shop_product.id, 3)
        CartService.add_item(self.customer_user, self.sp2.id, 1)
        c = Client()
        c.force_login(self.customer_user)
        response = c.get('/checkout/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['initial_delivery_charge'], 80.0)  # 40 + 40

    def test_m4_order_numbers_are_unguessable_format(self):
        import re as _re
        numbers = {OrderService.generate_order_number() for _ in range(50)}
        self.assertEqual(len(numbers), 50)
        for n in numbers:
            self.assertRegex(n, r'^EZ\d{6}[2-9A-HJ-NP-Z]{6}$')
            self.assertLessEqual(len(n), 20)


class ShopVerificationTests(CheckoutTestBase):
    def test_m17_unverified_shop_hidden_and_cannot_sell(self):
        CartService.add_item(self.customer_user, self.sp2.id, 1)  # added while verified
        Shop.objects.filter(pk=self.shop2.pk).update(is_verified=False)
        self.assertNotIn('shop-two', str(self.client.get('/api/v1/public/shops/').data))
        self.assertNotIn(self.sp2.id, ShopProduct.objects.available().values_list('id', flat=True))
        self.assertEqual(Client().get('/shop/shop-two/').status_code, 404)
        with self.assertRaises(ValueError):
            CartService.add_item(self.customer_user, self.sp2.id, 1)
        with self.assertRaises(ValueError):
            self._checkout()

    def test_m17_owner_still_manages_unverified_shop(self):
        Shop.objects.filter(pk=self.shop2.pk).update(is_verified=False)
        self.client.force_authenticate(user=self.shop_owner)
        response = self.client.get('/api/v1/shop/products/', HTTP_X_SHOP_ID=str(self.shop2.id))
        self.assertEqual(response.status_code, 200)

    def test_m17_admin_verify_action(self):
        Shop.objects.filter(pk=self.shop2.pk).update(is_verified=False)
        c = Client()
        c.force_login(self.admin_user)
        c.post('/admin/ezygrocery/shop/', {'action': 'verify_shops', '_selected_action': [self.shop2.pk]})
        self.shop2.refresh_from_db()
        self.assertTrue(self.shop2.is_verified)


class StorefrontTemplateTests(CheckoutTestBase):
    """Every customer page renders with the redesigned templates."""

    def test_customer_pages_render(self):
        from django.test import Client
        from ezygrocery.models import Cart, CartItem
        cart = Cart.for_user(self.customer_user)
        CartItem.objects.create(cart=cart, shop_product=self.shop_product, quantity=1)
        CartItem.objects.create(cart=cart, shop_product=self.sp2, quantity=2)
        order = self._checkout()[0]
        CartItem.objects.create(cart=cart, shop_product=self.shop_product, quantity=1)

        anon = Client()
        for url in ['/', '/?q=a', f'/shop/{self.shop.slug}/', f'/category/{self.category.slug}/',
                    f'/shop/{self.shop.slug}/product/{self.master_product.slug}/',
                    f'/area/{self.moholla.slug}/', '/login/', '/register/']:
            self.assertEqual(anon.get(url).status_code, 200, url)

        c = Client()
        c.force_login(self.customer_user)
        for url in ['/', '/cart/', '/checkout/', f'/order/success/{order.order_number}/', '/my-orders/',
                    f'/order/invoice/{order.order_number}/', f'/order/print/{order.order_number}/', '/profile/']:
            resp = c.get(url)
            self.assertEqual(resp.status_code, 200, url)
        self.assertContains(c.get('/cart/'), 'Test Shop')
        self.assertContains(c.get(f'/order/success/{order.order_number}/'), 'Shop Two')


class PanelTemplateTests(CheckoutTestBase):
    """Shop owner and rider web apps render and drive the order flow."""

    def test_shop_and_rider_apps(self):
        from django.test import Client
        from ezygrocery.models import Cart, CartItem, Rider
        cart = Cart.for_user(self.customer_user)
        CartItem.objects.create(cart=cart, shop_product=self.shop_product, quantity=1)
        order = self._checkout()[0]

        shop = Client()
        shop.force_login(self.shop_owner)
        for url in [f'/shop-dashboard/?shop={self.shop.id}', '/shop-dashboard/orders/', f'/shop-dashboard/orders/{order.id}/',
                    '/shop-dashboard/products/', f'/shop-dashboard/products/{self.shop_product.id}/edit/',
                    '/shop-dashboard/profile/']:
            self.assertEqual(shop.get(url).status_code, 200, url)
        r = shop.post(f'/shop-dashboard/orders/{order.id}/update-status/', {'status': 'processing'})
        self.assertEqual(r.status_code, 200)

        rider = Rider.objects.get(user=self.rider_user)
        rc = Client()
        rc.force_login(self.rider_user)
        home = rc.get('/rider/')
        self.assertContains(home, order.shop.name)
        self.assertEqual(rc.get(f'/rider/orders/{order.id}/').status_code, 200)
        self.assertTrue(rc.post(f'/rider/orders/{order.id}/accept/').json()['success'])
        self.assertTrue(rc.post(f'/rider/orders/{order.id}/status/', {'status': 'delivered'}).json()['success'])
        order.refresh_from_db()
        self.assertEqual((order.status, order.rider_id), ('delivered', rider.id))
        for url in ['/rider/history/', '/rider/earnings/']:
            self.assertEqual(rc.get(url).status_code, 200, url)
        # Customers cannot open the rider app.
        cust = Client()
        cust.force_login(self.customer_user)
        self.assertEqual(cust.get('/rider/').status_code, 302)
        self.assertEqual(cust.get('/manifest.webmanifest').status_code, 200)


class BanglaSearchTests(CheckoutTestBase):
    def _names(self, url):
        return [p['product_name'] for p in self.client.get(url).data['data']]

    def test_bangla_banglish_english_search(self):
        for q in ('rice', 'Rice', 'চাল', 'chal', 'chaa'):
            self.assertIn('Rice', self._names(f'/api/v1/public/shop-products/?search={q}'), q)
        self.assertEqual(self._names('/api/v1/public/shop-products/?search=ডিম'), [])
        self.assertEqual(self._names('/api/v1/public/shop-products/?search=ice'), [])  # not inside "Rice"
        self.assertIn('Rice', self._names('/api/v1/public/shops/test-shop/products/?q=চাল'))

    def test_name_bn_is_searchable(self):
        MasterProduct.objects.filter(pk=self.master_product.pk).update(name_bn='মিনিকেট চাল')
        self.assertIn('Rice', self._names('/api/v1/public/shop-products/?search=মিনিকেট'))

    def test_suggest(self):
        ShopProduct.objects.filter(pk=self.sp2.pk).update(selling_price=Decimal('90'))
        d = self.client.get('/api/v1/public/search/suggest/?q=চাল&moholla_slug=test-moholla').data['data']
        self.assertEqual(len(d['products']), 1)
        p = d['products'][0]
        self.assertEqual((p['shop_count'], p['id'], p['price']), (2, self.sp2.id, '90.00'))
        self.assertNotIn('cost_price', str(d))
        self.assertEqual(self.client.get('/api/v1/public/search/suggest/?q=চ').data['data']['products'], [])
        shops = self.client.get('/api/v1/public/search/suggest/?q=Two').data['data']['shops']
        self.assertEqual([s['slug'] for s in shops], ['shop-two'])
        other = self.client.get('/api/v1/public/search/suggest/?q=rice&moholla_slug=nowhere').data['data']
        self.assertEqual(other['products'], [])
