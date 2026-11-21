from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0008_permissions_per_screen")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="preferred_theme",
            field=models.CharField(blank=True, choices=[("light", "Light"), ("dark", "Dark")], default="", max_length=5),
        ),
    ]
