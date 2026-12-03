"""HEIC-Testdateien ueber die NATIVE pillow_heif-API.

Bewusst nicht ueber `pillow_heif.register_heif_opener()`: Das Pillow-Plugin registriert allein das
Produkt (`photosort/image_codecs.py`); registrierte ein Test es selbst, bliebe ein fehlender Import
in einem dekodierenden Modul unbemerkt.
"""

from __future__ import annotations

import io

import pillow_heif
from PIL import Image
from PIL.ExifTags import IFD

_DATETIME_ORIGINAL_TAG = 36867
_MAKE_TAG = 271
_MAKE = "Apple"


def heic_with_truncated_exif(width: int = 16, height: int = 12) -> bytes:
    """Eine HEIC, deren EXIF-Element mitten im Inhalt abgeschnitten ist; die Bilddaten davor sind
    vollstaendig. `pillow_heif` legt das EXIF-Element hinter den Bildinhalt in `mdat` - der Schnitt
    im Hersteller-Eintrag trifft deshalb nur die Metadaten."""
    image = Image.new("RGB", (width, height), color="red")
    exif = image.getexif()
    exif[_MAKE_TAG] = _MAKE
    exif.get_ifd(IFD.Exif)[_DATETIME_ORIGINAL_TAG] = "2023:08:15 12:30:00"
    buffer = io.BytesIO()
    pillow_heif.from_pillow(image).save(buffer, exif=exif)
    content = buffer.getvalue()

    mdat = content.find(b"mdat")
    make = content.find(_MAKE.encode(), mdat)
    assert 0 < mdat < make, "EXIF-Element liegt nicht hinter dem Bildinhalt"
    return content[: make + 2]
