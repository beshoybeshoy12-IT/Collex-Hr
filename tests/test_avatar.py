"""Profile photo upload from account settings."""

from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.accounts.models import User

from .conftest import client_for

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/profile/avatar/"


def _image(size=(900, 600), fmt="PNG", name="me.png"):
    buf = BytesIO()
    Image.new("RGB", size, (120, 80, 200)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=f"image/{fmt.lower()}")


def test_employee_photo_goes_to_employee_profile(employee):
    c = client_for(employee)
    r = c.post(URL, {"avatar": _image()}, format="multipart")
    assert r.status_code == 200
    assert r.data["avatar"].startswith("http://testserver/media/employees/profile_pics/")
    employee.refresh_from_db()
    with Image.open(employee.profile_picture) as img:
        assert img.size == (512, 512)  # square-cropped and shrunk
    assert c.get("/api/v1/auth/profile/").data["avatar"]
    # the same photo shows in the mobile profile
    assert c.get("/api/v1/me/").data["data"]["user"]["avatar"] == r.data["avatar"]


def test_account_without_profile_and_replace_and_delete(db):
    user = User.objects.create_user(email="ext@x.com", password="Strong-Pass-123", first_name="Ext", last_name="A")
    c = client_for(user)
    first = c.post(URL, {"avatar": _image()}, format="multipart").data["avatar"]
    assert "/media/users/avatars/" in first
    user.refresh_from_db()
    old_name = user.avatar.name
    c.post(URL, {"avatar": _image(fmt="JPEG", name="b.jpg")}, format="multipart")
    user.refresh_from_db()
    assert user.avatar.name != old_name
    assert not user.avatar.storage.exists(old_name)  # replaced file is removed
    r = c.delete(URL)
    assert r.status_code == 200 and r.data["avatar"] is None
    user.refresh_from_db()
    assert not user.avatar


def test_rejects_non_images(employee):
    c = client_for(employee)
    bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
    assert c.post(URL, {"avatar": bad}, format="multipart").status_code == 400
    assert c.post(URL, {}, format="multipart").status_code == 400


def test_requires_login(client):
    assert client.post(URL, {"avatar": _image()}).status_code == 401
