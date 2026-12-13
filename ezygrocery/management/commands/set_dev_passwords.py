"""Set one password for every user in the LOCAL database (development only).

Usage: DJANGO_DEBUG=1 DEV_PASSWORD='...' python manage.py set_dev_passwords
Refuses to run unless DEBUG is on, so it can't touch production.
"""
import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'DEV ONLY: give every user the password in $DEV_PASSWORD and list logins by role.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Refusing to run with DEBUG off (production safety).')
        password = os.environ.get('DEV_PASSWORD', '')
        if len(password) < 6:
            raise CommandError('Set DEV_PASSWORD (min 6 chars) in the environment.')

        User = get_user_model()
        users = list(User.objects.all())
        for user in users:
            user.set_password(password)
        User.objects.bulk_update(users, ['password'])
        self.stdout.write(self.style.SUCCESS(f'Password set for {len(users)} users.'))

        def emails(qs):
            return ', '.join(qs.values_list('email', flat=True)) or '-'

        self.stdout.write(f"Admins: {emails(User.objects.filter(is_superuser=True))}")
        self.stdout.write(f"Shop owners: {emails(User.objects.filter(shops__isnull=False).distinct())}")
        self.stdout.write(f"Riders: {emails(User.objects.filter(rider_profile__isnull=False))}")
        customers = User.objects.filter(customer_profile__isnull=False)
        self.stdout.write(f"Customers: {customers.count()} (e.g. {emails(customers[:3])})")
