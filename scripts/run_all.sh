#!/usr/bin/env bash
# Full pipeline. Usage:
#   docker compose up -d
#   bash scripts/run_all.sh            # everything (download, staging, load, queries ...)
#   bash scripts/run_all.sh --skip-staging   # reuse already staged raw data
set -euo pipefail
cd "$(dirname "$0")/.."

export PSQL="${PSQL:-/c/Program Files/PostgreSQL/18/bin/psql.exe}"
export PGHOST=localhost PGPORT="${PGPORT:-5433}" PGUSER=postgres PGDATABASE=imdb
export PGPASSWORD="${PGPASSWORD:-imdb_project}" PGCLIENTENCODING=UTF8
mkdir -p results

run () { "$PSQL" -X -f "sql/$1" > "results/${1%.sql}.txt" 2>&1; echo "  -> results/${1%.sql}.txt"; }

if [[ "${1:-}" != "--skip-staging" ]]; then
  python scripts/download.py
  python scripts/prefilter.py 1000
  bash scripts/load_staging.sh
fi

echo "[1] schema";        "$PSQL" -X -q -v ON_ERROR_STOP=1 -f sql/01_schema.sql
echo "[3] load";          "$PSQL" -X -v ON_ERROR_STOP=1 -f sql/03_load.sql | tee results/03_load.txt
echo "[4] queries";       run 04_queries.sql
echo "[5] indexes";       run 05_indexes.sql
echo "[6] transactions";  run 06_transactions.sql
echo "[7] constraints";   run 07_constraint_tests.sql
echo "done"
