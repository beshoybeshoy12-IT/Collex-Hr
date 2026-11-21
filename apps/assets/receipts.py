"""
Receipts and invoices kept with a custody settlement or return.

Limits keep storage small: at most MAX_FILES per settlement, PDFs up to
MAX_PDF_BYTES, photos up to MAX_IMAGE_BYTES on upload and then shrunk to a
JPEG of at most IMAGE_MAX_SIDE px (a phone photo ends up a few hundred KB).
The type is read from the file's first bytes, not from its name.
"""
from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from rest_framework import serializers

MAX_FILES = 5
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_IMAGE_BYTES = 10 * 1024 * 1024
IMAGE_MAX_SIDE = 1600


def _kind(head: bytes) -> str | None:
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"\xff\xd8\xff") or head.startswith(b"\x89PNG") or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"):
        return "image"
    return None


def validate(files):
    """Check count, type and size; raise a field error naming the file."""
    if len(files) > MAX_FILES:
        raise serializers.ValidationError({"files": f"Up to {MAX_FILES} files."})
    for f in files:
        head = f.read(16)
        f.seek(0)
        kind = _kind(head)
        if kind is None:
            raise serializers.ValidationError({"files": f"{f.name}: only images (JPG, PNG, WEBP) or PDF."})
        limit = MAX_PDF_BYTES if kind == "pdf" else MAX_IMAGE_BYTES
        if f.size > limit:
            raise serializers.ValidationError({"files": f"{f.name}: larger than {limit // (1024 * 1024)} MB."})
        if kind == "image":
            from PIL import Image

            try:
                Image.open(f).verify()
            except Exception:
                raise serializers.ValidationError({"files": f"{f.name}: the image can't be read."})
            finally:
                f.seek(0)


def store(assignment, files, kind="RECEIPT"):
    """Save the (already validated) files with the handover; photos are shrunk to a small JPEG."""
    from PIL import Image, ImageOps

    from .models import AssetAttachment

    for f in files:
        head = f.read(16)
        f.seek(0)
        stem = f.name.rsplit(".", 1)[0][:200] or "receipt"
        if _kind(head) == "pdf":
            content, name, ctype = ContentFile(f.read()), f"{stem}.pdf", "application/pdf"
        else:
            img = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
            img.thumbnail((IMAGE_MAX_SIDE, IMAGE_MAX_SIDE), Image.LANCZOS)
            out = BytesIO()
            img.save(out, "JPEG", quality=80, optimize=True)
            content, name, ctype = ContentFile(out.getvalue()), f"{stem}.jpg", "image/jpeg"
        attachment = AssetAttachment(assignment=assignment, kind=kind, name=name, content_type=ctype, size=content.size)
        attachment.file.save(f"{uuid4().hex}.{name.rsplit('.', 1)[1]}", content, save=False)
        attachment.save()
