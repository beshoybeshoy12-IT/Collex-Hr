"""The organization's names (Arabic / English) and logo on documents."""

from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.core.documents import PdfDoc
from apps.core.utils import company_name

from .conftest import client_for


def _logo(size=(1200, 400)):
    out = BytesIO()
    Image.new("RGBA", size, (90, 30, 200, 255)).save(out, "PNG")
    return SimpleUploadedFile("logo.png", out.getvalue(), content_type="image/png")


def test_names_logo_and_documents(admin, employee):
    c = client_for(admin)
    r = c.patch("/api/v1/settings/", {"company_name_ar": "شركة كولكس", "company_name_en": "Collex Co."}, format="json")
    assert r.status_code == 200 and r.data["has_logo"] is False
    assert company_name("ar") == "شركة كولكس" and company_name("en") == "Collex Co."

    assert c.post("/api/v1/settings/logo/", {"logo": SimpleUploadedFile("x.png", b"nope")}, format="multipart").status_code == 400
    r = c.post("/api/v1/settings/logo/", {"logo": _logo()}, format="multipart")
    assert r.status_code == 200 and r.data["has_logo"] is True
    got = c.get("/api/v1/settings/logo/")
    assert got.status_code == 200 and max(Image.open(BytesIO(b"".join(got.streaming_content))).size) == 800
    got.close()

    # documents still build with the logo in their header, in both languages
    for lang in ("ar", "en"):
        doc = PdfDoc("Test", lang)
        doc.text("x")
        assert doc.build()[:4] == b"%PDF"
    # only organization managers change them; everyone signed in may read
    assert client_for(employee).patch("/api/v1/settings/", {"company_name_ar": "x"}, format="json").status_code == 403
    seen = client_for(employee).get("/api/v1/settings/logo/")
    assert seen.status_code == 200
    seen.close()

    # the login page reads them without signing in
    from rest_framework.test import APIClient

    anon = APIClient()
    assert anon.get("/api/v1/branding/").data["company_name_ar"] == "شركة كولكس"
    public = anon.get("/api/v1/branding/logo/")
    assert public.status_code == 200
    public.close()
    assert anon.patch("/api/v1/settings/", {"company_name_ar": "x"}, format="json").status_code == 401

    assert c.delete("/api/v1/settings/logo/").data["has_logo"] is False
    assert c.get("/api/v1/settings/logo/").status_code == 404
