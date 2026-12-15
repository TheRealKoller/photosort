"""Ablage der automatischen Sicherungen im Host-Verzeichnis (Spec 0685, AK 6 und AK 9)."""

from __future__ import annotations

import os
import stat
from datetime import date
from pathlib import Path

import pytest

from photosort.sicherung import ablage

TAG = date(2026, 12, 15)


def _paar(wurzel: Path, tag: date, inhalt: bytes = b"x") -> tuple[Path, Path]:
    dump = wurzel / f"photosort-{tag.isoformat()}.dump"
    bestand = wurzel / f"photosort-{tag.isoformat()}.bestand.txt"
    dump.write_bytes(inhalt)
    bestand.write_bytes(inhalt)
    return dump, bestand


def _verzeichnisbild(wurzel: Path) -> dict[str, int]:
    """Name -> Inode jedes Eintrags, rekursiv, ohne Symlinks zu folgen."""
    return {
        str(pfad.relative_to(wurzel)): pfad.lstat().st_ino
        for pfad in sorted(wurzel.rglob("*"))
        if pfad.name != "fremd-ziel"
    }


def _fremde(wurzel: Path) -> set[str]:
    """Namen, die dem Muster NICHT folgen oder keine regulaeren Dateien sind."""
    (wurzel / "photosort-2026-12-01.dump.bak").write_bytes(b"b")
    (wurzel / "photosort-2026-13-45.dump").write_bytes(b"b")
    (wurzel / "photosort-2026-13-45.bestand.txt").write_bytes(b"b")
    (wurzel / "Photosort-2026-12-03.dump").write_bytes(b"b")
    (wurzel / "Photosort-2026-12-03.bestand.txt").write_bytes(b"b")
    (wurzel / "photosort-2026-12-04.dump").mkdir()
    (wurzel / "photosort-2026-12-04.bestand.txt").mkdir()
    ziel = wurzel.parent / "fremd-ziel"
    ziel.write_bytes(b"ziel")
    (wurzel / "photosort-2026-12-05.dump").symlink_to(ziel)
    (wurzel / "photosort-2026-12-05.bestand.txt").symlink_to(ziel)
    (wurzel / "notizen.txt").write_bytes(b"b")
    return {
        "photosort-2026-12-01.dump.bak",
        "photosort-2026-13-45.dump",
        "photosort-2026-13-45.bestand.txt",
        "Photosort-2026-12-03.dump",
        "Photosort-2026-12-03.bestand.txt",
        "photosort-2026-12-04.dump",
        "photosort-2026-12-04.bestand.txt",
        "photosort-2026-12-05.dump",
        "photosort-2026-12-05.bestand.txt",
        "notizen.txt",
    }


@pytest.fixture
def wurzel(tmp_path: Path) -> Path:
    pfad = tmp_path / "sicherungen"
    pfad.mkdir()
    return pfad


def test_only_complete_pairs_count(wurzel: Path) -> None:
    _paar(wurzel, date(2026, 12, 13))
    (wurzel / "photosort-2026-12-14.bestand.txt").write_bytes(b"x")
    (wurzel / "photosort-2026-12-12.dump").write_bytes(b"x")
    assert set(ablage.gueltige(wurzel)) == {date(2026, 12, 13)}


def test_foreign_names_are_neither_counted_nor_touched(wurzel: Path) -> None:
    fremde = _fremde(wurzel)
    _paar(wurzel, date(2026, 12, 10))
    vorher = _verzeichnisbild(wurzel)

    assert set(ablage.gueltige(wurzel)) == {date(2026, 12, 10)}
    ablage.reste_raeumen(wurzel)
    ablage.aufraeumen(wurzel, set())

    nachher = _verzeichnisbild(wurzel)
    for name in fremde:
        assert nachher[name] == vorher[name]
    assert (wurzel.parent / "fremd-ziel").read_bytes() == b"ziel"
    assert "photosort-2026-12-10.dump" not in nachher


def test_remnants_and_work_directory_are_cleared_but_pairs_stay(wurzel: Path) -> None:
    paar = _paar(wurzel, date(2026, 12, 13))
    (wurzel / "photosort-2026-12-14.bestand.txt").write_bytes(b"rest")
    (wurzel / "photosort-2026-12-11.dump").write_bytes(b"rest")
    arbeit = wurzel / ".arbeit"
    arbeit.mkdir()
    (arbeit / "photosort-2026-12-14.dump").write_bytes(b"halb")
    (arbeit / "photosort-2026-12-14.bestand.txt").write_bytes(b"halb")
    (arbeit / "fremd.txt").write_bytes(b"f")
    inodes = [p.stat().st_ino for p in paar]

    ablage.reste_raeumen(wurzel)

    assert sorted(p.name for p in wurzel.iterdir() if p.name != ".arbeit") == sorted(
        p.name for p in paar
    )
    assert [p.stat().st_ino for p in paar] == inodes
    assert [p.name for p in arbeit.iterdir()] == ["fremd.txt"]


def test_missing_work_directory_is_created_private(wurzel: Path) -> None:
    ablage.reste_raeumen(wurzel)
    assert stat.S_IMODE((wurzel / ".arbeit").stat().st_mode) == 0o700


def test_work_directory_that_is_a_symlink_is_refused(wurzel: Path, tmp_path: Path) -> None:
    fremd = tmp_path / "anderswo"
    fremd.mkdir()
    (fremd / "photosort-2026-12-14.dump").write_bytes(b"fremd")
    (wurzel / ".arbeit").symlink_to(fremd)
    with pytest.raises(ablage.AblageFehler):
        ablage.reste_raeumen(wurzel)
    assert (fremd / "photosort-2026-12-14.dump").read_bytes() == b"fremd"


def test_prepare_makes_the_directory_private(wurzel: Path) -> None:
    wurzel.chmod(0o755)
    ablage.vorbereiten(wurzel)
    assert stat.S_IMODE(wurzel.stat().st_mode) == 0o700


def test_takeover_renames_inventory_first_then_backup_with_private_modes(
    wurzel: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ablage.reste_raeumen(wurzel)
    dump, bestand = ablage.arbeitsdateien(wurzel, TAG)
    alte_umask = os.umask(0o022)
    try:
        dump.write_bytes(b"dump")
        ablage.bestand_schreiben(bestand, b"bestand")
    finally:
        os.umask(alte_umask)
    reihenfolge: list[str] = []
    echtes_replace = os.replace

    def protokolliert(quelle: str | Path, ziel: str | Path) -> None:
        reihenfolge.append(Path(ziel).name)
        echtes_replace(quelle, ziel)

    monkeypatch.setattr(os, "replace", protokolliert)
    ablage.uebernehmen(wurzel, TAG)

    assert reihenfolge == ["photosort-2026-12-15.bestand.txt", "photosort-2026-12-15.dump"]
    assert set(ablage.gueltige(wurzel)) == {TAG}
    for name in reihenfolge:
        assert stat.S_IMODE((wurzel / name).stat().st_mode) == 0o600


def test_failed_rename_between_both_leaves_no_valid_pair(
    wurzel: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ablage.reste_raeumen(wurzel)
    dump, bestand = ablage.arbeitsdateien(wurzel, TAG)
    dump.write_bytes(b"dump")
    ablage.bestand_schreiben(bestand, b"bestand")
    echtes_replace = os.replace
    aufrufe: list[int] = []

    def zweites_scheitert(quelle: str | Path, ziel: str | Path) -> None:
        aufrufe.append(1)
        if len(aufrufe) == 2:
            raise OSError("platte voll")
        echtes_replace(quelle, ziel)

    monkeypatch.setattr(os, "replace", zweites_scheitert)
    with pytest.raises(OSError):
        ablage.uebernehmen(wurzel, TAG)
    assert ablage.gueltige(wurzel) == {}


def test_inventory_file_is_private_regardless_of_umask(wurzel: Path) -> None:
    alte_umask = os.umask(0)
    try:
        ablage.bestand_schreiben(wurzel / "b.txt", b"x")
    finally:
        os.umask(alte_umask)
    assert stat.S_IMODE((wurzel / "b.txt").stat().st_mode) == 0o600


def test_cleanup_removes_only_pattern_files_not_kept(wurzel: Path) -> None:
    for tag in (date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)):
        _paar(wurzel, tag)
    behalten = _paar(wurzel, date(2026, 12, 3))
    ablage.aufraeumen(wurzel, {date(2026, 12, 3)})
    assert sorted(p.name for p in wurzel.iterdir()) == sorted(p.name for p in behalten)


def test_valid_backups_map_each_date_to_its_dump(wurzel: Path) -> None:
    alt, _ = _paar(wurzel, date(2026, 12, 13))
    neu, _ = _paar(wurzel, date(2026, 12, 14))
    assert ablage.gueltige(wurzel) == {date(2026, 12, 13): alt, date(2026, 12, 14): neu}
