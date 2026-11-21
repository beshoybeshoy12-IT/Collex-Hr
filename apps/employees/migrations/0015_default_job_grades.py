"""
The standard job levels ship with the system: a new installation starts with them.

Created only when no level exists yet, so a company's own levels (renamed, reordered,
with pay bands) are never touched. Pay bands are left empty — each company sets its own.
"""

from django.db import migrations

DEFAULT_GRADES = [
    ("مجلس الإدارة", "Board of directors",
     "ملاك الشركة وأعضاء مجلس إدارتها: أعلى سلطة فيها، يعتمدون الاستراتيجية ويعيّنون الإدارة العليا."),
    ("الإدارة العليا", "Top management",
     "رئاسة الشركة والقطاعات: تضع الاستراتيجية وتعتمد القرارات الكبرى."),
    ("الإدارة الوسطى", "Middle management",
     "مديرو الإدارات: يحوّلون الخطط إلى أعمال ويقودون المديرين والمشرفين."),
    ("إشرافي", "Supervisory",
     "رؤساء الأقسام والمشرفون: يتابعون العمل اليومي لفريق."),
    ("تخصصي", "Professional",
     "أصحاب التخصص والخبرة: محاسب، مهندس، أخصائي…"),
    ("تنفيذي", "Operational",
     "الأعمال التنفيذية والمساندة."),
]


def create_defaults(apps, schema_editor):
    JobGrade = apps.get_model("employees", "JobGrade")
    if JobGrade.objects.exists():
        return
    for rank, (name, name_en, description) in enumerate(DEFAULT_GRADES, start=1):
        JobGrade.objects.create(name=name, name_en=name_en, description=description, rank=rank)


class Migration(migrations.Migration):
    dependencies = [("employees", "0014_employee_numbers")]

    operations = [migrations.RunPython(create_defaults, migrations.RunPython.noop)]
