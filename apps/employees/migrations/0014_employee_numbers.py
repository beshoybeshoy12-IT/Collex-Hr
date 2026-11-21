from django.db import migrations, models


def pad(apps, schema_editor):
    """Same numbers, written with 5 digits (4254 → 04254) so they sort and match as numbers."""
    Employee = apps.get_model("employees", "Employee")
    for e in Employee._base_manager.all():
        if e.employee_id and e.employee_id.isdigit() and len(e.employee_id) < 5:
            e.employee_id = e.employee_id.zfill(5)
            e.save(update_fields=["employee_id"])


class Migration(migrations.Migration):
    dependencies = [("employees", "0013_job_optional")]

    operations = [
        migrations.AlterField(
            model_name="employee", name="employee_id",
            field=models.CharField(db_index=True, help_text="Permanent employee number (e.g. 00042), assigned automatically",
                                   max_length=20, unique=True),
        ),
        migrations.RunPython(pad, migrations.RunPython.noop),
    ]
