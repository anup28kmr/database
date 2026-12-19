#!/usr/bin/env bash
# Streams each IMDb .tsv.gz into its staging table.
# Usage:  PGPASSWORD=... bash scripts/load_staging.sh
# Loads data/filtered/*.tsv (from scripts/prefilter.py) if present, else the raw data/*.tsv.gz.
# Uses CSV mode with tab delimiter and a quote char that never occurs (\b),
# so IMDb's stray quotes and backslashes are taken literally; \N -> NULL.
set -euo pipefail
cd "$(dirname "$0")/.."

PSQL="${PSQL:-/c/Program Files/PostgreSQL/18/bin/psql.exe}"
DB="${PGDATABASE:-imdb}"
PGUSER="${PGUSER:-postgres}"
export PGCLIENTENCODING=UTF8

"$PSQL" -h localhost -U "$PGUSER" -d "$DB" -v ON_ERROR_STOP=1 -f sql/02_staging.sql

load () {  # $1 = file, $2 = staging table
  local plain="data/filtered/${1%.gz}"
  local reader=(gzip -dc "data/$1")
  [[ -f "$plain" ]] && reader=(cat "$plain")
  echo "loading ${reader[*]: -1} -> staging.$2"
  "${reader[@]}" | "$PSQL" -h localhost -U "$PGUSER" -d "$DB" -v ON_ERROR_STOP=1 \
    -c "\copy staging.$2 FROM STDIN WITH (FORMAT csv, DELIMITER E'\t', QUOTE E'\b', NULL '\N', HEADER true)"
}

load title.basics.tsv.gz      title_basics
load title.ratings.tsv.gz     title_ratings
load title.crew.tsv.gz        title_crew
load title.episode.tsv.gz     title_episode
load title.principals.tsv.gz  title_principals
load title.akas.tsv.gz        title_akas
load name.basics.tsv.gz       name_basics
echo "staging load complete"
