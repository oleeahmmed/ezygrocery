import json
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from ezygrocery.models import Category


class Command(BaseCommand):
    help = 'Assign image_url to categories from frontend/category-image-map.json'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            default=str(settings.BASE_DIR / 'frontend' / 'category-image-map.json'),
            help='Path to category image map JSON',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Overwrite existing image_url values',
        )

    def handle(self, *args, **options):
        path = Path(options['file'])
        with path.open(encoding='utf-8') as fh:
            data = json.load(fh)

        cdn = data['cdn'].rstrip('/')
        defaults = [f'{cdn}/{f}' for f in data.get('defaults', [])]
        slug_map = {k: f'{cdn}/{v}' for k, v in (data.get('slugs') or {}).items()}
        keyword_rules = [
            (re.compile(item['pattern'], re.I), f'{cdn}/{item["image"]}')
            for item in (data.get('keywords') or [])
        ]

        def pick_url(category):
            if category.slug in slug_map:
                return slug_map[category.slug]
            hay = f'{category.slug} {category.name}'
            for pattern, url in keyword_rules:
                if pattern.search(hay):
                    return url
            if not defaults:
                return None
            h = sum(ord(c) * (i + 1) for i, c in enumerate(category.slug or category.name)) % len(defaults)
            return defaults[h]

        updated = 0
        skipped = 0
        for category in Category.objects.all().order_by('id'):
            if category.image:
                skipped += 1
                continue
            if category.image_url and not options['force']:
                skipped += 1
                continue
            url = pick_url(category)
            if not url:
                continue
            category.image_url = url
            category.save(update_fields=['image_url'])
            updated += 1

        self.stdout.write(self.style.SUCCESS(f'Updated {updated} categories ({skipped} skipped).'))
