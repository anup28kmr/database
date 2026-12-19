-- =====================================================================
-- 06_transactions.sql  —  Transactions (ACID) demo.
-- Run with psql WITHOUT ON_ERROR_STOP so the failing step can be shown.
-- The script leaves the database unchanged at the end.
-- =====================================================================
\pset pager off
\set ON_ERROR_STOP off

\echo '=== T1: Atomic multi-table insert (COMMIT) ==='
-- A new movie consists of rows in title, rating and title_genre.
-- Either all of them are stored, or none.
BEGIN;
INSERT INTO title (tconst, title_type, primary_title, original_title, start_year, runtime_minutes)
VALUES ('tt99999901', 'movie', 'Tartu Database Story', 'Tartu Database Story', 2026, 101);
INSERT INTO rating (tconst, average_rating, num_votes) VALUES ('tt99999901', 8.0, 1200);
INSERT INTO title_genre (tconst, genre_id)
SELECT 'tt99999901', genre_id FROM genre WHERE name IN ('Drama', 'Comedy');
COMMIT;

SELECT t.tconst, t.primary_title, r.average_rating,
       (SELECT string_agg(g.name, ',') FROM title_genre tg JOIN genre g USING (genre_id)
        WHERE tg.tconst = t.tconst) AS genres
FROM title t JOIN rating r USING (tconst) WHERE t.tconst = 'tt99999901';


\echo '=== T2: Failure inside a transaction -> ROLLBACK (atomicity) ==='
BEGIN;
INSERT INTO title (tconst, title_type, primary_title, start_year)
VALUES ('tt99999902', 'movie', 'Half-Inserted Movie', 2026);
-- This violates CHECK (average_rating BETWEEN 1 AND 10): the transaction is aborted
INSERT INTO rating (tconst, average_rating, num_votes) VALUES ('tt99999902', 11.0, 10);
-- Any further statement is refused until ROLLBACK:
SELECT 1;
ROLLBACK;

\echo 'Was the title from T2 stored? (expect 0 rows)'
SELECT tconst, primary_title FROM title WHERE tconst = 'tt99999902';


\echo '=== T3: SAVEPOINT — undo only part of a transaction ==='
BEGIN;
UPDATE rating SET num_votes = num_votes + 1 WHERE tconst = 'tt99999901';
SAVEPOINT before_bad_genre;
INSERT INTO title_genre (tconst, genre_id) VALUES ('tt99999901', 32000);  -- FK violation
ROLLBACK TO SAVEPOINT before_bad_genre;
COMMIT;
\echo 'Vote increment kept (expect 1201), bad genre discarded:'
SELECT num_votes FROM rating WHERE tconst = 'tt99999901';


\echo '=== T4: Concurrency-safe update with row lock (SELECT ... FOR UPDATE) ==='
-- Registering a new user vote of 10 must read and write the rating
-- consistently. FOR UPDATE locks the row so two concurrent voters cannot
-- both read the old values (lost-update anomaly).
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT average_rating, num_votes FROM rating WHERE tconst = 'tt99999901' FOR UPDATE;
UPDATE rating
SET    average_rating = ROUND((average_rating * num_votes + 10) / (num_votes + 1), 1),
       num_votes      = num_votes + 1
WHERE  tconst = 'tt99999901';
COMMIT;
SELECT average_rating, num_votes FROM rating WHERE tconst = 'tt99999901';
-- Two-session experiment (run manually in two psql windows):
--   S1: BEGIN; SELECT * FROM rating WHERE tconst='tt0111161' FOR UPDATE;
--   S2: BEGIN; SELECT * FROM rating WHERE tconst='tt0111161' FOR UPDATE;  -- blocks
--   S1: UPDATE rating SET num_votes = num_votes + 1 WHERE tconst='tt0111161'; COMMIT;
--   S2: (unblocks and sees the new value) ... ROLLBACK;


\echo '=== Cleanup: ON DELETE CASCADE removes rating and genres too ==='
DELETE FROM title WHERE tconst = 'tt99999901';
SELECT (SELECT count(*) FROM rating      WHERE tconst = 'tt99999901') AS ratings_left,
       (SELECT count(*) FROM title_genre WHERE tconst = 'tt99999901') AS genres_left;
