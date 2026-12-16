"""Verhaltenstests fuer `scripts/docker-lokal.sh` gegen echte temporaere Repositorien.

Geprueft wird ein Bash-Skript mit echten Vorbedingungen und einem PATH-Attrappenaufbau:
`docker`, `selinuxenabled`, `selinux_check_access` und der auszufuehrende Befehl selbst
liegen als protokollierende Attrappen vorn im PATH; auf dem Entwicklungsrechner liegt ein
echtes `/usr/bin/docker`, deshalb wird die Aufloesung vor jedem Lauf geprueft. Das
Environment ist vollstaendig gesetzt, die Attrappen schreiben jede Argumentliste samt
`cwd` und ausgewaehlter Umgebung in eine Protokolldatei (ADR 0160, Spec 0686).

**Umgebungsisolierung wie bei `test_merge_main_into_branch.py`:** saemtliche `GIT_*`,
`DOCKER_*` und die vom Skript gesetzten Variablen werden aus dem geerbten Environment
entfernt, die Git-Identitaet und `GIT_CONFIG_GLOBAL=/dev/null` werden explizit gesetzt,
`GIT_CEILING_DIRECTORIES` zeigt auf das Elternverzeichnis des Spielplatzes, und jeder
Aufruf traegt ein Timeout. Der PATH enthaelt ausschliesslich die Attrappen und ein
Systemverzeichnis mit Symlinks nur auf die tatsaechlich benoetigten Werkzeuge - kein echtes
`docker` und kein echtes SELinux-Werkzeug.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

REPO_WURZEL = Path(__file__).parents[2]
SKRIPT = REPO_WURZEL / "scripts" / "docker-lokal.sh"
ZEITGRENZE_SEKUNDEN = 60
EXIT_VORBEDINGUNG = 30

SKRIPT_ENV_VARIABLEN = (
    "COMPOSE_PROJECT_NAME",
    "COMPOSE_PROFILES",
    "COMPOSE_FILE",
    "COMPOSE_ENV_FILES",
    "BUILDX_BUILDER",
    "TMPDIR",
    "RUNNER_TEMP",
    "SICHERUNG_VERZEICHNIS",
    "npm_config_cache",
    "PLAYWRIGHT_BROWSERS_PATH",
    "CACHE_SCHREIBEN",
    "CACHE_BAKE_SCHREIBEN",
    "DOCKER_CONTEXT",
    "DOCKER_HOST",
    "DOCKER_TLS",
    "DOCKER_TLS_VERIFY",
    "DOCKER_CERT_PATH",
    "DOCKER_CONFIG",
    "DOCKER_SSH_COMMAND",
)

SYSTEM_WERKZEUGE = (
    "bash",
    "sh",
    "git",
    "realpath",
    "tr",
    "sed",
    "mkdir",
    "awk",
    "find",
    "rm",
    "readlink",
    "dirname",
    "basename",
    "uname",
    "cat",
)

ATTRAYPEN_NAMEN = ("docker", "selinuxenabled", "selinux_check_access", "befehl")

FREMD_IDS = {
    "ATTRAYPEN_FREMD_CONTAINER_IDS": "fremd-container",
    "ATTRAYPEN_FREMD_NETZ_IDS": "fremd-netz",
    "ATTRAYPEN_FREMD_VOLUME_IDS": "fremd-volume",
    "ATTRAYPEN_FREMD_IMAGE_IDS": "fremd-image",
}

ATTRAPPE_QUELLE = r"""import json
import os
import sys
from pathlib import Path

name = Path(sys.argv[0]).name
argv = sys.argv[1:]
protokoll = os.environ.get("ATTRAYPEN_PROTOKOLL")
if protokoll:
    schluessel = json.loads(os.environ.get("ATTRAYPEN_ENV_SCHLUESSEL", "[]"))
    eintrag = {
        "tool": name,
        "argv": argv,
        "cwd": os.getcwd(),
        "env": {schluessel_name: os.environ.get(schluessel_name) for schluessel_name in schluessel},
    }
    with open(protokoll, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(eintrag) + "\n")


def eigene_ids(variable, fremdvariable):
    erwartet = os.environ.get("ATTRAYPEN_FILTER_ERWARTET", "")
    if "--filter" in argv:
        for stelle, arg in enumerate(argv):
            if arg == "--filter" and stelle + 1 < len(argv) and argv[stelle + 1] == erwartet:
                return [x for x in os.environ.get(variable, "").splitlines() if x]
            if arg == f"--filter={erwartet}":
                return [x for x in os.environ.get(variable, "").splitlines() if x]
    return [x for x in os.environ.get(fremdvariable, "").splitlines() if x]


if name == "docker":
    werte = []
    if argv[:1] == ["ps"]:
        werte = eigene_ids("ATTRAYPEN_CONTAINER_IDS", "ATTRAYPEN_FREMD_CONTAINER_IDS")
    elif argv[:2] == ["network", "ls"]:
        werte = eigene_ids("ATTRAYPEN_NETZ_IDS", "ATTRAYPEN_FREMD_NETZ_IDS")
    elif argv[:2] == ["volume", "ls"]:
        werte = eigene_ids("ATTRAYPEN_VOLUME_IDS", "ATTRAYPEN_FREMD_VOLUME_IDS")
    elif argv[:1] == ["images"]:
        werte = eigene_ids("ATTRAYPEN_IMAGE_IDS", "ATTRAYPEN_FREMD_IMAGE_IDS")
    if werte:
        print("\n".join(werte))
    sys.exit(0)
if name == "selinuxenabled":
    sys.exit(int(os.environ.get("ATTRAYPEN_SELINUXENABLED", "0")))
if name == "selinux_check_access":
    sys.exit(int(os.environ.get("ATTRAYPEN_CHECK_ACCESS", "0")))
if name == "befehl":
    ausgabe = os.environ.get("ATTRAYPEN_BEFEHL_AUSGABE", "")
    if ausgabe:
        sys.stdout.write(ausgabe)
    fehler = os.environ.get("ATTRAYPEN_BEFEHL_FEHLER", "")
    if fehler:
        sys.stderr.write(fehler)
    sys.exit(int(os.environ.get("ATTRAYPEN_BEFEHL_EXIT", "0")))
sys.exit(0)
"""


@dataclass(frozen=True)
class Spielplatz:
    wurzel: Path
    haupt: Path
    arbeit: Path
    attrappen: Path
    system_bin: Path
    protokoll: Path

    @property
    def lokal(self) -> Path:
        return self.arbeit / ".docker-lokal"


def _schreibe_ausfuehrbar(pfad: Path, inhalt: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(inhalt, encoding="utf-8")
    pfad.chmod(pfad.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _git_umgebung(wurzel: Path) -> dict[str, str]:
    env = {
        name: wert
        for name, wert in os.environ.items()
        if not name.startswith("GIT_")
        and not name.lower().endswith("_proxy")
        and not name.startswith("DOCKER_")
    }
    env.update(
        {
            "HOME": str(wurzel),
            "GIT_AUTHOR_NAME": "PhotoSort Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "PhotoSort Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(wurzel.parent),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_EDITOR": "true",
        }
    )
    return env


def _git(verzeichnis: Path, *argumente: str, env: dict[str, str]) -> None:
    ergebnis = subprocess.run(
        ["git", *argumente],
        cwd=verzeichnis,
        env=env,
        capture_output=True,
        text=True,
        timeout=ZEITGRENZE_SEKUNDEN,
        check=False,
    )
    if ergebnis.returncode != 0:
        raise AssertionError(
            f"git {' '.join(argumente)} scheiterte: {ergebnis.returncode}\n"
            f"{ergebnis.stdout}\n{ergebnis.stderr}"
        )


def _slug_aus_name(name: str) -> str:
    roh = name.lower()
    ersetzt = "".join(
        zeichen if zeichen in "abcdefghijklmnopqrstuvwxyz0123456789-" else "-" for zeichen in roh
    )
    return ersetzt.lstrip("-")


def baue_spielplatz(
    tmp_path: Path,
    *,
    worktree_name: str = "mein-wt",
    werkzeuge: tuple[str, ...] = ATTRAYPEN_NAMEN,
) -> Spielplatz:
    wurzel = tmp_path / "spielplatz"
    haupt = wurzel / "haupt"
    arbeit = wurzel / worktree_name
    attrappen = wurzel / "attrappen"
    system_bin = wurzel / "system-bin"
    protokoll = wurzel / "protokoll.jsonl"
    wurzel.mkdir(parents=True)
    haupt.mkdir()
    git_env = _git_umgebung(wurzel)
    _git(haupt, "init", "-q", "-b", "main", env=git_env)
    (haupt / "docker-compose.yml").write_text(
        "services:\n"
        "  redis:\n"
        "    image: redis:7-alpine\n"
        "  postgres:\n"
        "    image: postgres:18-alpine\n",
        encoding="utf-8",
    )
    _git(haupt, "add", "docker-compose.yml", env=git_env)
    _git(haupt, "commit", "-q", "-m", "initial", env=git_env)
    _git(haupt, "worktree", "add", "-q", "-b", "feature/0686", str(arbeit), env=git_env)

    system_bin.mkdir()
    for werkzeug in SYSTEM_WERKZEUGE:
        ziel = shutil.which(werkzeug)
        if ziel is None:
            raise AssertionError(f"Systemwerkzeug fehlt fuer den Test-PATH: {werkzeug}")
        (system_bin / werkzeug).symlink_to(ziel)

    quelle = f"#!{sys.executable}\n{ATTRAPPE_QUELLE}"
    attrappen.mkdir()
    for werkzeug in werkzeuge:
        _schreibe_ausfuehrbar(attrappen / werkzeug, quelle)
    return Spielplatz(
        wurzel=wurzel,
        haupt=haupt,
        arbeit=arbeit,
        attrappen=attrappen,
        system_bin=system_bin,
        protokoll=protokoll,
    )


def basis_env(spielplatz: Spielplatz, **extra: str) -> dict[str, str]:
    env = {
        name: wert
        for name, wert in os.environ.items()
        if not name.startswith(("GIT_", "DOCKER_", "ATTRAYPEN_"))
        and name not in SKRIPT_ENV_VARIABLEN
    }
    filter_erwartet = (
        f"label=com.docker.compose.project=photosort-wt-{_slug_aus_name(spielplatz.arbeit.name)}"
    )
    env.update(
        {
            "HOME": str(spielplatz.wurzel),
            "PATH": f"{spielplatz.attrappen}:{spielplatz.system_bin}",
            "LC_ALL": "C.UTF-8",
            "GIT_AUTHOR_NAME": "PhotoSort Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "PhotoSort Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(spielplatz.wurzel.parent),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_EDITOR": "true",
            "ATTRAYPEN_PROTOKOLL": str(spielplatz.protokoll),
            "ATTRAYPEN_ENV_SCHLUESSEL": json.dumps(list(SKRIPT_ENV_VARIABLEN)),
            "ATTRAYPEN_FILTER_ERWARTET": filter_erwartet,
            "ATTRAYPEN_SELINUXENABLED": "0",
            "ATTRAYPEN_CHECK_ACCESS": "0",
            "ATTRAYPEN_BEFEHL_EXIT": "0",
            "ATTRAYPEN_CONTAINER_IDS": "",
            "ATTRAYPEN_NETZ_IDS": "",
            "ATTRAYPEN_VOLUME_IDS": "",
            "ATTRAYPEN_IMAGE_IDS": "",
            **FREMD_IDS,
        }
    )
    env.update(extra)
    return env


def pruefe_attrappen(attrappen: Path, system_bin: Path, env: dict[str, str]) -> None:
    """Vorspann vor jedem Lauf: PATH zeigt auf die Attrappen, nie auf ein echtes Werkzeug."""
    pfad = env["PATH"]
    assert pfad == f"{attrappen}:{system_bin}", (
        f"PATH besteht nicht genau aus Attrappen und Systemsymlinks: {pfad!r}"
    )
    for werkzeug in ATTRAYPEN_NAMEN:
        datei = attrappen / werkzeug
        if datei.exists():
            gefunden = shutil.which(werkzeug, path=pfad)
            assert gefunden == str(datei), (
                f"Attrappe fuer {werkzeug!r} nicht vorn im PATH: {gefunden!r} statt {str(datei)!r}"
            )
        else:
            assert shutil.which(werkzeug, path=pfad) is None, (
                f"{werkzeug!r} fehlt absichtlich als Attrappe, ist aber im PATH auffindbar"
            )
    assert shutil.which("docker", path=pfad) == str(attrappen / "docker")


def lauf(
    spielplatz: Spielplatz,
    *argumente: str,
    cwd: Path | None = None,
    env_extra: dict[str, str] | None = None,
    werkzeuge_dir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    werkzeuge = werkzeuge_dir or spielplatz.attrappen
    env = basis_env(spielplatz, **(env_extra or {}))
    env["PATH"] = f"{werkzeuge}:{spielplatz.system_bin}"
    pruefe_attrappen(werkzeuge, spielplatz.system_bin, env)
    spielplatz.protokoll.unlink(missing_ok=True)
    return subprocess.run(
        [str(SKRIPT), *argumente],
        cwd=cwd or spielplatz.arbeit,
        env=env,
        capture_output=True,
        text=True,
        timeout=ZEITGRENZE_SEKUNDEN,
        check=False,
    )


def _protokoll(spielplatz: Spielplatz) -> list[dict[str, Any]]:
    if not spielplatz.protokoll.exists():
        raise AssertionError("Protokolldatei fehlt - die Attrappe wurde nie erreicht.")
    zeilen = spielplatz.protokoll.read_text(encoding="utf-8").splitlines()
    return [json.loads(zeile) for zeile in zeilen if zeile.strip()]


def aufrufe(spielplatz: Spielplatz, werkzeug: str | None = None) -> list[dict[str, Any]]:
    eintraege = _protokoll(spielplatz)
    if werkzeug is None:
        return eintraege
    return [eintrag for eintrag in eintraege if eintrag["tool"] == werkzeug]


def keine_aufrufe(spielplatz: Spielplatz, werkzeug: str | None = None) -> None:
    if not spielplatz.protokoll.exists():
        return
    assert aufrufe(spielplatz, werkzeug) == []


def befehl_aufruf(spielplatz: Spielplatz) -> dict[str, Any]:
    treffer = aufrufe(spielplatz, "befehl")
    assert len(treffer) == 1, f"erwartet genau ein Befehl, gesehen: {treffer}"
    return treffer[0]


def test_die_attrappen_loesen_vorn_im_path_auf(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    env = basis_env(spielplatz)

    assert shutil.which("docker", path=env["PATH"]) == str(spielplatz.attrappen / "docker")
    assert shutil.which("selinuxenabled", path=env["PATH"]) == str(
        spielplatz.attrappen / "selinuxenabled"
    )
    assert shutil.which("selinux_check_access", path=env["PATH"]) == str(
        spielplatz.attrappen / "selinux_check_access"
    )
    assert env["PATH"].split(":")[0] == str(spielplatz.attrappen)


@pytest.mark.parametrize(
    "argumente",
    [
        (),
        ("--",),
        ("aufraeumen", "extra"),
        ("foo",),
        ("-x",),
        ("--aufraeumen",),
    ],
)
def test_ungueltige_aufrufe_endenden_mit_30_ohne_wirkung(
    tmp_path: Path, argumente: tuple[str, ...]
) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(spielplatz, *argumente)

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert ergebnis.stderr.strip()
    keine_aufrufe(spielplatz)
    assert not spielplatz.lokal.exists()


@pytest.mark.parametrize("argumente", [("--", "befehl"), ("aufraeumen",)])
def test_haupt_checkout_wird_abgewiesen(tmp_path: Path, argumente: tuple[str, ...]) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(spielplatz, *argumente, cwd=spielplatz.haupt)

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert ergebnis.stderr.strip()
    keine_aufrufe(spielplatz)
    assert not (spielplatz.haupt / ".docker-lokal").exists()


@pytest.mark.parametrize("argumente", [("--", "befehl"), ("aufraeumen",)])
def test_ausserhalb_eines_repositoriums_wird_abgewiesen(
    tmp_path: Path, argumente: tuple[str, ...]
) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    draussen = spielplatz.wurzel / "draussen"
    draussen.mkdir()

    ergebnis = lauf(spielplatz, *argumente, cwd=draussen)

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert ergebnis.stderr.strip()
    keine_aufrufe(spielplatz)
    assert not (draussen / ".docker-lokal").exists()


@pytest.mark.parametrize("modus", [("--", "befehl"), ("aufraeumen",)])
def test_docker_lokal_als_symlink_nach_aussen_wird_abgewiesen(
    tmp_path: Path, modus: tuple[str, ...]
) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    aussen = spielplatz.wurzel / "aussen"
    aussen.mkdir()
    spielplatz.lokal.symlink_to(aussen, target_is_directory=True)

    ergebnis = lauf(spielplatz, *modus)

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert ergebnis.stderr.strip()
    keine_aufrufe(spielplatz)
    assert list(aussen.iterdir()) == []


@pytest.mark.parametrize(
    "unterpfad",
    ["tmp", "runner-temp", "sicherungen", "cache", "cache/npm", "cache/playwright"],
)
def test_symlink_unter_docker_lokal_wird_abgewiesen(tmp_path: Path, unterpfad: str) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    aussen = spielplatz.wurzel / "aussen"
    aussen.mkdir()
    ziel = spielplatz.lokal / unterpfad
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.symlink_to(aussen, target_is_directory=True)

    ergebnis = lauf(spielplatz, "--", "befehl")

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert ergebnis.stderr.strip()
    keine_aufrufe(spielplatz)
    assert list(aussen.iterdir()) == []


def test_selinux_check_access_mit_richtigen_argumenten_und_befehl_laeuft(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(spielplatz, "--", "befehl", "arg1", "arg2")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert ergebnis.stdout == ""
    assert ergebnis.stderr == ""
    selinux_aufrufe = aufrufe(spielplatz, "selinux_check_access")
    assert len(selinux_aufrufe) == 1
    assert selinux_aufrufe[0]["argv"] == [
        "unconfined_u:unconfined_r:unconfined_t:s0",
        "unconfined_u:unconfined_r:container_runtime_t:s0",
        "process2",
        "nnp_transition",
    ]
    befehl = befehl_aufruf(spielplatz)
    assert befehl["argv"] == ["arg1", "arg2"]
    assert Path(befehl["cwd"]) == spielplatz.arbeit


def test_selinux_verweigerte_regel_bricht_vor_dem_befehl_ab(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(spielplatz, "--", "befehl", env_extra={"ATTRAYPEN_CHECK_ACCESS": "1"})

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert "docs/setup.md" in ergebnis.stderr
    keine_aufrufe(spielplatz, "befehl")
    keine_aufrufe(spielplatz, "docker")
    assert not spielplatz.lokal.exists()


def test_selinux_aus_ueberspringt_die_pruefung(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    werkzeuge = _nur_attrappen(spielplatz, "docker", "selinuxenabled", "befehl")

    ergebnis = lauf(
        spielplatz,
        "--",
        "befehl",
        env_extra={"ATTRAYPEN_SELINUXENABLED": "1"},
        werkzeuge_dir=werkzeuge,
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert befehl_aufruf(spielplatz)["argv"] == []


def test_fehlendes_selinuxenabled_bricht_ab(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    werkzeuge = _nur_attrappen(spielplatz, "docker", "selinux_check_access", "befehl")

    ergebnis = lauf(spielplatz, "--", "befehl", werkzeuge_dir=werkzeuge)

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert "docs/setup.md" in ergebnis.stderr
    keine_aufrufe(spielplatz, "befehl")
    assert not spielplatz.lokal.exists()


def test_fehlendes_selinux_check_access_bricht_bei_aktivem_selinux_ab(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    werkzeuge = _nur_attrappen(spielplatz, "docker", "selinuxenabled", "befehl")

    ergebnis = lauf(spielplatz, "--", "befehl", werkzeuge_dir=werkzeuge)

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert "docs/setup.md" in ergebnis.stderr
    keine_aufrufe(spielplatz, "befehl")
    assert not spielplatz.lokal.exists()


def _nur_attrappen(spielplatz: Spielplatz, *namen: str) -> Path:
    ziel = spielplatz.wurzel / ("attrappen-" + "-".join(namen))
    if ziel.exists():
        return ziel
    ziel.mkdir()
    quelle = f"#!{sys.executable}\n{ATTRAPPE_QUELLE}"
    for name in namen:
        _schreibe_ausfuehrbar(ziel / name, quelle)
    return ziel


@pytest.mark.parametrize(
    ("verzeichnisname", "slug"),
    [
        ("mein-wt", "mein-wt"),
        ("Mein Baum Ä", "mein-baum--"),
        ("-Start Haupt-Ä", "start-haupt--"),
        ("MeinWT_1", "meinwt-1"),
    ],
)
def test_slug_und_umgebung_werden_aus_dem_arbeitsbaum_gebildet(
    tmp_path: Path, verzeichnisname: str, slug: str
) -> None:
    spielplatz = baue_spielplatz(tmp_path, worktree_name=verzeichnisname)

    ergebnis = lauf(spielplatz, "--", "befehl")

    assert ergebnis.returncode == 0, ergebnis.stderr
    env = befehl_aufruf(spielplatz)["env"]
    basis = spielplatz.lokal
    assert env["COMPOSE_PROJECT_NAME"] == f"photosort-wt-{slug}"
    assert env["BUILDX_BUILDER"] == "default"
    assert env["TMPDIR"] == str(basis / "tmp")
    assert env["RUNNER_TEMP"] == str(basis / "runner-temp")
    assert env["SICHERUNG_VERZEICHNIS"] == str(basis / "sicherungen")
    assert env["npm_config_cache"] == str(basis / "cache/npm")
    assert env["PLAYWRIGHT_BROWSERS_PATH"] == str(basis / "cache/playwright")
    assert env["CACHE_SCHREIBEN"] == ""
    assert env["CACHE_BAKE_SCHREIBEN"] == ""
    for pfad in env.values():
        if pfad and pfad.startswith("/") and "docker-lokal" in pfad:
            assert pfad.startswith(str(basis) + "/")
    assert (basis / "tmp").is_dir()
    assert (basis / "runner-temp").is_dir()
    assert (basis / "cache/npm").is_dir()
    assert (basis / "cache/playwright").is_dir()
    assert not (basis / "sicherungen").exists()


def test_leerer_slug_nach_namen_bereinigung_bricht_ab(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path, worktree_name="Ä")

    ergebnis = lauf(spielplatz, "--", "befehl")

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert ergebnis.stderr.strip()
    keine_aufrufe(spielplatz, "befehl")
    keine_aufrufe(spielplatz, "docker")
    assert not spielplatz.lokal.exists()


def test_geerbte_variablen_werden_ueberschrieben(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    geerbt = {
        "COMPOSE_PROJECT_NAME": "photosort",
        "BUILDX_BUILDER": "fremd",
        "TMPDIR": "/tmp/fremd",
        "RUNNER_TEMP": "/tmp/fremd",
        "SICHERUNG_VERZEICHNIS": "/var/lib/fremd",
        "npm_config_cache": "/tmp/fremd",
        "PLAYWRIGHT_BROWSERS_PATH": "/tmp/fremd",
        "CACHE_SCHREIBEN": "-f boese.yml",
        "CACHE_BAKE_SCHREIBEN": "boese",
    }

    ergebnis = lauf(spielplatz, "--", "befehl", env_extra=geerbt)

    assert ergebnis.returncode == 0, ergebnis.stderr
    env = befehl_aufruf(spielplatz)["env"]
    assert env["COMPOSE_PROJECT_NAME"] == "photosort-wt-mein-wt"
    assert env["BUILDX_BUILDER"] == "default"
    assert env["TMPDIR"] == str(spielplatz.lokal / "tmp")
    assert env["RUNNER_TEMP"] == str(spielplatz.lokal / "runner-temp")
    assert env["SICHERUNG_VERZEICHNIS"] == str(spielplatz.lokal / "sicherungen")
    assert env["npm_config_cache"] == str(spielplatz.lokal / "cache/npm")
    assert env["PLAYWRIGHT_BROWSERS_PATH"] == str(spielplatz.lokal / "cache/playwright")
    assert env["CACHE_SCHREIBEN"] == ""
    assert env["CACHE_BAKE_SCHREIBEN"] == ""


def test_docker_und_compose_steuerumgebung_wird_bereinigt(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    geerbt = {
        "DOCKER_HOST": "tcp://fremder-daemon:2375",
        "DOCKER_TLS": "1",
        "DOCKER_TLS_VERIFY": "1",
        "DOCKER_CERT_PATH": "/tmp/fremde-zertifikate",
        "DOCKER_CONFIG": "/tmp/fremde-docker-konfiguration",
        "DOCKER_SSH_COMMAND": "ssh fremder-host",
        "DOCKER_CONTEXT": "fremder-kontext",
        "COMPOSE_PROFILES": "nicht-im-pruefstack",
        "COMPOSE_FILE": "/tmp/fremde-compose.yml",
        "COMPOSE_ENV_FILES": "/tmp/fremde.env",
    }

    ergebnis = lauf(spielplatz, "--", "befehl", env_extra=geerbt)

    assert ergebnis.returncode == 0, ergebnis.stderr
    env = befehl_aufruf(spielplatz)["env"]
    assert env["DOCKER_CONTEXT"] == "default"
    for schluessel in (
        "DOCKER_HOST",
        "DOCKER_TLS",
        "DOCKER_TLS_VERIFY",
        "DOCKER_CERT_PATH",
        "DOCKER_CONFIG",
        "DOCKER_SSH_COMMAND",
        "COMPOSE_PROFILES",
        "COMPOSE_FILE",
        "COMPOSE_ENV_FILES",
    ):
        assert env[schluessel] is None, f"{schluessel} blieb geerbt: {env[schluessel]!r}"

    ergebnis = lauf(spielplatz, "aufraeumen", env_extra=geerbt)
    assert ergebnis.returncode == 0, ergebnis.stderr
    for eintrag in aufrufe(spielplatz, "docker"):
        assert eintrag["env"]["DOCKER_CONTEXT"] == "default"
        assert eintrag["env"]["DOCKER_HOST"] is None


def test_aufruf_aus_einem_unterverzeichnis_behaelt_arbeitsverzeichnis_und_arbeitsbaum(
    tmp_path: Path,
) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    unter = spielplatz.arbeit / "unter" / "tief"
    unter.mkdir(parents=True)

    ergebnis = lauf(spielplatz, "--", "befehl", cwd=unter)

    assert ergebnis.returncode == 0, ergebnis.stderr
    befehl = befehl_aufruf(spielplatz)
    assert Path(befehl["cwd"]) == unter
    assert befehl["env"]["TMPDIR"] == str(spielplatz.lokal / "tmp")


def test_exit_code_und_ausgabe_des_befehls_werden_durchgereicht(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(
        spielplatz,
        "--",
        "befehl",
        env_extra={
            "ATTRAYPEN_BEFEHL_EXIT": "42",
            "ATTRAYPEN_BEFEHL_AUSGABE": "hallo\n",
            "ATTRAYPEN_BEFEHL_FEHLER": "warnung\n",
        },
    )
    assert ergebnis.returncode == 42
    assert ergebnis.stdout == "hallo\n"
    assert ergebnis.stderr == "warnung\n"


VERBOTENE_DOCKER_BEFEHLE = ("prune", "buildx", "context")


def _docker(spielplatz: Spielplatz) -> list[list[str]]:
    return [eintrag["argv"] for eintrag in aufrufe(spielplatz, "docker")]


def _keine_verbotenen_docker_befehle(spielplatz: Spielplatz) -> None:
    for argv in _docker(spielplatz):
        for wort in VERBOTENE_DOCKER_BEFEHLE:
            assert wort not in argv, f"verbotener Docker-Aufruf: {argv}"


def _erwarteter_filter(spielplatz: Spielplatz) -> str:
    return f"label=com.docker.compose.project=photosort-wt-{_slug_aus_name(spielplatz.arbeit.name)}"


def test_die_docker_attrappe_liefert_ohne_eigenen_labelfilter_eine_fremd_id(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    env = basis_env(spielplatz, ATTRAYPEN_CONTAINER_IDS="eigener-container")

    ohne_filter = subprocess.run(
        [str(spielplatz.attrappen / "docker"), "ps", "-aq"],
        cwd=spielplatz.arbeit,
        env=env,
        capture_output=True,
        text=True,
        timeout=ZEITGRENZE_SEKUNDEN,
        check=False,
    )
    mit_filter = subprocess.run(
        [
            str(spielplatz.attrappen / "docker"),
            "ps",
            "-aq",
            "--filter",
            _erwarteter_filter(spielplatz),
        ],
        cwd=spielplatz.arbeit,
        env=env,
        capture_output=True,
        text=True,
        timeout=ZEITGRENZE_SEKUNDEN,
        check=False,
    )

    assert "fremd-container" in ohne_filter.stdout
    assert "eigener-container" in mit_filter.stdout


def test_aufraeumen_ohne_funde_ist_idempotent_und_nutzt_nur_den_labelfilter(
    tmp_path: Path,
) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    for durchgang in range(2):
        ergebnis = lauf(spielplatz, "aufraeumen")

        assert ergebnis.returncode == 0, f"Durchgang {durchgang}: {ergebnis.stderr}"
        assert ergebnis.stdout == ""
        assert ergebnis.stderr == ""
        assert not spielplatz.lokal.exists()
        docker = _docker(spielplatz)
        listen = [
            argv
            for argv in docker
            if argv[:2] in (["network", "ls"], ["volume", "ls"]) or argv[:1] in (["ps"], ["images"])
        ]
        assert len(listen) == 4, f"Durchgang {durchgang}: {docker}"
        for argv in listen:
            assert "--filter" in argv, argv
            assert argv[argv.index("--filter") + 1] == _erwarteter_filter(spielplatz)
        assert not [argv for argv in docker if argv[:1] in (["rm"], ["run"])]
        _keine_verbotenen_docker_befehle(spielplatz)


def test_aufraeumen_entfernt_genau_die_eigenen_ids(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    env_extra = {
        "ATTRAYPEN_CONTAINER_IDS": "container-1\ncontainer-2",
        "ATTRAYPEN_NETZ_IDS": "netz-1",
        "ATTRAYPEN_VOLUME_IDS": "volume-1",
        "ATTRAYPEN_IMAGE_IDS": "image-1",
    }

    ergebnis = lauf(spielplatz, "aufraeumen", env_extra=env_extra)

    assert ergebnis.returncode == 0, ergebnis.stderr
    docker = _docker(spielplatz)
    entfernt = [
        argv
        for argv in docker
        if argv[:1] == ["rm"] or argv[:2] in (["network", "rm"], ["volume", "rm"], ["image", "rm"])
    ]
    assert entfernt == [
        ["rm", "-fv", "container-1"],
        ["rm", "-fv", "container-2"],
        ["network", "rm", "netz-1"],
        ["volume", "rm", "volume-1"],
        ["image", "rm", "-f", "image-1"],
    ]
    verboten_gefunden = [argv for argv in docker for fremd in FREMD_IDS.values() if fremd in argv]
    assert verboten_gefunden == []
    _keine_verbotenen_docker_befehle(spielplatz)
    # Kein Entfernen ueber Ressourcennamen oder Projektnamen - nur ueber die gefundenen Ids.
    for argv in entfernt:
        assert "photosort" not in " ".join(argv)


def _zerlege_docker_run(
    argv: list[str],
) -> tuple[list[str], list[str], str, list[str]]:
    """Teilt `docker run …` in Mounts, Labels, Netzmodus und Rest ab dem Image."""
    assert argv[:1] == ["run"], argv
    mounts: list[str] = []
    labels: list[str] = []
    netz: list[str] = []
    stelle = 1
    while stelle < len(argv):
        arg = argv[stelle]
        if arg == "--rm":
            stelle += 1
            continue
        if arg in ("--label", "-v", "--volume", "--network", "--net"):
            wert = argv[stelle + 1]
            if arg == "--label":
                labels.append(wert)
            elif arg in ("-v", "--volume"):
                mounts.append(wert)
            else:
                netz.append(wert)
            stelle += 2
            continue
        break
    assert stelle < len(argv), argv
    return mounts, labels, netz[0] if netz else "", argv[stelle:]


def test_aufraeumen_startet_den_wegwerfcontainer_fuer_root_reste(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    (spielplatz.lokal / "tmp").mkdir(parents=True)
    (spielplatz.lokal / "tmp" / "rest").write_text("x", encoding="utf-8")
    (spielplatz.lokal / "sicherungen").mkdir(parents=True)
    (spielplatz.lokal / "sicherungen" / "rest").write_text("x", encoding="utf-8")
    (spielplatz.lokal / "cache" / "npm").mkdir(parents=True)
    (spielplatz.lokal / "cache" / "npm" / "bleibt").write_text("x", encoding="utf-8")

    ergebnis = lauf(spielplatz, "aufraeumen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    docker = _docker(spielplatz)
    container_lauf = [argv for argv in docker if argv[:1] == ["run"]]
    assert len(container_lauf) == 1, docker
    argv = container_lauf[0]
    assert "--rm" in argv
    assert "--privileged" not in argv
    assert "--security-opt" not in argv
    assert not any(arg in ("-e", "--env", "--env-file") for arg in argv)
    assert "docker.sock" not in " ".join(argv)
    mounts, labels, netz, rest = _zerlege_docker_run(argv)
    assert netz == "none"
    assert labels == [
        f"com.docker.compose.project=photosort-wt-{_slug_aus_name(spielplatz.arbeit.name)}"
    ]
    assert rest[0] == "postgres:18-alpine", argv
    befehl = rest[1:]
    assert befehl[:2] == ["sh", "-c"], befehl
    skript = befehl[2]
    assert "find" in skript
    assert "rm -rf" in skript
    assert "-L" not in skript.split() and "-follow" not in skript.split()

    quellen: set[Path] = set()
    ziele: list[str] = []
    for mount in mounts:
        quelle, ziel, modus = mount.split(":")
        quelle_pfad = Path(quelle)
        assert quelle_pfad.parent == spielplatz.lokal
        assert quelle_pfad != spielplatz.lokal
        assert quelle_pfad.name != "cache"
        assert ziel.startswith("/aufraeumen-")
        assert modus == "Z"
        quellen.add(quelle_pfad)
        ziele.append(ziel)
    assert quellen == {spielplatz.lokal / "tmp", spielplatz.lokal / "sicherungen"}
    assert len(set(ziele)) == len(ziele) == 2
    assert befehl[3] == "sh"
    assert sorted(befehl[4:]) == sorted(ziele)
    assert not (spielplatz.lokal / "tmp").exists()
    assert not (spielplatz.lokal / "sicherungen").exists()
    assert (spielplatz.lokal / "cache" / "npm" / "bleibt").is_file()
    _keine_verbotenen_docker_befehle(spielplatz)


def test_aufraeumen_mit_nur_cache_startet_keinen_container(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    (spielplatz.lokal / "cache" / "npm").mkdir(parents=True)

    ergebnis = lauf(spielplatz, "aufraeumen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not [argv for argv in _docker(spielplatz) if argv[:1] == ["run"]]
    assert (spielplatz.lokal / "cache" / "npm").is_dir()


def test_aufraeumen_mountet_keinen_symlink_eintrag(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)
    aussen = spielplatz.wurzel / "aussen"
    aussen.mkdir()
    (spielplatz.lokal).mkdir()
    (spielplatz.lokal / "link").symlink_to(aussen, target_is_directory=True)

    ergebnis = lauf(spielplatz, "aufraeumen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not [argv for argv in _docker(spielplatz) if argv[:1] == ["run"]]
    assert not (spielplatz.lokal / "link").exists()
    assert aussen.is_dir()


def test_aufraeumen_ohne_docker_lokal_startet_keinen_container(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(spielplatz, "aufraeumen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not [argv for argv in _docker(spielplatz) if argv[:1] == ["run"]]


def test_aufraeumen_prueft_die_selinux_vorbedingung(tmp_path: Path) -> None:
    spielplatz = baue_spielplatz(tmp_path)

    ergebnis = lauf(spielplatz, "aufraeumen", env_extra={"ATTRAYPEN_CHECK_ACCESS": "1"})

    assert ergebnis.returncode == EXIT_VORBEDINGUNG, ergebnis.stderr
    assert "docs/setup.md" in ergebnis.stderr
    keine_aufrufe(spielplatz, "docker")
    assert not spielplatz.lokal.exists()


SKILL_PFAD = ".claude/skills/docker-lokal/SKILL.md"
BROWSE_APP_PFAD = ".claude/skills/browse-app/SKILL.md"
DEVELOPER_PFAD = ".claude/agents/developer.md"
GITHUB_ACCESS_PFAD = ".claude/skills/github-access/SKILL.md"
STUFEN_TEST_PFAD = "scripts/tests/test_github_zugriff_an_einer_stelle.py"


def _lies(relativer_pfad: str) -> str:
    return (REPO_WURZEL / relativer_pfad).read_text(encoding="utf-8")


def _abschnitt(text: str, beginn: str, ende: str) -> str:
    assert beginn in text, f"Abschnitt fehlt: {beginn!r}"
    start = text.index(beginn)
    stopp = text.find(ende, start + len(beginn))
    assert stopp != -1, f"Abschnittsende fehlt: {ende!r}"
    return text[start:stopp]


def test_skript_liegt_und_ist_ausfuehrbar() -> None:
    assert SKRIPT.is_file()
    assert os.access(SKRIPT, os.X_OK), f"{SKRIPT} ist nicht ausfuehrbar"


def test_gitignore_und_prettierignore_fuehren_docker_lokal() -> None:
    for pfad in (".gitignore", ".prettierignore"):
        eintraege = [zeile.strip() for zeile in _lies(pfad).splitlines()]
        assert ".docker-lokal/" in eintraege, f".docker-lokal/ fehlt in {pfad}"


def test_skill_traegt_einstufung_und_gequotete_beschreibung() -> None:
    skill = _lies(SKILL_PFAD)
    assert skill.startswith("---\n"), "Frontmatter fehlt"
    kopf = skill.split("---", 2)[1]
    assert "name: docker-lokal" in kopf.splitlines()
    beschreibungen = [zeile for zeile in kopf.splitlines() if zeile.startswith("description:")]
    assert len(beschreibungen) == 1
    assert beschreibungen[0].startswith('description: "')
    assert beschreibungen[0].endswith('"')
    stufen = [
        zeile for zeile in skill.splitlines() if zeile.startswith("**GitHub-Erlaubnisstufe:**")
    ]
    assert len(stufen) == 1
    assert stufen[0].startswith("**GitHub-Erlaubnisstufe:** keins")

    stufen_test = _lies(STUFEN_TEST_PFAD)
    assert f'"{SKILL_PFAD}": "keins"' in stufen_test
    stufen_tabelle = [
        zeile
        for zeile in _lies(GITHUB_ACCESS_PFAD).splitlines()
        if zeile.startswith("| kein GitHub-Zugriff |")
    ]
    assert len(stufen_tabelle) == 1
    assert "docker-lokal" in stufen_tabelle[0]


def test_skill_enthaelt_die_verbindlichen_leitplanken_und_die_uebersetzungstabelle() -> None:
    skill = _lies(SKILL_PFAD)
    for token in (
        "scripts/docker-lokal.sh",
        "aufraeumen",
        "Exit `30`",
        "com.docker.compose.project",
        "--filter label=com.docker.compose.project=",
        ":Z",
        ":z",
        "docker compose cp",
        "`-q`",
        "`--no-interpolate`",
        "--format json",
        "jq",
        "DOCKER_CONTEXT=default",
        "--privileged",
        "setenforce",
        "semanage permissive",
        "prune",
        "buildx create|use|rm|prune",
        "context use",
        "nicht-im-pruefstack",
        "`uses:`",
        "bake-action",
        "ci-cache",
        "`$GITHUB_ENV`",
        "working-directory",
        "`${{ … }}`",
        "`$TMPDIR/…`",
        "--with-deps",
        "`env -u COMPOSE_PROJECT_NAME`",
        "scripts/docker-lokal.sh -- bash -euo pipefail -c",
        "`set -x`",
        "`docker inspect`",
        "`docker compose logs`",
        "`docker compose exec`",
        "scripts/docker-lokal.sh aufraeumen",
    ):
        assert token in skill, f"{token!r} fehlt in {SKILL_PFAD}"


def test_claude_md_nennt_die_konvention_lokale_docker_laeufe() -> None:
    konventionen = _abschnitt(
        _lies("CLAUDE.md"), "## Konventionen", "## Werkzeugwahl bei Dateiarbeit"
    )
    assert "Lokale Docker-Läufe" in konventionen
    assert "docker-lokal" in konventionen
    assert "ohne eigenen Arbeitsbaum kein Docker-Aufruf" in konventionen


def test_browse_app_verweist_vor_schritt_eins_auf_docker_lokal() -> None:
    browse = _lies(BROWSE_APP_PFAD)
    assert browse.index("docker-lokal") < browse.index("## 1. Stack starten")
    assert "scripts/docker-lokal.sh --" in browse
    assert "scripts/docker-lokal.sh aufraeumen && rm -rf e2e/.auth" in browse
    assert ".docker-lokal" in browse
    for zeile in browse.splitlines():
        gestrichen = zeile.strip()
        assert not gestrichen.startswith(("docker ", "npm ", "npx ")), (
            f"ungefuehrter Befehl in {BROWSE_APP_PFAD}: {gestrichen!r}"
        )


def test_developer_verweist_funktional_auf_docker_lokal() -> None:
    developer = _lies(DEVELOPER_PFAD)
    schritt4 = _abschnitt(
        developer, "## Schritt 4: Abschließender Qualitätscheck", "## Abschlussbericht"
    )
    assert "docker-lokal" in schritt4
    assert "scripts/docker-lokal.sh" in schritt4
    ci_folge = _abschnitt(
        developer,
        "## Folgeauftrag: CI-Fehlschlag beheben",
        "## Folgeauftrag: Abgleich mit `main`",
    )
    assert "docker-lokal" in ci_folge


def test_setup_doku_beschreibt_modul_pruefung_und_rueckweg() -> None:
    setup = _lies("docs/setup.md")
    for token in (
        "photosort-docker-nnp",
        "(allow unconfined_t container_runtime_t (process2 (nnp_transition)))",
        "sudo semodule -i",
        "sudo semodule -r photosort-docker-nnp",
        "selinux_check_access",
        "unconfined_u:unconfined_r:unconfined_t:s0",
        "unconfined_u:unconfined_r:container_runtime_t:s0",
        "getenforce",
        "semanage permissive -l",
        ".docker-lokal/sicherungen",
        "Wegwerf",
    ):
        assert token in setup, f"{token!r} fehlt in docs/setup.md"
    pruefstack = setup[setup.index("## Prüfstack und browsergestützte Oberflächenprüfung") :]
    assert "docker-lokal" in pruefstack
    assert "scripts/docker-lokal.sh" in pruefstack


def test_skript_verwendet_keine_verbotenen_mittel() -> None:
    skript = _lies("scripts/docker-lokal.sh")
    for verboten in (
        "--privileged",
        "label=disable",
        "setenforce",
        "semanage permissive",
        "prune",
        "buildx",
        "context use",
        "docker compose",
    ):
        assert verboten not in skript, f"{verboten!r} darf nicht im Skript stehen"
