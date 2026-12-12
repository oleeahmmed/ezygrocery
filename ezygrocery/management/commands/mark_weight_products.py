from decimal import Decimal

from django.core.management.base import BaseCommand

from ezygrocery.models import Category, MasterProduct


WEIGHT_CATEGORY_SLUGS = {
    'food', 'fresh-fruits', 'fresh-fruit', 'vegetables', 'rice', 'fish-meat',
    'fish', 'meat', 'potato', 'onion', 'dal', 'spices',
}


class Command(BaseCommand):
    help = 'Mark products in given categories as weight-based (per kg) sale mode'

    def add_arguments(self, parser):
        parser.add_argument(
            '--category-slugs',
            nargs='+',
            default=list(WEIGHT_CATEGORY_SLUGS),
            help='Category slugs to mark as weight sale mode',
        )
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        slugs = options['category_slugs']
        categories = Category.objects.filter(slug__in=slugs)
        if not categories.exists():
            self.stdout.write(self.style.WARNING('No matching categories found.'))
            return

        qs = MasterProduct.objects.filter(category__in=categories).exclude(sale_mode='weight')
        count = qs.count()
        self.stdout.write(f'Found {count} pack-mode products in {categories.count()} categories.')

        if options['dry_run']:
            for p in qs[:10]:
                self.stdout.write(f'  would update: {p.name} ({p.category.slug})')
            return

        updated = qs.update(
            sale_mode=MasterProduct.SALE_MODE_WEIGHT,
            min_order_qty=Decimal('0.25'),
            qty_step=Decimal('0.25'),
        )
        self.stdout.write(self.style.SUCCESS(f'Updated {updated} products to weight sale mode.'))
