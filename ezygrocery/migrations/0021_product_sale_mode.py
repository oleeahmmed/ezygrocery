from decimal import Decimal

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ezygrocery', '0020_decimal_cart_quantity'),
    ]

    operations = [
        migrations.AddField(
            model_name='masterproduct',
            name='sale_mode',
            field=models.CharField(
                choices=[('pack', 'Per pack / piece'), ('weight', 'Per kg (loose)')],
                default='pack',
                help_text='pack = per piece/pack; weight = per kg (loose items)',
                max_length=10,
                verbose_name='বিক্রয় ধরন',
            ),
        ),
        migrations.AddField(
            model_name='masterproduct',
            name='min_order_qty',
            field=models.DecimalField(
                decimal_places=3,
                default=Decimal('1'),
                max_digits=10,
                verbose_name='ন্যূনতম অর্ডার পরিমাণ',
            ),
        ),
        migrations.AddField(
            model_name='masterproduct',
            name='qty_step',
            field=models.DecimalField(
                decimal_places=3,
                default=Decimal('1'),
                max_digits=10,
                verbose_name='পরিমাণ স্টেপ',
            ),
        ),
    ]
