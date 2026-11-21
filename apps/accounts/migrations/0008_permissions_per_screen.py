"""Permissions split per screen and action: existing roles keep exactly what they could do."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def convert(apps, schema_editor):
    from apps.core.access import ALLOWED, normalize

    AccessRole = apps.get_model("accounts", "AccessRole")
    for role in AccessRole.objects.all():
        role.permissions = sorted(set(normalize(role.permissions)) & ALLOWED.get(role.base_role, frozenset()))
        role.save(update_fields=["permissions"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_sign_in_channels")]

    operations = [
        migrations.AddField(model_name="accessrole", name="reviewed_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(
            model_name="accessrole", name="reviewed_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(convert, migrations.RunPython.noop),
    ]
