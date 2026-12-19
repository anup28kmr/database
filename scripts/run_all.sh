#!/usr/bin/env bash
# Full pipeline. Usage:
#   docker compose up -d
#   bash scripts/run_all.sh                  # everything (download, staging, load, queries ...)
#   bash scripts/run_all.sh --quick          # smaller subset (titles with >= 50,000 votes), much faster load
#   bash scripts/run_all.sh --skip-staging   # reuse already staged raw data
# The flags can be combined. The default subset (>= 1,000 votes) gives the results in the report;
# --quick loads about 1.3 M rows in the largest table instead of 17 M, so some answers differ.
set -euo pipefail
cd "$(dirname "$0")/.."

MIN_VOTES=1000
SKIP_STAGING=0
for arg in "$@"; do
  case "$arg" in
    --quick)        MIN_VOTES=50000 ;;
    --skip-staging) SKIP_STAGING=1 ;;
    *) echo "unknown option: $arg (use --quick and/or --skip-staging)" >&2; exit 2 ;;
  esac
done

export PSQL="${PSQL:-/c/Program Files/PostgreSQL/18/bin/psql.exe}"
export PGHOST=localhost PGPORT="${PGPORT:-5433}" PGUSER=postgres PGDATABASE=imdb
export PGPASSWORD="${PGPASSWORD:-imdb_project}" PGCLIENTENCODING=UTF8
mkdir -p results

run () { "$PSQL" -X -f "sql/$1" > "results/${1%.sql}.txt" 2>&1; echo "  -> results/${1%.sql}.txt"; }

echo "subset: titles with >= $MIN_VOTES votes"
if [[ $SKIP_STAGING -eq 0 ]]; then
  python scripts/download.py
  python scripts/prefilter.py "$MIN_VOTES"
  bash scripts/load_staging.sh
fi

echo "[1] schema";        "$PSQL" -X -q -v ON_ERROR_STOP=1 -f sql/01_schema.sql
echo "[3] load";          "$PSQL" -X -v ON_ERROR_STOP=1 -v min_votes="$MIN_VOTES" -f sql/03_load.sql | tee results/03_load.txt
echo "[4] queries";       run 04_queries.sql
echo "[5] indexes";       run 05_indexes.sql
echo "[6] transactions";  run 06_transactions.sql
echo "[7] constraints";   run 07_constraint_tests.sql
echo "done"
