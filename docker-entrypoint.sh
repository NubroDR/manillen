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

exec "$@"
