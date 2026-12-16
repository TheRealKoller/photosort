#!/usr/bin/env bash
#
# Einziger Eingang fuer lokale Docker-Laeufe eines Agenten (ADR 0160, Spec 0686).
#
# Aufruf:
#   scripts/docker-lokal.sh -- <befehl …>
#   scripts/docker-lokal.sh aufraeumen
#
# Jede verletzte Vorbedingung endet mit Exit 30 und einer Begruendung auf stderr, bevor
# etwas ausgefuehrt oder angelegt wird. Das Ziel ist immer der Arbeitsbaum des aktuellen
# Verzeichnisses - kein "cd $(dirname "$0")".
#
# Verhalten zugesichert durch scripts/tests/test_docker_lokal.py.

set -euo pipefail

readonly EXIT_VORBEDINGUNG=30

# Wie merge-main-into-branch.sh: keine Umleitung ueber geerbte Git-Variablen.
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE GIT_OBJECT_DIRECTORY \
    GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT

# Immer den lokalen Standard-Daemon ansprechen und keine fremden Compose-Dateien, Env-Dateien
# oder Profile erben (COMPOSE_PROFILES koennte den Profilstapel ausserhalb des Arbeitsbaums
# aktivieren).
unset DOCKER_HOST DOCKER_TLS DOCKER_TLS_VERIFY DOCKER_CERT_PATH DOCKER_CONTEXT DOCKER_CONFIG \
    DOCKER_SSH_COMMAND
unset COMPOSE_PROFILES COMPOSE_FILE COMPOSE_ENV_FILES
export DOCKER_CONTEXT=default

abbruch() {
    printf 'docker-lokal: %s\n' "$1" >&2
    exit "$EXIT_VORBEDINGUNG"
}

# --- Aufrufform ---------------------------------------------------------------------------
modus=""
befehl=()
if [[ $# -eq 0 ]]; then
    abbruch "Aufruf: scripts/docker-lokal.sh -- <befehl …> oder scripts/docker-lokal.sh aufraeumen."
elif [[ "$1" == "aufraeumen" ]]; then
    if [[ $# -ne 1 ]]; then
        abbruch "aufraeumen nimmt keine weiteren Argumente."
    fi
    modus="aufraeumen"
elif [[ "$1" == "--" ]]; then
    shift
    if [[ $# -eq 0 ]]; then
        abbruch "Nach '--' fehlt der auszufuehrende Befehl."
    fi
    modus="befehl"
    befehl=("$@")
else
    abbruch "Unbekannte Aufrufform. Erlaubt: scripts/docker-lokal.sh -- <befehl …> oder scripts/docker-lokal.sh aufraeumen."
fi

# --- Vorbedingung (a): verbundener Arbeitsbaum --------------------------------------------
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    abbruch "das aktuelle Arbeitsverzeichnis liegt in keinem Git-Repositorium."
fi

git_verzeichnis="$(git rev-parse --path-format=absolute --git-dir 2>/dev/null || true)"
git_gemeinsam="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
if [[ -z "$git_verzeichnis" || -z "$git_gemeinsam" ]]; then
    abbruch "Git-Verzeichnis oder gemeinsames Git-Verzeichnis liess sich nicht bestimmen."
fi
if [[ "$git_verzeichnis" == "$git_gemeinsam" ]]; then
    abbruch "dies ist der Haupt-Checkout (Git-Verzeichnis gleich gemeinsamem Verzeichnis). Lokale Docker-Laeufe sind nur in einem eigenen Arbeitsbaum erlaubt."
fi

toplevel="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$toplevel" ]]; then
    abbruch "die Arbeitsbaumwurzel liess sich nicht bestimmen."
fi

# --- Vorbedingung (b): Pfade ohne Symlink und im Arbeitsbaum ------------------------------
if [[ "$toplevel" != /* ]]; then
    abbruch "die Arbeitsbaumwurzel ist kein absoluter Pfad: $toplevel"
fi
if [[ -L "$toplevel" ]]; then
    abbruch "die Arbeitsbaumwurzel ist ein Symlink: $toplevel"
fi
toplevel_real="$(realpath -e -- "$toplevel" 2>/dev/null || true)"
if [[ -z "$toplevel_real" || "$toplevel_real" != "$toplevel" ]]; then
    abbruch "die Arbeitsbaumwurzel ist nicht real aufgeloest oder liegt ueber einen Symlink woanders: $toplevel"
fi

basis="$toplevel/.docker-lokal"

pruefe_pfad() {
    local pfad="$1" aufgeloest
    if [[ -L "$pfad" ]]; then
        abbruch "Pfad ist ein Symlink: $pfad"
    fi
    aufgeloest="$(realpath -m -- "$pfad" 2>/dev/null || true)"
    if [[ -z "$aufgeloest" || "$aufgeloest" != "$pfad" ]]; then
        abbruch "Pfad ist ein Symlink oder zeigt aus dem Arbeitsbaum heraus: $pfad"
    fi
    case "$aufgeloest" in
        "$toplevel"/*) ;;
        *) abbruch "Pfad zeigt aus dem Arbeitsbaum heraus: $pfad" ;;
    esac
}

pruefe_pfad "$basis"
for unterpfad in tmp runner-temp sicherungen cache cache/npm cache/playwright; do
    pruefe_pfad "$basis/$unterpfad"
done

# --- Vorbedingung (c): SELinux-Regel vorhanden --------------------------------------------
if ! command -v selinuxenabled >/dev/null 2>&1; then
    abbruch "selinuxenabled fehlt. Einrichtung und Pruefung siehe docs/setup.md."
fi

selinux_aktiv=0
selinuxenabled >/dev/null 2>&1 || selinux_aktiv=$?
case "$selinux_aktiv" in
    0)
        if ! command -v selinux_check_access >/dev/null 2>&1; then
            abbruch "selinux_check_access fehlt. Einrichtung und Pruefung siehe docs/setup.md."
        fi
        if ! selinux_check_access \
            unconfined_u:unconfined_r:unconfined_t:s0 \
            unconfined_u:unconfined_r:container_runtime_t:s0 \
            process2 nnp_transition >/dev/null 2>&1; then
            abbruch "SELinux gewaehrt process2:nnp_transition von unconfined_t nach container_runtime_t nicht. Einmalige Einrichtung siehe docs/setup.md."
        fi
        ;;
    1)
        ;;
    *)
        abbruch "selinuxenabled meldete Rueckgabe $selinux_aktiv. Einrichtung und Pruefung siehe docs/setup.md."
        ;;
esac

# --- Eigener Projektname ------------------------------------------------------------------
arbeitsbaum_name="${toplevel##*/}"
slug="$(
    export LC_ALL=C.UTF-8
    printf '%s' "$arbeitsbaum_name" |
        tr '[:upper:]' '[:lower:]' |
        sed -e 's/[^a-z0-9-]/-/g' -e 's/^-*//'
)"
if [[ -z "$slug" ]]; then
    abbruch "der Verzeichnisname des Arbeitsbaums '$arbeitsbaum_name' ergibt keinen Projekt-Slug."
fi
project="photosort-wt-$slug"

if [[ "$modus" == "aufraeumen" ]]; then
    filter="label=com.docker.compose.project=$project"

    ids="$(docker ps -aq --filter "$filter")"
    while IFS= read -r id; do
        [[ -n "$id" ]] || continue
        docker rm -fv "$id" >/dev/null
    done <<<"$ids"

    ids="$(docker network ls -q --filter "$filter")"
    while IFS= read -r id; do
        [[ -n "$id" ]] || continue
        docker network rm "$id" >/dev/null
    done <<<"$ids"

    ids="$(docker volume ls -q --filter "$filter")"
    while IFS= read -r id; do
        [[ -n "$id" ]] || continue
        docker volume rm "$id" >/dev/null
    done <<<"$ids"

    ids="$(docker images -q --filter "$filter")"
    while IFS= read -r id; do
        [[ -n "$id" ]] || continue
        docker image rm -f "$id" >/dev/null
    done <<<"$ids"

    lokal="$toplevel/.docker-lokal"
    if [[ -d "$lokal" ]]; then
        # Alles ausser cache/ einzeln einbinden: :Z trifft nur die betroffenen Eintraege,
        # nie cache/ und nie die Wurzel von .docker-lokal.
        shopt -s dotglob nullglob
        eintraege=("$lokal"/*)
        shopt -u dotglob nullglob
        mount_argumente=()
        container_ziele=()
        host_entfernen=()
        nummer=0
        for eintrag in "${eintraege[@]}"; do
            [[ "${eintrag##*/}" == "cache" ]] && continue
            host_entfernen+=("$eintrag")
            [[ -L "$eintrag" ]] && continue
            if [[ -d "$eintrag" ]]; then
                ziel="/aufraeumen-$nummer"
                mount_argumente+=(-v "$eintrag:$ziel:Z")
                container_ziele+=("$ziel")
                nummer=$((nummer + 1))
            fi
        done

        if (( ${#container_ziele[@]} > 0 )); then
            compose_datei="$toplevel/docker-compose.yml"
            if [[ ! -f "$compose_datei" ]]; then
                printf 'docker-lokal: %s fehlt; der Aufraeumcontainer braucht services.postgres.image.\n' "$compose_datei" >&2
                exit 1
            fi
            postgres_image="$(
                awk '
                    /^services:[[:space:]]*$/ { in_services = 1; next }
                    in_services && /^[^[:space:]#]/ { in_services = 0; in_postgres = 0 }
                    in_services && /^  postgres:[[:space:]]*$/ { in_postgres = 1; next }
                    in_postgres && /^  [^[:space:]#]/ { in_postgres = 0 }
                    in_postgres && /^    image:[[:space:]]*/ {
                        wert = $0
                        sub(/^    image:[[:space:]]*/, "", wert)
                        sub(/[[:space:]]+#.*$/, "", wert)
                        sub(/[[:space:]]+$/, "", wert)
                        if (wert ~ /^".*"$/) {
                            wert = substr(wert, 2, length(wert) - 2)
                        }
                        print wert
                        exit
                    }
                ' "$compose_datei"
            )"
            if [[ -z "$postgres_image" ]]; then
                printf 'docker-lokal: services.postgres.image liess sich aus %s nicht lesen.\n' "$compose_datei" >&2
                exit 1
            fi
            docker run --rm \
                --network none \
                --label "com.docker.compose.project=$project" \
                "${mount_argumente[@]}" \
                "$postgres_image" \
                sh -c 'for d in "$@"; do find "$d" -mindepth 1 -maxdepth 1 -exec rm -rf {} +; done' \
                sh "${container_ziele[@]}" >/dev/null
        fi

        if (( ${#host_entfernen[@]} > 0 )); then
            rm -rf -- "${host_entfernen[@]}"
        fi
    fi
    exit 0
fi

# --- Ablage im Arbeitsbaum, geerbte Werte werden ueberschrieben ---------------------------
mkdir -p -- "$basis/tmp" "$basis/runner-temp" "$basis/cache/npm" "$basis/cache/playwright"

export COMPOSE_PROJECT_NAME="$project"
export BUILDX_BUILDER="default"
export TMPDIR="$basis/tmp"
export RUNNER_TEMP="$basis/runner-temp"
export SICHERUNG_VERZEICHNIS="$basis/sicherungen"
export npm_config_cache="$basis/cache/npm"
export PLAYWRIGHT_BROWSERS_PATH="$basis/cache/playwright"
export CACHE_SCHREIBEN=""
export CACHE_BAKE_SCHREIBEN=""

exec "${befehl[@]}"
