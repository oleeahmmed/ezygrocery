"""Seed default distance/weight slabs and demo shop GPS if missing."""

from decimal import Decimal

from django.core.management.base import BaseCommand

from ezygrocery.models import Shop, DistanceSlab, WeightSlab

DEFAULT_DISTANCE_SLABS = [
    {'name': '0-2 km', 'min_distance': Decimal('0'), 'max_distance': Decimal('2'), 'delivery_charge': Decimal('40'), 'serial': 1},
    {'name': '2-5 km', 'min_distance': Decimal('2'), 'max_distance': Decimal('5'), 'delivery_charge': Decimal('60'), 'serial': 2},
    {'name': '5-10 km', 'min_distance': Decimal('5'), 'max_distance': Decimal('10'), 'delivery_charge': Decimal('90'), 'serial': 3},
    {'name': '10+ km', 'min_distance': Decimal('10'), 'max_distance': Decimal('999'), 'delivery_charge': Decimal('130'), 'serial': 4},
]

DEFAULT_WEIGHT_SLABS = [
    {'name': 'Up to 10 kg', 'min_weight_kg': Decimal('0'), 'max_weight_kg': Decimal('10'), 'surcharge': Decimal('0'), 'serial': 1},
    {'name': '10-20 kg', 'min_weight_kg': Decimal('10'), 'max_weight_kg': Decimal('20'), 'surcharge': Decimal('25'), 'serial': 2},
    {'name': '20+ kg', 'min_weight_kg': Decimal('20'), 'max_weight_kg': Decimal('999'), 'surcharge': Decimal('50'), 'serial': 3},
]

# Approximate Badda, Dhaka coords for shops missing GPS
MOHOLLA_COORDS = {
    'badda': (Decimal('23.7808870'), Decimal('90.4254300')),
    'moddho-badda': (Decimal('23.7855000'), Decimal('90.4280000')),
    'uttor-badda': (Decimal('23.7920000'), Decimal('90.4200000')),
}


class Command(BaseCommand):
    help = 'Create default delivery slabs and set shop GPS when missing'

    def handle(self, *args, **options):
        if not DistanceSlab.objects.exists():
            for row in DEFAULT_DISTANCE_SLABS:
                DistanceSlab.objects.create(is_active=True, **row)
            self.stdout.write(self.style.SUCCESS(f'Created {len(DEFAULT_DISTANCE_SLABS)} distance slabs'))
        else:
            self.stdout.write('Distance slabs already exist — skipped')

        if not WeightSlab.objects.exists():
            for row in DEFAULT_WEIGHT_SLABS:
                WeightSlab.objects.create(is_active=True, **row)
            self.stdout.write(self.style.SUCCESS(f'Created {len(DEFAULT_WEIGHT_SLABS)} weight slabs'))
        else:
            self.stdout.write('Weight slabs already exist — skipped')

        updated = 0
        for shop in Shop.objects.filter(is_active=True):
            if shop.latitude is not None and shop.longitude is not None:
                continue
            slug = shop.moholla.slug if shop.moholla_id else ''
            coords = MOHOLLA_COORDS.get(slug, MOHOLLA_COORDS.get('badda'))
            if coords:
                shop.latitude, shop.longitude = coords
                shop.save(update_fields=['latitude', 'longitude'])
                updated += 1
                self.stdout.write(f'  GPS set: {shop.name} → {shop.latitude}, {shop.longitude}')

        self.stdout.write(self.style.SUCCESS(f'Done. {updated} shop(s) updated with GPS.'))
