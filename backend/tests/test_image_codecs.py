from __future__ import annotations

import pillow_heif

_FIRST_FIXED_LIBHEIF = (1, 23, 7)


def test_bundled_libheif_has_the_security_fixes() -> None:
    """Die gebuendelte libheif, nicht der Wrapper: libheif 1.23.7 schliesst GHSA-35mc-3887-rr37 und
    begrenzt die Dekodierung; nur deshalb registriert `image_codecs.py` den Opener ohne
    `decode_threads=0` (Sicherheitskonzept 0003, ADR 0142)."""
    version = tuple(int(part) for part in pillow_heif.libheif_version().split(".")[:3])

    assert version >= _FIRST_FIXED_LIBHEIF, (
        f"libheif {pillow_heif.libheif_version()} liegt unter 1.23.7 - siehe "
        "specs/architecture/0003-securitykonzept.md (HEIC) und ADR 0142"
    )
