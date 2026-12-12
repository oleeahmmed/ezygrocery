from decimal import Decimal
from django.db import migrations, models


def copy_delivery_settings(apps, schema_editor):
    StoreSettings = apps.get_model('ezygrocery', 'StoreSettings')
    for row in StoreSettings.objects.all():
        if not row.base_delivery_charge:
            row.base_delivery_charge = row.delivery_charge_inside_dhaka or Decimal('60')
        if not row.per_km_charge:
            row.per_km_charge = row.per_km_charge_inside_dhaka or Decimal('10')
        row.free_delivery_minimum_amount = Decimal('0')
        row.save(update_fields=['base_delivery_charge', 'per_km_charge', 'free_delivery_minimum_amount'])


class Migration(migrations.Migration):

    dependencies = [
        ('ezygrocery', '0015_marketplace_delivery_payment'),
    ]

    operations = [
        migrations.AddField(
            model_name='storesettings',
            name='base_delivery_charge',
            field=models.DecimalField(decimal_places=2, default=60, max_digits=10, verbose_name='বেস ডেলিভারি চার্জ'),
        ),
        migrations.AddField(
            model_name='storesettings',
            name='per_km_charge',
            field=models.DecimalField(decimal_places=2, default=10, max_digits=10, verbose_name='প্রতি কিলোমিটার চার্জ'),
        ),
        migrations.AddField(
            model_name='order',
            name='total_weight_kg',
            field=models.DecimalField(blank=True, decimal_places=3, help_text='Shop-confirmed total package weight', max_digits=8, null=True, verbose_name='মোট ওজন (কেজি)'),
        ),
        migrations.AddField(
            model_name='order',
            name='distance_charge',
            field=models.DecimalField(decimal_places=2, default=0, help_text='Km slab delivery charge', max_digits=10, verbose_name='দূরত্ব চার্জ'),
        ),
        migrations.AddField(
            model_name='order',
            name='weight_charge',
            field=models.DecimalField(decimal_places=2, default=0, help_text='Weight slab surcharge', max_digits=10, verbose_name='ওজন চার্জ'),
        ),
        migrations.AddField(
            model_name='order',
            name='distance_slab_name',
            field=models.CharField(blank=True, max_length=100, verbose_name='দূরত্ব স্ল্যাব'),
        ),
        migrations.AddField(
            model_name='order',
            name='weight_slab_name',
            field=models.CharField(blank=True, max_length=100, verbose_name='ওজন স্ল্যাব'),
        ),
        migrations.CreateModel(
            name='WeightSlab',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(help_text="e.g., 'Up to 10 kg'", max_length=100, verbose_name='স্ল্যাব নাম')),
                ('min_weight_kg', models.DecimalField(decimal_places=3, max_digits=8, verbose_name='ন্যূনতম ওজন (কেজি)')),
                ('max_weight_kg', models.DecimalField(decimal_places=3, help_text='Use 999 for unlimited', max_digits=8, verbose_name='সর্বোচ্চ ওজন (কেজি)')),
                ('surcharge', models.DecimalField(decimal_places=2, help_text='Fixed surcharge for this weight range', max_digits=8, verbose_name='অতিরিক্ত চার্জ')),
                ('is_active', models.BooleanField(default=True, verbose_name='সক্রিয়')),
                ('serial', models.PositiveIntegerField(default=0, verbose_name='সিরিয়াল')),
            ],
            options={
                'verbose_name': 'ওজন স্ল্যাব',
                'verbose_name_plural': 'ওজন স্ল্যাব সমূহ',
                'ordering': ['serial', 'min_weight_kg'],
            },
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='delivery_charge_inside_dhaka',
            field=models.DecimalField(decimal_places=2, default=60, max_digits=10, verbose_name='(legacy) ঢাকার ভিতরে বেস'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='delivery_charge_outside_dhaka',
            field=models.DecimalField(decimal_places=2, default=130, max_digits=10, verbose_name='(legacy) ঢাকার বাইরে বেস'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='per_km_charge_inside_dhaka',
            field=models.DecimalField(decimal_places=2, default=10, max_digits=10, verbose_name='(legacy) ঢাকার ভিতরে per km'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='per_km_charge_outside_dhaka',
            field=models.DecimalField(decimal_places=2, default=15, max_digits=10, verbose_name='(legacy) ঢাকার বাইরে per km'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='free_delivery_minimum_amount',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10, verbose_name='(deprecated) ফ্রি ডেলিভারি'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='weight_free_kg',
            field=models.DecimalField(decimal_places=2, default=5, max_digits=6, verbose_name='(deprecated) ফ্রি ওজন'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='weight_surcharge_per_kg',
            field=models.DecimalField(decimal_places=2, default=8, max_digits=8, verbose_name='(deprecated) per kg ওজন'),
        ),
        migrations.RunPython(copy_delivery_settings, migrations.RunPython.noop),
    ]
