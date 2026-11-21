from django.db import migrations


def leave_store(apps, schema_editor):
    """An item with an employee is in no store; HR chooses the store when it is returned."""
    Asset = apps.get_model("assets", "Asset")
    Asset.objects.filter(status="ASSIGNED").update(store=None)


class Migration(migrations.Migration):
    dependencies = [("assets", "0008_signed_acknowledgment")]
    operations = [migrations.RunPython(leave_store, migrations.RunPython.noop)]
