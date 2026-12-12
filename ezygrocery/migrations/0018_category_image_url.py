from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ezygrocery', '0017_user_email_manager'),
    ]

    operations = [
        migrations.AddField(
            model_name='category',
            name='image_url',
            field=models.URLField(
                blank=True,
                help_text='Remote image URL when no file is uploaded',
                max_length=500,
                verbose_name='ছবি URL',
            ),
        ),
    ]
