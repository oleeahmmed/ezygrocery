# Generated manually — remove hardcoded store branding defaults

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ezygrocery', '0018_category_image_url'),
    ]

    operations = [
        migrations.AlterField(
            model_name='storesettings',
            name='store_name',
            field=models.CharField(blank=True, default='', max_length=200, verbose_name='স্টোরের নাম'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='contact_email',
            field=models.EmailField(blank=True, default='', max_length=254, verbose_name='যোগাযোগ ইমেইল'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='contact_phone',
            field=models.CharField(blank=True, default='', max_length=20, verbose_name='যোগাযোগ নম্বর'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='address',
            field=models.TextField(blank=True, default='', verbose_name='ঠিকানা'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='store_description',
            field=models.TextField(blank=True, default='', verbose_name='স্টোর বিবরণ'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='meta_title',
            field=models.CharField(blank=True, default='', max_length=200, verbose_name='মেটা টাইটেল'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='meta_description',
            field=models.TextField(blank=True, default='', verbose_name='মেটা ডেস্ক্রিপশন'),
        ),
        migrations.AlterField(
            model_name='storesettings',
            name='meta_keywords',
            field=models.TextField(blank=True, default='', verbose_name='মেটা কিওয়ার্ডস'),
        ),
    ]
