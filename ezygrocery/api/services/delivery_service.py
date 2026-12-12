from math import radians, sin, cos, sqrt, atan2
from decimal import Decimal

from ezygrocery.models import Shop, DistanceSlab, WeightSlab, StoreSettings, Moholla


class DeliveryService:
    @staticmethod
    def haversine_distance(lat1, lon1, lat2, lon2):
        R = 6371.0
        lat1, lon1, lat2, lon2 = map(radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return round(R * c, 2)

    @classmethod
    def _resolve_shop_coords(cls, shop):
        """Shop GPS from DB, or average of other shops in the same moholla."""
        if shop.latitude is not None and shop.longitude is not None:
            return float(shop.latitude), float(shop.longitude)

        peers = Shop.objects.filter(
            moholla_id=shop.moholla_id,
            is_active=True,
            latitude__isnull=False,
            longitude__isnull=False,
        ).exclude(pk=shop.pk)

        if peers.exists():
            lats = [float(s.latitude) for s in peers]
            lngs = [float(s.longitude) for s in peers]
            return round(sum(lats) / len(lats), 7), round(sum(lngs) / len(lngs), 7)

        return None, None

    @classmethod
    def _settings_rates(cls, settings):
        base = float(settings.base_delivery_charge or settings.delivery_charge_inside_dhaka or 60)
        per_km = float(settings.per_km_charge or settings.per_km_charge_inside_dhaka or 10)
        free_km = float(settings.free_distance_km or 0)
        return base, per_km, free_km

    @classmethod
    def _distance_charge(cls, distance, settings):
        slab = DistanceSlab.objects.filter(
            is_active=True,
            min_distance__lte=distance,
            max_distance__gte=distance,
        ).order_by('serial', 'min_distance').first()
        if slab:
            return float(slab.delivery_charge), {
                'name': slab.name,
                'min_distance': float(slab.min_distance),
                'max_distance': float(slab.max_distance),
            }

        base, per_km, free_km = cls._settings_rates(settings)
        extra_km = max(0, distance - free_km)
        charge = base + (extra_km * per_km)
        return round(charge, 2), None

    @classmethod
    def _weight_charge(cls, weight_kg):
        weight_kg = float(weight_kg or 0)
        surcharge, slab = WeightSlab.get_surcharge_for_weight(weight_kg)
        if slab:
            return float(surcharge), {
                'name': slab.name,
                'min_weight_kg': float(slab.min_weight_kg),
                'max_weight_kg': float(slab.max_weight_kg),
            }
        return 0.0, None

    @staticmethod
    def check_minimum_order(cart_subtotal):
        """Minimum order applies to the whole cart before discount, not per shop (M15)."""
        minimum = StoreSettings.get_settings().minimum_order_amount or 0
        if 0 < float(cart_subtotal or 0) < float(minimum):
            raise ValueError(
                f'Minimum order amount is ৳{minimum}. '
                f'Your cart total is ৳{float(cart_subtotal):.2f}.'
            )

    @classmethod
    def calculate(cls, shop, customer_lat=None, customer_lng=None, items_subtotal=0, weight_kg=0,
                  distance_km=None, enforce_minimum=False):
        settings = StoreSettings.get_settings()
        items_subtotal = float(items_subtotal or 0)
        weight_kg = float(weight_kg or 0)

        if enforce_minimum:
            cls.check_minimum_order(items_subtotal)

        if distance_km is not None:
            distance = round(float(distance_km), 2)
            distance_charge, distance_slab = cls._distance_charge(distance, settings)
        elif customer_lat is not None and customer_lng is not None:
            shop_lat, shop_lng = cls._resolve_shop_coords(shop)
            if shop_lat is None or shop_lng is None:
                raise ValueError(
                    f'Shop "{shop.name}" has no GPS location in admin. '
                    f'Add latitude/longitude under Shops → Location.'
                )
            distance = cls.haversine_distance(
                shop_lat, shop_lng, customer_lat, customer_lng,
            )
            distance_charge, distance_slab = cls._distance_charge(distance, settings)
        else:
            raise ValueError(
                'Customer delivery GPS location is required to calculate delivery charge.'
            )

        weight_charge, weight_slab = cls._weight_charge(weight_kg)
        delivery_charge = round(distance_charge + weight_charge, 2)

        return {
            'delivery_charge': delivery_charge,
            'distance_charge': round(distance_charge, 2),
            'weight_charge': round(weight_charge, 2),
            'distance': distance,
            'weight_kg': weight_kg,
            'distance_slab': distance_slab,
            'weight_slab': weight_slab,
            'shop_id': shop.id,
            'shop_name': shop.name,
        }

    @classmethod
    def estimate(cls, customer_lat=None, customer_lng=None, customer_latitude=None, customer_longitude=None,
                 shop=None, shop_id=None, items_subtotal=0, weight_kg=0, distance_km=None,
                 delivery_distance_km=None):
        customer_lat = customer_lat if customer_lat is not None else customer_latitude
        customer_lng = customer_lng if customer_lng is not None else customer_longitude
        manual_km = distance_km if distance_km is not None else delivery_distance_km
        if manual_km is None and (customer_lat is None or customer_lng is None):
            raise ValueError('Customer GPS coordinates are required')
        if shop is None and shop_id:
            shop = Shop.objects.filter(id=shop_id, is_active=True).first()
        if not shop:
            raise ValueError('Shop not found')
        return cls.calculate(
            shop, customer_lat, customer_lng, items_subtotal, weight_kg,
            distance_km=manual_km, enforce_minimum=False,
        )

    @classmethod
    def estimate_cart(cls, customer_lat=None, customer_lng=None, shops_payload=None,
                      distance_km=None, delivery_distance_km=None):
        """Estimate delivery for multiple shops. shops_payload: [{shop_id, subtotal, weight_kg}]"""
        manual_km = distance_km if distance_km is not None else delivery_distance_km
        if manual_km is None and (customer_lat is None or customer_lng is None):
            settings = StoreSettings.get_settings()
            base = float(settings.base_delivery_charge or 60)
            return {
                'needs_location': True,
                'shops': [],
                'total_delivery_charge': None,
                'estimated_base_per_shop': base,
                'message': 'Set GPS or approximate distance (km) for accurate delivery fee.',
            }
        results = []
        total = 0.0
        for entry in shops_payload:
            shop = Shop.objects.filter(id=entry['shop_id'], is_active=True).first()
            if not shop:
                raise ValueError(f'Shop {entry["shop_id"]} not found')
            result = cls.calculate(
                shop,
                customer_lat,
                customer_lng,
                items_subtotal=entry.get('subtotal', 0),
                weight_kg=entry.get('weight_kg', 0),
                distance_km=manual_km,
                enforce_minimum=False,
            )
            results.append(result)
            total += result['delivery_charge']
        return {
            'needs_location': False,
            'shops': results,
            'total_delivery_charge': round(total, 2),
        }

    @classmethod
    def detect_nearest_moholla(cls, latitude, longitude):
        shops = Shop.objects.filter(
            is_active=True,
            latitude__isnull=False,
            longitude__isnull=False,
        ).select_related('moholla')[:50]

        if not shops.exists():
            moholla = Moholla.objects.filter(is_active=True).first()
            if not moholla:
                raise ValueError('No active moholla found')
            return moholla, 0

        nearest_moholla = None
        min_distance = float('inf')
        for shop in shops:
            try:
                distance = cls.haversine_distance(
                    latitude, longitude, shop.latitude, shop.longitude,
                )
                if distance < min_distance:
                    min_distance = distance
                    nearest_moholla = shop.moholla
            except (ValueError, TypeError):
                continue

        if not nearest_moholla:
            raise ValueError('No nearby moholla found')
        return nearest_moholla, round(min_distance, 2)

    @staticmethod
    def cart_weight_kg(cart_items):
        total = Decimal('0')
        for item in cart_items:
            master = item.shop_product.master_product
            w = master.weight_kg
            if w:
                total += Decimal(str(w)) * item.quantity
        return float(total)
