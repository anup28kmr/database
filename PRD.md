# PRD: IMDb Database Project

**Course:** Databases, University of Tartu, Fall 2026
**Team:** Anup and Dabo (pair)
**Source of requirements:** `project-description.pdf` (Database Project Guidelines) and `Database Questions.docx` (the 10 approved questions)
**Templates followed:** `ist-db1-example1-project.pdf` (report) and `ist-db1-example-project-pres.pdf` (slides)
**Status date:** 2026-12-04 · **Current version: v2** (relational algebra in the notation of Lecture 7)

---

## 1. Goal

Design and implement a PostgreSQL database on the IMDb non-commercial datasets (https://data.imdb.com/non-commercial-datasets/) that answers 10 natural-language questions in SQL. Then document the work in a report (20 pts) and present it (10 pts). A bonus application adds up to 3 extra points.

## 2. Grading targets

| Component | Points | What earns them |
|---|---|---|
| Report | 0–20 | Natural-language queries, ER diagram design, SQL (DDL and data entry, basic SQL with RA, joins and aggregation, constraints with test data, indexes and transactions) |
| Presentation | 0–10 | 10 min talk + 5 min Q&A; correct terminology, clarity, quality of answers; 4–8 slides |
| Bonus | 0–3 | Initiative (full-stack app), interaction, helping others |

## 3. Scope: the 10 questions

| # | Question | Main technique | Owner |
|---|---|---|---|
| Q1 | Movies after 2015 with rating > 8.5 and ≥ 100k votes | selection, join | Anup |
| Q2 | Directors of the 10 highest-rated movies with > 500k votes | top-N, join | Dabo |
| Q3 | Average rating and number of movies per genre | GROUP BY | Anup |
| Q4 | Actors in > 50 movies, with the average rating of those movies | GROUP BY + HAVING | Dabo |
| Q5 | Directors who never directed a movie rated < 7.0 | set difference (NOT EXISTS / EXCEPT / HAVING MIN) | Anup |
| Q6 | People who were both director and actor on the same title | intersection (INTERSECT / JOIN) | Dabo |
| Q7 | Seasons, episodes and the best episode per TV series | aggregation + window function | Anup |
| Q8 | Movies released in the most regions or languages | COUNT(DISTINCT) | Dabo |
| Q9 | Movies rated above their genre-and-decade average | CTE vs correlated subquery vs window | Anup |
| Q10 | Top 3 movies per year, 2000–2024 | ROW_NUMBER() vs LATERAL | Dabo |

### 3.1 Work division

The questions are split alternately, so each member owns 5 questions with a comparable mix of techniques. Each owner writes the SQL, relational algebra, plan analysis and report subsection for their questions, and presents them.

| Member | Questions | Shared parts they lead | Slides they present |
|---|---|---|---|
| **Anup** | Q1, Q3, Q5, Q7, Q9 | schema/DDL, data loading, indexes | 2 Dataset, 6 Relational Algebra, 7 Complications |
| **Dabo** | Q2, Q4, Q6, Q8, Q10 | ER diagram and design decisions, transactions, constraint tests | 3 ER Diagram, 5 SQL Examples, 8 Demo & Thanks |

Done together: the domain and the questions, reviewing each other's queries (both must understand the whole project), the app, and slides 1 and 4.

---

## 4. Requirements and status

Legend: ✅ done and verified · 🟡 drafted, needs your review · ⬜ not started · 👤 only you can do it

### 4.1 Project checklist (guidelines §1)

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| R1 | Work individually or in pairs | ✅ | Pair: Anup and Dabo (§3.1) |
| R2 | Choose a domain | ✅ | Movies and TV series (IMDb) |
| R3 | Formulate questions and get them approved on Moodle | ✅ | `Database Questions.docx`, approved |
| R4 | Schema design and data entry in PostgreSQL | ✅ | `sql/01_schema.sql` (9 tables); load via `scripts/prefilter.py` → `sql/02_staging.sql` → `sql/03_load.sql` |
| R5 | ER diagram with comments on design decisions | ✅ | `docs/er_crowsfoot.png` (relational, crow's foot), `docs/er_chen.png` (Chen notation); commentary in report §2 and on slide 3 |
| R6 | Implement the questions in SQL | ✅ | `sql/04_queries.sql`; output in `results/04_queries.txt` |
| R7 | Analyse query plans in RA and try alternative implementations | ✅ | 18 plan figures with RA operators (`docs/plans/`); alternatives for Q5, Q6, Q7, Q9, Q10; analysis in report §4–5 |
| R8 | Basic queries cover RA operators, joins and aggregation | ✅ | B1–B5 (σ, π, ∩, δ, γ) and Q1–Q10 (⋈, ▷, −, ∩, γ, windows) |
| R9 | Advanced: indexes | ✅ | `sql/05_indexes.sql`; report §7 |
| R10 | Advanced: transactions | ✅ | `sql/06_transactions.sql`; report §8 |
| R11 | Optional full-stack app | ✅ | `app/` Spring Boot "IMDb Query Explorer", 86 passing JUnit tests; report §9 |

### 4.2 Report (guidelines §2–3): `docs/report_v2.docx` / `docs/report_v2.pdf` (19 pages)

| ID | Requirement | Status | Where |
|---|---|---|---|
| R12 | Natural-language queries | 🟡 | §5, one subsection per question |
| R13 | DDL and data entry | 🟡 | §2 (DDL excerpt, constraints), §3 (subset rule, load, row counts) |
| R14 | Basic SQL (no joins) + RA correspondence | 🟡 | §4 (B1–B5 with RA, B3 plan) |
| R15 | Intermediate SQL: joins, aggregation, CHECK/FK + ad-hoc test data | 🟡 | §5 (Q1–Q10), §6 (16/16 constraint tests) |
| R16 | General presentation, design decisions, ER diagram, implementation | 🟡 | abstract, §1, §2, Appendix A |
| R17 | Problems encountered and solutions | 🟡 | §10 (7 problems) |
| R18 | Work division | 🟡 | §11 |
| R19 | AI-use statement and how its outputs were checked | 🟡 👤 | §12. You must make it match how you actually worked. |
| R20 | Report submitted on Moodle | ⬜ 👤 | deadline not announced yet |

### 4.3 Presentation (guidelines §2–3)

| ID | Requirement | Status | Where |
|---|---|---|---|
| R21 | 4–8 slides: intro, ER + commentary, SQL ↔ RA examples, demo | 🟡 | 8 slides: https://claude.ai/artifact/H3joyQUsB55xrVRn6t9xkq (source files in `docs/deck/`), speaker notes with timings on every slide |
| R22 | 10-minute talk, both speak, + 5 min individual Q&A | ⬜ 👤 | rehearse with a timer |
| R23 | Demo or screenshots | ✅ | `docs/app_q2.png` on slide 8; live demo at `http://localhost:8080/#q2/run` |

---

## 5. Deliverables

| Deliverable | File / link | Rebuild with |
|---|---|---|
| Report (v2) | `docs/report_v2.docx`, `docs/report_v2.pdf` (v1 kept as `docs/report_v1.*`) | `python scripts/build_report.py` then `powershell -File scripts/docx_to_pdf.ps1 docs/report_v2.docx` |
| Slides (v2) | https://claude.ai/artifact/H3joyQUsB55xrVRn6t9xkq, version labelled "v2 – Lecture 7 notation" (v1 in the deck's history) | edit in the deck, or `docs/deck/` |
| RA formulas | `scripts/ra_v2.py`: the single source of every RA expression (report, SQL comments, app) | edit there, then rebuild the report |
| ER diagrams | `docs/er_crowsfoot.png`, `docs/er_chen.png` | `scripts/er_crowsfoot.py`, `scripts/er_chen.py` |
| Query plans | `docs/plans/*.png`, `docs/plans/compact/*.png` | `python scripts/plan_figures.py` (`--reuse` works without the DB) |
| SQL | `sql/01–07_*.sql`, output in `results/` | `bash scripts/run_all.sh` |
| App + tests | `app/` | `mvn spring-boot:run`, `mvn test` |

## 6. What is built

**Database**
- Runs in Docker: `docker-compose.yml`, PostgreSQL 18 on localhost:5433, database `imdb`.
- **Subset:** titles with ≥ 1,000 votes, plus their series and episodes, plus the people linked to them.

| Table | Rows | Table | Rows |
|---|---:|---|---:|
| title | 1,354,114 | title_principal | 17,010,968 |
| rating | 604,801 | title_aka | 7,390,871 |
| person | 840,147 | title_genre | 2,938,474 |
| episode | 1,282,392 | title_director | 1,153,314 |
| genre | 28 | | |

- **Constraints:** PK and FK (ON DELETE CASCADE), CHECK (rating range, votes, years, end ≥ start, death ≥ birth, allowed title types and categories, episode not its own parent), UNIQUE genre name, NOT NULL.
- **Bonus app:** 26 catalogued queries with parameters, EXPLAIN / EXPLAIN ANALYZE, and a REST API.
  - **86 JUnit tests, all passing:** every query runs, each answer satisfies its question, alternative versions agree, and constraints, transactions (two-thread lost-update test) and the REST API behave correctly.

## 7. Key results (used in the report and slides)

| Experiment | Before indexes | After indexes |
|---|---:|---:|
| Q1 filter (votes + year) | 60.3 ms | 6.6 ms |
| Person name → titles | 919.6 ms | 6.4 ms |
| Q7 best episode, 5 series (DISTINCT ON) | 285.1 ms | 9.4 ms |
| Director lookup | 84.7 ms | 0.7 ms |
| Q10, LATERAL version | 24.2 s | 6.2 ms |

- **Q9:** the correlated subquery takes 11.3 s (SubPlan executed 230 times); the CTE and window versions take 0.21 s and give the same count (230).
- **Q5:** NOT EXISTS (Hash Anti Join), EXCEPT and HAVING MIN all return 4,412 directors.
- **Q6:** INTERSECT and JOIN both return 28,830 pairs.
- **Index cost:** `idx_principal_nconst` takes 137 MB.
- **Spot checks against imdb.com:** Q2 Shawshank → Frank Darabont; Q7 Breaking Bad → "Felina" 9.8.

---

## 8. Version history

| Version | Date | Changes |
|---|---|---|
| v1 | 2026-12-04 | First complete draft of the report and slides |
| v2 | 2026-12-04 | All relational algebra switched to the notation of Lecture 7 (`lecture7.pdf`): `:=` instead of ←, `↦` in ρ and γ, `∨` instead of ∈; τ, δ, ▷, ⋉, ⟕ and ⋃ removed. Sorting, LIMIT and windows are marked as "beyond RA". Q7 (best episode) and Q10 (top 3 per year) are now expressed with lecture operators only (theta self-join, γ, −); Q10's RA keeps ties (90 rows vs SQL's 75), verified in SQL. Q8 uses `count(region)` so NULL regions are skipped (checked: 110 = SQL). The report typesets real subscripts. Plan figures: anti-join labelled −, DISTINCT labelled π, no symbol on Sort/Limit/Window. SQL comments and app strings updated; all 86 tests still pass. |

## 9. What is left

| # | Task | Who | Notes |
|---|---|---|---|
| 1 | **Review the v2 report together** (`docs/report_v2.pdf`) and rewrite any wording that doesn't sound like you | 👤 Anup + Dabo | Each of you checks their own 5 questions in §5 |
| 2 | **Fix the AI-use statement (§12)** so it matches how you actually worked | 👤 both | Required by the guidelines; it must be truthful |
| 3 | **Title page:** add surnames and student IDs if the course needs them | 👤 | Change `scripts/build_report.py` (title block) and rebuild, or edit the .docx |
| 4 | **Flip through the slides once** for overflow or awkward line breaks; optionally replace the A/D circles with photos | 👤 | Ask Claude to fix any slide |
| 5 | **Export the slides** (.pptx or PDF) for the presentation computer | 👤 | From the deck's share/export menu |
| 6 | **Rehearse the 10-minute talk** with a timer: about 5 min each; handovers are in the speaker notes | 👤 both | No extra time on presentation day |
| 7 | **Prepare for the individual Q&A:** each must explain the whole project | 👤 both | Likely questions: normal forms; why Rating is a separate 1:1 table; cardinalities; Hash Anti Join; why not index every column; what FOR UPDATE prevents |
| 8 | **Demo setup on presentation day:** start Docker Desktop, run `docker compose up -d` and `cd app && mvn spring-boot:run`, open `#q2/run`; keep the screenshot as a fallback | 👤 | Check it works the day before |
| 9 | **Submit the report** (PDF) on Moodle | 👤 | Deadline not announced yet |
| 10 | *Optional:* put the code on GitHub and cite the link in the report (the example report did) | 👤 / Claude | Leave `data/` out (it is in `.gitignore`) |

**Nothing technical is left:** the database, all SQL, the indexes, the transactions, the tests, the report draft and the slide draft are complete. The remaining items are your review, rehearsal and submission.

## 10. How to run

```bash
# Docker Desktop must be running first
docker compose up -d                    # the data is kept in the imdb_pgdata volume
bash scripts/run_all.sh --skip-staging  # rebuild the tables and rerun scripts 04–07 (full run: no flag)
cd app && mvn spring-boot:run           # web UI at http://localhost:8080 (demo: /#q2/run)
cd app && mvn test                      # 86 tests
```
