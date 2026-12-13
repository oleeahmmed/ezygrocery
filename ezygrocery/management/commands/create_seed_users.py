"""Create demo users for admin, shop owner, customer, and delivery."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from ezygrocery.models import Customer, Shop, Rider, Moholla

User = get_user_model()

PASSWORD = '501302aA'

USERS = [
    {
        'email': 'admin@gmail.com',
        'first_name': 'Super',
        'last_name': 'Admin',
        'phone': '01700000001',
        'superuser': True,
        'staff': True,
    },
    {
        'email': 'shop@gmail.com',
        'first_name': 'Shop',
        'last_name': 'Owner',
        'phone': '01700000002',
        'shop_name': 'Demo Grocery Shop',
        'shop_address': 'Badda, Dhaka',
        'shop_phone': '01700000002',
    },
    {
        'email': 'customer@gmail.com',
        'first_name': 'Demo',
        'last_name': 'Customer',
        'phone': '01700000003',
        'customer': True,
    },
    {
        'email': 'delivery@gmail.com',
        'first_name': 'Demo',
        'last_name': 'Rider',
        'phone': '01700000004',
        'rider': True,
        'nid': '1990000000001',
        'driving_license': 'DL-DEMO-001',
        'bike_registration': 'DHA-00-DEMO',
    },
]


class Command(BaseCommand):
    help = 'Create or update demo users (admin, shop, customer, delivery)'

    def handle(self, *args, **options):
        moholla = Moholla.objects.filter(is_active=True).first()
        if not moholla:
            self.stderr.write(self.style.ERROR('No active moholla found. Import categories/mohollas first.'))
            return

        for spec in USERS:
            email = spec['email'].lower()
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    'first_name': spec['first_name'],
                    'last_name': spec['last_name'],
                    'phone': spec.get('phone', ''),
                },
            )
            user.first_name = spec['first_name']
            user.last_name = spec['last_name']
            user.phone = spec.get('phone', '')
            user.set_password(PASSWORD)
            user.is_active = True

            if spec.get('superuser'):
                user.is_superuser = True
                user.is_staff = True

            user.save()

            if spec.get('customer'):
                Customer.objects.get_or_create(user=user, defaults={'phone': spec['phone']})

            if spec.get('shop_name'):
                slug = slugify(spec['shop_name']) or 'demo-shop'
                # An owner may run several shops, so find the demo shop by its slug.
                shop, _ = Shop.objects.get_or_create(
                    owner=user, slug=slug,
                    defaults={
                        'name': spec['shop_name'],
                        'moholla': moholla,
                        'address': spec['shop_address'],
                        'phone': spec['shop_phone'],
                        'email': email,
                        'is_active': True,
                        'is_verified': True,
                    },
                )
                shop.name = spec['shop_name']
                shop.moholla = moholla
                shop.address = spec['shop_address']
                shop.phone = spec['shop_phone']
                shop.is_active = True
                shop.is_verified = True
                shop.save()

            if spec.get('rider'):
                Rider.objects.update_or_create(
                    user=user,
                    defaults={
                        'nid': spec['nid'],
                        'driving_license': spec['driving_license'],
                        'bike_registration': spec['bike_registration'],
                        'phone': spec['phone'],
                        'is_active': True,
                    },
                )

            action = 'Created' if created else 'Updated'
            self.stdout.write(self.style.SUCCESS(f'{action}: {email} / {PASSWORD}'))

        self.stdout.write(self.style.SUCCESS('Done.'))
