from io import BytesIO
from uuid import uuid4
import warnings

from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers


class SafeImageField(serializers.FileField):
    """Decode and re-encode small JPEG/PNG images under a generated name."""
    def to_internal_value(self, data):
        upload = super().to_internal_value(data)
        if upload.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Image must be at most 5 MB.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(upload) as image:
                    if image.format not in ("JPEG", "PNG") or image.width * image.height > 16_000_000:
                        raise serializers.ValidationError("Use a JPEG or PNG up to 16 megapixels.")
                    image.load()
                    clean = image.convert("RGB") if image.format == "JPEG" else image.convert("RGBA")
                    out = BytesIO()
                    clean.save(out, format="PNG")
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise serializers.ValidationError("Invalid or unsafe image.")
        return ContentFile(out.getvalue(), name=f"{uuid4().hex}.png")
