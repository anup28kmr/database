-- =====================================================================
-- 05_indexes.sql  —  Index experiment: EXPLAIN ANALYZE before vs after.
-- Primary keys already give B-tree indexes on title(tconst), rating(tconst),
-- title_principal(tconst, ordering), title_director(tconst, nconst), ...
-- Here we add SECONDARY indexes that match the WHERE / JOIN columns of
-- our queries and measure the effect.
-- =====================================================================
\pset pager off
\timing on

-- Start from a clean state so the script can be re-run.
DROP INDEX IF EXISTS idx_rating_votes, idx_title_type_year, idx_person_name,
                     idx_principal_nconst, idx_director_nconst,
                     idx_episode_parent, idx_title_genre_genre;
ANALYZE;

-- ---------------------------------------------------------------------
-- Test queries
--  I1 = Q1 (range filter on votes + year)
--  I2 = "all titles of one person" (lookup by name -> principal)
--  I3 = Q7 version B (episodes of the 5 most-voted series)
--  I4 = Q5 version A core (anti-join on director)
-- ---------------------------------------------------------------------
\echo '################ BEFORE INDEXES ################'

\echo '--- I1 (Q1) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT t.primary_title, r.average_rating, r.num_votes
FROM title t JOIN rating r ON r.tconst = t.tconst
WHERE t.title_type = 'movie' AND t.start_year > 2015
  AND r.average_rating > 8.5 AND r.num_votes >= 100000;

\echo '--- I2 (person lookup) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT t.primary_title, tp.category
FROM person p
JOIN title_principal tp ON tp.nconst = p.nconst
JOIN title t ON t.tconst = tp.tconst
WHERE p.primary_name = 'Christopher Nolan';

\echo '--- I3 (Q7 version B) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT DISTINCT ON (s.tconst) s.primary_title, et.primary_title, r.average_rating
FROM (SELECT t.tconst, t.primary_title FROM title t JOIN rating sr ON sr.tconst = t.tconst
      WHERE t.title_type IN ('tvSeries','tvMiniSeries') ORDER BY sr.num_votes DESC LIMIT 5) s
JOIN episode e ON e.parent_tconst = s.tconst
JOIN rating r ON r.tconst = e.tconst
JOIN title et ON et.tconst = e.tconst
ORDER BY s.tconst, r.average_rating DESC, r.num_votes DESC;

\echo '--- I4 (Q5 anti-join for one director: Christopher Nolan) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT t.primary_title, r.average_rating
FROM person p
JOIN title_director td ON td.nconst = p.nconst
JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
JOIN rating r ON r.tconst = td.tconst
WHERE p.primary_name = 'Christopher Nolan';

-- ---------------------------------------------------------------------
-- Create secondary indexes
-- ---------------------------------------------------------------------
\echo '################ CREATING INDEXES ################'
CREATE INDEX idx_rating_votes      ON rating (num_votes DESC, average_rating);
CREATE INDEX idx_title_type_year   ON title (title_type, start_year);
CREATE INDEX idx_person_name       ON person (primary_name);
CREATE INDEX idx_principal_nconst  ON title_principal (nconst);
CREATE INDEX idx_director_nconst   ON title_director (nconst);
CREATE INDEX idx_episode_parent    ON episode (parent_tconst);
CREATE INDEX idx_title_genre_genre ON title_genre (genre_id);
ANALYZE;

\echo '################ AFTER INDEXES ################'

\echo '--- I1 (Q1) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT t.primary_title, r.average_rating, r.num_votes
FROM title t JOIN rating r ON r.tconst = t.tconst
WHERE t.title_type = 'movie' AND t.start_year > 2015
  AND r.average_rating > 8.5 AND r.num_votes >= 100000;

\echo '--- I2 (person lookup) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT t.primary_title, tp.category
FROM person p
JOIN title_principal tp ON tp.nconst = p.nconst
JOIN title t ON t.tconst = tp.tconst
WHERE p.primary_name = 'Christopher Nolan';

\echo '--- I3 (Q7 version B) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT DISTINCT ON (s.tconst) s.primary_title, et.primary_title, r.average_rating
FROM (SELECT t.tconst, t.primary_title FROM title t JOIN rating sr ON sr.tconst = t.tconst
      WHERE t.title_type IN ('tvSeries','tvMiniSeries') ORDER BY sr.num_votes DESC LIMIT 5) s
JOIN episode e ON e.parent_tconst = s.tconst
JOIN rating r ON r.tconst = e.tconst
JOIN title et ON et.tconst = e.tconst
ORDER BY s.tconst, r.average_rating DESC, r.num_votes DESC;

\echo '--- I4 (director lookup) ---'
EXPLAIN (ANALYZE, BUFFERS OFF)
SELECT t.primary_title, r.average_rating
FROM person p
JOIN title_director td ON td.nconst = p.nconst
JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
JOIN rating r ON r.tconst = td.tconst
WHERE p.primary_name = 'Christopher Nolan';

\echo '--- Index sizes ---'
SELECT indexrelname AS index, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_stat_user_indexes
WHERE indexrelname LIKE 'idx_%'
ORDER BY pg_relation_size(indexrelid) DESC;
