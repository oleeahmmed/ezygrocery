from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Import all Chaldal categories and products (with images) into the database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            default=str(settings.BASE_DIR / 'frontend' / 'category.json'),
            help='Path to Chaldal category JSON file',
        )
        parser.add_argument(
            '--per-category',
            type=int,
            default=0,
            help='Products per category (0 = all on page)',
        )
        parser.add_argument(
            '--delay',
            type=float,
            default=0.35,
            help='Delay between Chaldal HTTP requests',
        )
        parser.add_argument(
            '--skip-categories',
            action='store_true',
            help='Skip category import; only import products',
        )

    def handle(self, *args, **options):
        if not options['skip_categories']:
            self.stdout.write(self.style.MIGRATE_HEADING('Step 1/2: Importing categories...'))
            call_command('import_categories', file=options['file'])

        self.stdout.write(self.style.MIGRATE_HEADING('Step 2/2: Importing products + images...'))
        call_command(
            'import_chaldal_products',
            file=options['file'],
            per_category=options['per_category'],
            delay=options['delay'],
        )
        self.stdout.write(self.style.SUCCESS('Chaldal full import finished.'))
