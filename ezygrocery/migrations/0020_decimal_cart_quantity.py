from decimal import Decimal

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ezygrocery', '0019_storesettings_blank_defaults'),
    ]

    operations = [
        migrations.AlterField(
            model_name='cartitem',
            name='quantity',
            field=models.DecimalField(
                decimal_places=3,
                default=Decimal('1'),
                max_digits=10,
                validators=[django.core.validators.MinValueValidator(Decimal('0.001'))],
                verbose_name='পরিমাণ',
            ),
        ),
        migrations.AlterField(
            model_name='orderitem',
            name='quantity',
            field=models.DecimalField(decimal_places=3, max_digits=10),
        ),
        migrations.AlterField(
            model_name='shopproduct',
            name='stock',
            field=models.DecimalField(
                decimal_places=3,
                default=Decimal('0'),
                max_digits=10,
                validators=[django.core.validators.MinValueValidator(Decimal('0'))],
                verbose_name='স্টক',
            ),
        ),
    ]
