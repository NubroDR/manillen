#!/bin/sh
set -eu

DATA_DIR="${MANILLEN_DATA_DIR:-/app/data}"
SEED_DIR="/app/data-seed"

mkdir -p "$DATA_DIR" "$DATA_DIR/Scorebladen"

# Files that always live in the datastore root (template and season history).
ROOT_FILES="Scorebladen.xlsx seasons_history.csv seasons_playdays_legacy.csv"
# Name-based CSVs of the legacy datastore. Once an ID version is active
# (active-version.json), the app reads versions/<id>/ and these root files are
# only kept for rollback, so a missing one is never filled with seed data.
LEGACY_FILES="AllPlayers.csv pairings.csv pairings_history.csv scores_history.csv reserve_assignments.csv"

if [ -e "$DATA_DIR/active-version.json" ]; then
    SEED_FILES="$ROOT_FILES"
else
    SEED_FILES="$LEGACY_FILES $ROOT_FILES"
fi

# Only missing files are copied; existing data is never overwritten, and
# versions/ and active-version.json are never created or changed here.
for file in $SEED_FILES; do
    if [ ! -e "$DATA_DIR/$file" ] && [ -e "$SEED_DIR/$file" ]; then
        cp "$SEED_DIR/$file" "$DATA_DIR/$file"
    fi
done

# Review R-22 (B9): the app runs without root rights, as the owner of the NAS
# volume (APP_UID:APP_GID, 999:999 by default, set in the Dockerfile). Files
# that older images created as root get that owner first; their content is
# not touched. If that is impossible, the app keeps running as root rather
# than failing to save, and the log says so.
APP_UID="${APP_UID:-999}"
APP_GID="${APP_GID:-999}"
if [ "$(id -u)" = "0" ] && [ "${MANILLEN_RUN_AS_ROOT:-0}" != "1" ]; then
    foreign=$(find "$DATA_DIR" \( ! -user "$APP_UID" -o ! -group "$APP_GID" \) -print | wc -l)
    if [ "$foreign" -gt 0 ]; then
        echo "manillen: eigenaar van $foreign bestand(en) of map(pen) in $DATA_DIR wordt $APP_UID:$APP_GID (inhoud ongewijzigd)."
        find "$DATA_DIR" \( ! -user "$APP_UID" -o ! -group "$APP_GID" \) -exec chown -h "$APP_UID:$APP_GID" {} + || true
    fi
    left=$(find "$DATA_DIR" \( ! -user "$APP_UID" -o ! -group "$APP_GID" \) -print | wc -l)
    if [ "$left" -eq 0 ]; then
        export HOME=/tmp
        exec setpriv --reuid="$APP_UID" --regid="$APP_GID" --clear-groups "$@"
    fi
    echo "manillen: WAARSCHUWING: $left bestand(en) in $DATA_DIR konden geen eigenaar $APP_UID:$APP_GID krijgen; de app draait daarom als root." >&2
fi

exec "$@"
