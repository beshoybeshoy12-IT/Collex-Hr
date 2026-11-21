"""API errors follow the dashboard's language; every message in the code has an Arabic text."""

from pathlib import Path

from django.conf import settings

from apps.core.error_catalog import collect
from apps.core.error_catalog_ar import CATALOG
from apps.core.error_language import to_arabic

from .conftest import client_for


def test_every_error_message_has_an_arabic_text():
    found = collect(Path(settings.BASE_DIR) / "apps")
    missing = {msg: where for msg, where in found.items() if msg not in CATALOG}
    assert not missing, f"Add these to apps/core/error_catalog_ar.py: {missing}"


def test_messages_with_values_and_builtins():
    assert to_arabic("The payroll of 2026-10 is already approved; this action can't change it.") == \
        "اعتُمدت رواتب شهر 2026-10 بالفعل، فلا يمكن لهذا الإجراء تغييرها."
    assert to_arabic("This field is required.") == "هذا الحقل مطلوب."
    assert to_arabic("serial_number: asset with this serial number already exists.") == \
        "الرقم التسلسلي: هذه القيمة مسجلة من قبل."
    assert to_arabic("This custody is not available (Assigned).") == "هذه العهدة غير متاحة (مُسلَّمة)."
    assert to_arabic("This department is used by 3 employee(s) (archived included) and can't be deleted. "
                     "Deactivate it instead.").startswith("هذا القسم مرتبط بـ 3 موظف")


def test_api_answers_in_the_ui_language(hr):
    c = client_for(hr)
    ar = c.post("/api/v1/assets/stores/", {}, format="json", HTTP_ACCEPT_LANGUAGE="ar")
    assert ar.status_code == 400 and ar.data["error"]["message"] == "الاسم: هذا الحقل مطلوب."
    assert ar.data["error"]["details"]["name"] == ["هذا الحقل مطلوب."]
    en = c.post("/api/v1/assets/stores/", {}, format="json", HTTP_ACCEPT_LANGUAGE="en")
    assert en.data["error"]["message"] == "name: This field is required."
