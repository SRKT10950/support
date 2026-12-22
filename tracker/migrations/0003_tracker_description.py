from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('tracker', '0002_default_settings'),
    ]

    operations = [
        migrations.AddField(
            model_name='tracker',
            name='description',
            field=models.TextField(blank=True, default=''),
        ),
    ]
