import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ezygrocery.models import Category


class Command(BaseCommand):
    help = 'Replace all categories with the tree from frontend/category.json'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            default=str(settings.BASE_DIR / 'frontend' / 'category.json'),
            help='Path to category JSON file',
        )

    def handle(self, *args, **options):
        path = Path(options['file'])
        if not path.exists():
            raise CommandError(f'File not found: {path}')

        with path.open(encoding='utf-8') as fh:
            payload = json.load(fh)

        roots = payload.get('categories')
        if not roots:
            raise CommandError('JSON must contain a "categories" array')

        used_slugs = set()

        def unique_slug(base_slug, parent_slug=None):
            slug = base_slug
            if slug not in used_slugs:
                used_slugs.add(slug)
                return slug
            prefix = f'{parent_slug}-' if parent_slug else ''
            candidate = f'{prefix}{base_slug}'
            counter = 2
            while candidate in used_slugs:
                candidate = f'{prefix}{base_slug}-{counter}'
                counter += 1
            used_slugs.add(candidate)
            return candidate

        def import_node(node, parent=None, serial=0):
            parent_slug = parent.slug if parent else None
            slug = unique_slug(node['slug'], parent_slug)
            category = Category.objects.create(
                name=node['name'],
                slug=slug,
                parent=parent,
                serial=serial,
                is_active=True,
            )
            for idx, child in enumerate(node.get('subcategories') or []):
                import_node(child, parent=category, serial=idx)
            return category

        with transaction.atomic():
            deleted, _ = Category.objects.all().delete()
            self.stdout.write(self.style.WARNING(
                f'Deleted {deleted} category rows (linked master products are removed via cascade).'
            ))

            for idx, root in enumerate(roots):
                import_node(root, parent=None, serial=idx)

        from django.core.management import call_command
        call_command('assign_category_images', force=True)

        total = Category.objects.count()
        roots_count = Category.objects.filter(parent__isnull=True).count()
        self.stdout.write(self.style.SUCCESS(f'Imported {total} categories ({roots_count} root).'))
