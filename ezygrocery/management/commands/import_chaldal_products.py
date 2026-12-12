import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from ezygrocery.models import Category, MasterProduct, Shop, ShopProduct
from ezygrocery.qty_utils import parse_weight_string_to_kg
from ezygrocery.services.chaldal_client import (
    fetch_category_products_multi,
    iter_category_targets,
)


class Command(BaseCommand):
    help = 'Import products from chaldal.com into master catalog and shop listings'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            default=str(settings.BASE_DIR / 'frontend' / 'category.json'),
            help='Path to category JSON file',
        )
        parser.add_argument(
            '--per-category',
            type=int,
            default=0,
            help='Products per leaf category (0 = all products on the page, default: 0)',
        )
        parser.add_argument(
            '--delay',
            type=float,
            default=0.4,
            help='Seconds to wait between Chaldal requests',
        )
        parser.add_argument(
            '--category-slug',
            action='append',
            dest='category_slugs',
            help='Only import specific category slug(s) from category.json',
        )
        parser.add_argument(
            '--limit-categories',
            type=int,
            default=0,
            help='Stop after N categories (0 = all)',
        )
        parser.add_argument(
            '--stock',
            type=int,
            default=50,
            help='Default stock for new shop products',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Fetch and parse only; do not write to the database',
        )

    def handle(self, *args, **options):
        path = Path(options['file'])
        if not path.exists():
            raise CommandError(f'File not found: {path}')

        per_category = options['per_category']
        if per_category < 0:
            per_category = 0
        delay = max(0.0, options['delay'])

        with path.open(encoding='utf-8') as fh:
            payload = json.load(fh)

        roots = payload.get('categories')
        if not roots:
            raise CommandError('JSON must contain a "categories" array')

        targets = iter_category_targets(roots)

        filter_slugs = set(options['category_slugs'] or [])
        if filter_slugs:
            targets = [t for t in targets if t['json_slug'] in filter_slugs]
            if not targets:
                raise CommandError(f'No matching categories for slug(s): {sorted(filter_slugs)}')

        limit_categories = options['limit_categories']
        if limit_categories > 0:
            targets = targets[:limit_categories]

        shops = list(Shop.objects.filter(is_active=True))
        if not shops and not options['dry_run']:
            raise CommandError('No active shops found. Run demoimport_complete.py first.')

        limit_label = 'all' if per_category == 0 else str(per_category)
        self.stdout.write(
            f'Importing {limit_label} products from {len(targets)} categories '
            f'into {len(shops)} shop(s)...'
        )

        created_master = 0
        updated_master = 0
        created_shop = 0
        skipped_shop = 0
        failed_categories = []

        for index, target in enumerate(targets, start=1):
            db_slug = target['db_slug']
            try:
                category = Category.objects.get(slug=db_slug, is_active=True)
            except Category.DoesNotExist:
                failed_categories.append((target['json_slug'], 'category missing in DB'))
                self.stdout.write(self.style.WARNING(
                    f'[{index}/{len(targets)}] Skip {target["name"]}: category "{db_slug}" not in DB'
                ))
                continue

            url = target['url']
            self.stdout.write(f'[{index}/{len(targets)}] {target["name"]} <- {url}')

            try:
                products, used_url = fetch_category_products_multi(
                    target['json_slug'],
                    url,
                    limit=per_category,
                    delay_seconds=delay,
                )
                if used_url and used_url != url:
                    self.stdout.write(f'  used fallback URL: {used_url}')
            except RuntimeError as exc:
                failed_categories.append((target['json_slug'], str(exc)))
                self.stdout.write(self.style.ERROR(f'  fetch failed: {exc}'))
                continue

            if not products:
                failed_categories.append((target['json_slug'], 'no products parsed'))
                self.stdout.write(self.style.WARNING('  no products found'))
                continue

            self.stdout.write(f'  parsed {len(products)} products')

            if options['dry_run']:
                for product in products[:3]:
                    self.stdout.write(f'    - {product.name} ({product.price} BDT)')
                continue

            with transaction.atomic():
                for product in products:
                    master_slug = f'chaldal-{product.variant_id}'
                    sku = f'CHALDAL-{product.variant_id}'
                    weight_text = product.weight[:50]
                    parsed_kg = parse_weight_string_to_kg(weight_text)
                    defaults = {
                        'name': product.name[:200],
                        'category': category,
                        'description': product.description,
                        'short_description': product.name[:255],
                        'product_image_url': product.image_url,
                        'weight': weight_text,
                        'weight_kg': parsed_kg,
                        'mrp': Decimal(product.mrp),
                        'is_active': True,
                    }
                    master, created = MasterProduct.objects.update_or_create(
                        sku=sku,
                        defaults={**defaults, 'slug': master_slug},
                    )
                    if created:
                        created_master += 1
                    else:
                        updated_master += 1

                    for shop in shops:
                        selling = Decimal(product.price)
                        cost = (selling * Decimal('0.70')).quantize(Decimal('0.01'))
                        shop_product, sp_created = ShopProduct.objects.update_or_create(
                            shop=shop,
                            master_product=master,
                            defaults={
                                'cost_price': cost,
                                'selling_price': selling,
                                'discount_price': selling if selling < master.mrp else None,
                                'stock': options['stock'],
                                'is_active': True,
                            },
                        )
                        if sp_created:
                            created_shop += 1
                        else:
                            skipped_shop += 1

        self.stdout.write('')
        if options['dry_run']:
            self.stdout.write(self.style.SUCCESS('Dry run complete.'))
            return

        self.stdout.write(self.style.SUCCESS(
            f'Master products: {created_master} created, {updated_master} updated.'
        ))
        self.stdout.write(self.style.SUCCESS(
            f'Shop listings: {created_shop} created, {skipped_shop} updated.'
        ))
        if failed_categories:
            self.stdout.write(self.style.WARNING(
                f'{len(failed_categories)} categories had issues.'
            ))
