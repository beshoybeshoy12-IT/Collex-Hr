"""Create the system permission role of each level with the original fixed permissions."""

from django.db import migrations

SYSTEM_ROLES = [
    ("HR / back office", "HR_MANAGER", "Default for back-office users without a custom role."),
    ("Department manager", "DEPT_MANAGER", "Default for team managers without a custom role."),
    ("Employee", "EMPLOYEE", "Self-service only."),
]


def forwards(apps, schema_editor):
    from apps.core.access import DEFAULTS

    AccessRole = apps.get_model("accounts", "AccessRole")
    for name, level, description in SYSTEM_ROLES:
        if not AccessRole.objects.filter(is_system=True, base_role=level).exists():
            AccessRole.objects.create(
                name=name, base_role=level, description=description, is_system=True,
                permissions=sorted(DEFAULTS[level]),
            )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_access_roles")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
