"""Turn the old single company policy (PayrollSettings) into the default PayrollPolicy."""

from django.db import migrations

POLICY_FIELDS = [
    "daily_rate_divisor", "hourly_rate_divisor", "overtime_multiplier", "deduct_absences",
    "late_penalty_mode", "late_allowance_minutes", "late_penalty_days",
    "apply_social_insurance", "apply_income_tax",
]
DEFAULT_LATE_TIERS = [
    {"from_minutes": 15, "days": 0.25},
    {"from_minutes": 30, "days": 0.5},
    {"from_minutes": 60, "days": 1},
]


def forwards(apps, schema_editor):
    PayrollPolicy = apps.get_model("payroll", "PayrollPolicy")
    PayrollSettings = apps.get_model("payroll", "PayrollSettings")
    if PayrollPolicy.objects.exists():
        return
    old = PayrollSettings.objects.order_by("created_at").first()
    values = {f: getattr(old, f) for f in POLICY_FIELDS} if old else {}
    PayrollPolicy.objects.create(
        name="السياسة العامة",
        description="السياسة الافتراضية لكل الموظفين اللي مش متحدد لهم سياسة.",
        is_default=True,
        late_tiers=DEFAULT_LATE_TIERS,
        **values,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("payroll", "0003_payroll_policy"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
