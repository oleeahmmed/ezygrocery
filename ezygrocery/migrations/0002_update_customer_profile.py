# Generated migration for Customer profile updates
# Database operations are handled by 0008 on the parallel branch; state-only here.

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('ezygrocery', '0001_initial'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AddField(
                    model_name='customer',
                    name='bio',
                    field=models.TextField(blank=True, verbose_name='বায়ো'),
                ),
                migrations.AddField(
                    model_name='customer',
                    name='default_shop',
                    field=models.ForeignKey(
                        blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                        related_name='default_customers', to='ezygrocery.shop',
                        verbose_name='ডিফল্ট দোকান',
                    ),
                ),
                migrations.AlterField(
                    model_name='customer',
                    name='phone',
                    field=models.CharField(blank=True, max_length=15, verbose_name='ফোন নম্বর'),
                ),
                migrations.AlterField(
                    model_name='customer',
                    name='address',
                    field=models.TextField(blank=True, verbose_name='ঠিকানা'),
                ),
                migrations.AlterField(
                    model_name='customer',
                    name='city',
                    field=models.CharField(blank=True, max_length=100, verbose_name='শহর'),
                ),
            ],
        ),
    ]
