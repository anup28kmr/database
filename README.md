# IMDb Database Project (Databases, University of Tartu, Fall 2026)

The project models the [IMDb non-commercial datasets](https://data.imdb.com/non-commercial-datasets/) in PostgreSQL and answers the 10 project questions in SQL. Each question also has a relational algebra expression, and several have alternative implementations. On top of that come an index experiment, transaction demos, integrity-constraint tests, and a Spring Boot app (bonus) that runs and tests every query.

## Layout

| Path | What |
|---|---|
| `docker-compose.yml` | PostgreSQL 18 on **localhost:5433** (db `imdb`, user `postgres`, password `imdb_project`) and the app on **localhost:8080** |
| `scripts/download.py` | downloads the 7 `.tsv.gz` files into `data/` |
| `scripts/prefilter.py` | streams the raw files and keeps only the project subset → `data/filtered/` |
| `scripts/load_staging.sh` | `\copy` of the files into the all-text `staging` schema |
| `sql/01_schema.sql` | normalized schema with PK / FK / CHECK / UNIQUE / NOT NULL |
| `sql/02_staging.sql` | staging tables |
| `sql/03_load.sql` | cleaning + transfer staging → final tables (one transaction) |
| `sql/04_queries.sql` | basic no-join queries + Q1–Q10 with RA and alternative versions |
| `sql/05_indexes.sql` | `EXPLAIN ANALYZE` before / after secondary indexes |
| `sql/06_transactions.sql` | COMMIT, ROLLBACK, SAVEPOINT, `SELECT … FOR UPDATE` |
| `sql/07_constraint_tests.sql` | ad-hoc test data that must be rejected / accepted |
| `scripts/run_all.sh` | whole pipeline; writes the output of each SQL script to `results/` (created on the first run) |
| `app/` | Spring Boot "IMDb Query Explorer": REST API, web UI, JUnit test suite |

## Data subset

A title is kept if it has at least 1,000 votes, or if it is an episode of (or the parent series of) such a title. People are kept if they are linked to a kept title. Every question can still be answered, while the database stays a few GB instead of more than 20 GB.

## Run everything

You need Docker, Python 3.9 or newer, bash (on Windows: Git Bash) and the `psql` client from PostgreSQL 18. The first run downloads about 3 GB from IMDb into `data/`.

```bash
docker compose up -d
bash scripts/run_all.sh                 # download → prefilter → staging → schema → load → all SQL scripts
bash scripts/run_all.sh --quick         # smaller subset, about 5 minutes (see below)
bash scripts/run_all.sh --skip-staging  # rebuild final tables from already staged data
```

**Full or quick subset.** The default keeps titles with at least 1,000 votes: 17 M rows in the largest table, and the results match the report. The full run takes 30–40 minutes. `--quick` keeps titles with at least 50,000 votes instead: 1.3 M rows in the largest table, done in about 5 minutes. Every query still runs and all app tests pass, but Q3–Q6 and Q8–Q10 give smaller or different answers (Q4, for example, finds 2 actors instead of 246). Q1, Q2 and Q7 are unchanged.

| Table | Default (≥ 1,000 votes) | `--quick` (≥ 50,000 votes) |
|---|---|---|
| title | 1,354,114 | 58,600 |
| title_principal | 17,010,968 | 1,269,591 |
| title_aka | 7,390,871 | 389,002 |
| person | 840,147 | 85,516 |

By default the scripts look for psql at `C:\Program Files\PostgreSQL\18\bin\psql.exe`. On macOS or Linux, or if psql is installed elsewhere, set `PSQL`:

```bash
PSQL=psql bash scripts/run_all.sh
```

`run_all.sh` sets the connection to the Docker database (port 5433, password `imdb_project`). To run `scripts/load_staging.sh` on its own, set those first:

```bash
PGPORT=5433 PGPASSWORD=imdb_project PSQL=psql bash scripts/load_staging.sh
```

## Reading query plans: estimate, run, measure

PostgreSQL can show a query plan in three ways. Each one tells you more than the last:

| Command | What it does | What you get |
|---|---|---|
| `EXPLAIN` | **Estimates only.** The planner picks a plan but never runs the query. | Costs and row counts it predicts |
| `EXPLAIN ANALYZE` | **Runs the query** and records what each step actually did | The estimates, plus real times and row counts |
| `EXPLAIN (ANALYZE, BUFFERS)` / `\timing` | **Measures** memory and disk use (BUFFERS), and the total time the client waits (`\timing`) | Pages read from cache or disk, and the end-to-end time |

[sql/05_indexes.sql](sql/05_indexes.sql) uses all three: `\timing on`, then `EXPLAIN (ANALYZE, BUFFERS OFF)` before and after adding the secondary indexes. `run_all.sh` writes its output to `results/05_indexes.txt`.

### 1. Estimate: `EXPLAIN`

Every node in the plan has a bracket like this one, from query I2 before the indexes:

```
Parallel Seq Scan on person p  (cost=0.00..10235.77 rows=1 width=10)
```

- **`cost=start..total`**: in abstract units, not milliseconds. One sequential page read counts as 1.0. The first number is the cost before the first row comes out, which matters for Sort and Hash steps because they must finish before producing anything. The second is the cost to produce all rows. Costs add up from the leaves to the root.
- **`rows`**: how many rows the planner expects. It works this out from the statistics that `ANALYZE` collects, which is why the script runs `ANALYZE` after creating the indexes.
- **`width`**: the expected average row size in bytes.

The planner picks the plan with the lowest total cost. If its row estimates are wrong, it may pick a bad plan.

### 2. Run: `EXPLAIN ANALYZE`

This runs the query for real. On `INSERT`, `UPDATE` or `DELETE` it really changes data, so wrap those in `BEGIN … ROLLBACK`. Each node gets a second bracket:

```
(actual time=16.263..36.250 rows=1.00 loops=1)
Filter: (primary_name = 'Christopher Nolan'::text)
Rows Removed by Filter: 840146
```

- **`actual time=first..last`**: real milliseconds until the first row and until the last row.
- **`rows`**: real rows produced on each loop.
- **`loops`**: how many times the node ran. Multiply time × loops and rows × loops to get the totals. For example, in I1 `Index Scan on title … rows=0.02 loops=164` means the node ran 164 times and found about 3 rows in total.
- **`Rows Removed by Filter`**: rows the node read and then threw away. A large number here usually means an index is missing. Above, 840k person rows were scanned to find a single row.

### 3. Measure: compare estimated with actual

Query I2 (all titles of one person) before and after the indexes:

**Before** (no index on `person.primary_name` or `title_principal.nconst`):

```
Parallel Seq Scan on title_principal tp  (... rows=7088053) (actual ... rows=5670322.67 loops=3)
Parallel Seq Scan on person p           ... Rows Removed by Filter: 840146
Execution Time: 919.603 ms
```

To find one person's 87 titles, PostgreSQL read about 17M `title_principal` rows (5.67M × 3 workers) and hashed them.

**After:**

```
Index Scan using idx_person_name on person p             (actual rows=1 loops=1)
Index Scan using idx_principal_nconst on title_principal (actual rows=87 loops=1)
Index Scan using title_pkey on title t                   (actual rows=1 loops=87)
Execution Time: 6.393 ms
```

It now does three index lookups and touches only the rows it needs: **about 920 ms down to 6.4 ms, roughly 140× faster**. The total estimated cost dropped too, from 255,502 to 1,311, which is why the planner switched plans.

### What to look for when reading a plan

1. **Read it from the inside out.** The most indented nodes run first. Data flows up to the root.
2. **Compare estimated and actual `rows`.** A gap of 10× or more means the statistics are stale or the planner can't model the query well, for example with correlated columns. In I1 the planner estimated 119 rows per worker for the rating scan and got 54.67, which is close enough. In I2 after the indexes it estimated 350 rows for `title_principal` and got 87, which is fine.
3. **Look for the expensive nodes.** Seq Scans on large tables with a big `Rows Removed by Filter`, Sorts that spill to disk (`Sort Method: external merge`), and Hashes with `Batches > 1`.
4. **Check the join method.**
   - Nested Loop is good when the outer side is small and the inner side uses an index.
   - Hash Join is good for large inputs with no useful index.
   - Merge Join is good when both inputs are already sorted.
5. **Know what the overheads are.** `Planning Time` and `JIT` (33 ms in I2 before the indexes) are overheads, not work on the data. `Workers Launched: 2` means the query ran in parallel.
6. **`\timing` is greater than `Execution Time`.** The difference is client and network time. In I2 after the indexes it was 10.7 ms in total against 6.4 ms of execution.

### Caveats

- **Caching:** the first run reads from disk and later runs hit the cache. Run each query 2 or 3 times and report a steady value. With `BUFFERS ON` you can see `shared hit` (cache) against `read` (disk).
- **Timing overhead:** `ANALYZE` adds per-node timing overhead. `EXPLAIN (ANALYZE, TIMING OFF)` gives cleaner totals.
- **Plan choice depends on the data:** the planner can still choose a seq scan even when an index exists, if too many rows match the filter. A random index lookup costs more than a sequential page read (`random_page_cost` 4.0 vs `seq_page_cost` 1.0).

## Spring Boot app (bonus)

Step-by-step start, stop and troubleshooting: [app/README.md](app/README.md).

**With Docker (no Java or Maven needed):** `docker compose up -d` in the project root starts the
database and the app together; the app waits until the database is ready. The data must be loaded
(see *Run everything*).

```bash
docker compose up -d --build   # UI at http://localhost:8080 (--build after changing the app)
docker compose logs -f app     # app log
docker compose stop app        # stop only the app
```

**Without Docker:** requires JDK 21+ and Maven, plus the database above.

```bash
cd app
mvn spring-boot:run      # UI at http://localhost:8080
mvn test                 # runs the test suite against the database
```

- **Web UI:** pick a query, change its parameters (vote thresholds, years, top N…), run it, or view `EXPLAIN` / `EXPLAIN ANALYZE`.
- **REST API:**
  - `GET /api/queries`
  - `GET /api/queries/{id}?param=value`
  - `GET /api/queries/{id}/explain?analyze=true`
- **Tests:**
  - `AllQueriesRunTest`: every query runs, returns rows and has a plan.
  - `QueryCorrectnessTest`: every answer satisfies its question, and the alternative implementations agree (NOT EXISTS = EXCEPT = HAVING, INTERSECT = JOIN, CTE = correlated = window, ROW_NUMBER = LATERAL).
  - `IntegrityConstraintTest`: invalid ad-hoc data is rejected, valid data is accepted, ON DELETE CASCADE works (always rolled back).
  - `TransactionTest`: atomic rollback, commit, savepoint, and row locking against lost updates with two concurrent threads.
  - `QueryControllerTest`: REST endpoints and error handling.
