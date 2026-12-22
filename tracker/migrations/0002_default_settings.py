from django.db import migrations
def default_settings(apps,schema_editor):
    apps.get_model('tracker','TrackerSettings').objects.using(schema_editor.connection.alias).get_or_create(id=1,defaults={'fiscal_year_start_month':4})

class Migration(migrations.Migration):
    dependencies=[('tracker','0001_initial')]
    operations=[migrations.RunPython(default_settings,migrations.RunPython.noop)]
