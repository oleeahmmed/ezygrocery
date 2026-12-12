"""
Management command to calculate distances for existing orders
"""
from django.core.management.base import BaseCommand
from ezygrocery.models import Order


class Command(BaseCommand):
    help = 'Calculate delivery distances for orders that have location data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--recalculate',
            action='store_true',
            help='Recalculate distance even if already set',
        )

    def handle(self, *args, **options):
        recalculate = options['recalculate']
        
        # Get orders with location data
        orders = Order.objects.filter(
            customer_latitude__isnull=False,
            customer_longitude__isnull=False,
            shop__latitude__isnull=False,
            shop__longitude__isnull=False
        )
        
        if not recalculate:
            orders = orders.filter(delivery_distance__isnull=True)
        
        total = orders.count()
        updated = 0
        
        self.stdout.write(f'Found {total} orders to process...')
        
        for order in orders:
            try:
                # Calculate distance
                distance = order.calculate_distance()
                if distance:
                    order.delivery_distance = distance
                    
                    # Recalculate delivery charge
                    order.delivery_charge = order.calculate_delivery_charge()
                    
                    order.save(update_fields=['delivery_distance', 'delivery_charge'])
                    updated += 1
                    
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'✓ Order {order.order_number}: {distance} km, ৳{order.delivery_charge}'
                        )
                    )
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'✗ Order {order.order_number}: {str(e)}')
                )
        
        self.stdout.write(
            self.style.SUCCESS(f'\nCompleted! Updated {updated} out of {total} orders.')
        )
