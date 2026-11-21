"""Phone numbers are digits only; passwords hold no Arabic characters."""

import pytest
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .conftest import client_for


def test_phone_takes_digits_only(hr, employee):
    c = client_for(hr)
    r = c.patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "0100abc1234"}, format="json")
    assert r.status_code == 400
    assert "phone_number" in str(r.json())
    r = c.patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "+201001234567"}, format="json")
    assert r.status_code == 400


def test_arabic_digits_become_latin(hr, employee):
    r = client_for(hr).patch(f"/api/v1/employees/{employee.id}/", {"phone_number": "٠١٠٠١٢٣٤٥٦٧"}, format="json")
    assert r.status_code == 200
    employee.refresh_from_db()
    assert employee.phone_number == "01001234567"


def test_self_service_phone_digits_only(employee, approved_device):
    r = client_for(employee).patch("/api/v1/me/", {"phone_number": "0100-123"}, format="json")
    assert r.status_code == 400


@pytest.mark.parametrize("password", ["كلمةمرورطويلة1", "Strong#Pass9ب", "Abcdefgh12٣"])
def test_password_rejects_arabic(db, password):
    with pytest.raises(ValidationError):
        validate_password(password)


def test_latin_password_passes(db):
    validate_password("Xy7#kLm2Qp!z")
