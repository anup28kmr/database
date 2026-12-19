-- =====================================================================
-- 03_load.sql  —  Clean + transfer staging data into the final schema.
-- Runs as ONE transaction: either the whole database is populated or
-- nothing is (atomicity). Requires 01_schema.sql and staged data.
--
-- Subset rule (keeps the DB a manageable size, every question answerable):
--   K = titles with >= :min_votes votes (default 1000; run_all.sh --quick uses 50000)
--     ∪ all episodes whose parent series is in K
--     ∪ parent series of episodes in K
-- People are kept only if they are linked to a kept title.
-- =====================================================================
\set ON_ERROR_STOP on
\if :{?min_votes}
\else
  \set min_votes 1000
\endif
\timing on

BEGIN;

TRUNCATE title_aka, episode, title_principal, title_director, person,
         title_genre, genre, rating, title RESTART IDENTITY CASCADE;

-- ---------- 1. Decide which titles to keep ----------
CREATE TEMP TABLE keep (tconst text PRIMARY KEY) ON COMMIT DROP;

INSERT INTO keep
SELECT tconst FROM staging.title_ratings WHERE numVotes::int >= :min_votes;

INSERT INTO keep                       -- episodes of kept series
SELECT e.tconst FROM staging.title_episode e JOIN keep k ON k.tconst = e.parentTconst
ON CONFLICT DO NOTHING;

INSERT INTO keep                       -- parent series of kept episodes
SELECT e.parentTconst FROM staging.title_episode e JOIN keep k ON k.tconst = e.tconst
ON CONFLICT DO NOTHING;

-- only titles that actually exist in title.basics
DELETE FROM keep k WHERE NOT EXISTS (SELECT 1 FROM staging.title_basics b WHERE b.tconst = k.tconst);
ANALYZE keep;

-- ---------- 2. TITLE ----------
INSERT INTO title (tconst, title_type, primary_title, original_title, is_adult,
                   start_year, end_year, runtime_minutes)
SELECT b.tconst,
       b.titleType,
       b.primaryTitle,
       b.originalTitle,
       b.isAdult = '1',
       CASE WHEN b.startYear::int BETWEEN 1870 AND 2100 THEN b.startYear::smallint END,
       CASE WHEN b.endYear::int   BETWEEN 1870 AND 2100
             AND b.endYear::int >= COALESCE(b.startYear::int, 0) THEN b.endYear::smallint END,
       CASE WHEN b.runtimeMinutes ~ '^\d+$' AND b.runtimeMinutes::int > 0
            THEN b.runtimeMinutes::int END
FROM staging.title_basics b JOIN keep USING (tconst);

-- ---------- 3. RATING ----------
INSERT INTO rating (tconst, average_rating, num_votes)
SELECT r.tconst, r.averageRating::numeric(3,1), r.numVotes::int
FROM staging.title_ratings r JOIN keep USING (tconst);

-- ---------- 4. GENRE + TITLE_GENRE (split the comma list -> 1NF) ----------
INSERT INTO genre (name)
SELECT DISTINCT g
FROM staging.title_basics b JOIN keep USING (tconst),
     unnest(string_to_array(b.genres, ',')) AS g
ORDER BY g;

INSERT INTO title_genre (tconst, genre_id)
SELECT DISTINCT b.tconst, gn.genre_id
FROM staging.title_basics b JOIN keep USING (tconst),
     unnest(string_to_array(b.genres, ',')) AS g
     JOIN genre gn ON gn.name = g;

-- ---------- 5. PERSON (only people linked to kept titles) ----------
CREATE TEMP TABLE keep_person (nconst text PRIMARY KEY) ON COMMIT DROP;

INSERT INTO keep_person
SELECT DISTINCT p.nconst FROM staging.title_principals p JOIN keep USING (tconst)
UNION
SELECT DISTINCT d FROM staging.title_crew c JOIN keep USING (tconst),
       unnest(string_to_array(c.directors, ',')) AS d;

INSERT INTO person (nconst, primary_name, birth_year, death_year)
SELECT n.nconst,
       n.primaryName,
       CASE WHEN n.birthYear::int > 0 THEN n.birthYear::smallint END,
       CASE WHEN n.deathYear::int > 0
             AND n.deathYear::int >= COALESCE(n.birthYear::int, 0) THEN n.deathYear::smallint END
FROM staging.name_basics n JOIN keep_person USING (nconst)
WHERE n.primaryName IS NOT NULL;

-- ---------- 6. TITLE_DIRECTOR (split the comma list) ----------
INSERT INTO title_director (tconst, nconst)
SELECT DISTINCT c.tconst, d
FROM staging.title_crew c JOIN keep USING (tconst),
     unnest(string_to_array(c.directors, ',')) AS d
WHERE EXISTS (SELECT 1 FROM person p WHERE p.nconst = d);

-- ---------- 7. TITLE_PRINCIPAL ----------
INSERT INTO title_principal (tconst, ordering, nconst, category, job, characters)
SELECT p.tconst, p.ordering::smallint, p.nconst, p.category, p.job, p.characters
FROM staging.title_principals p JOIN keep USING (tconst)
WHERE EXISTS (SELECT 1 FROM person x WHERE x.nconst = p.nconst);

-- ---------- 8. EPISODE (both ends must be kept titles) ----------
INSERT INTO episode (tconst, parent_tconst, season_number, episode_number)
SELECT e.tconst, e.parentTconst,
       CASE WHEN e.seasonNumber  ~ '^\d+$' THEN e.seasonNumber::int  END,
       CASE WHEN e.episodeNumber ~ '^\d+$' THEN e.episodeNumber::int END
FROM staging.title_episode e
JOIN title t  ON t.tconst  = e.tconst
JOIN title pt ON pt.tconst = e.parentTconst
WHERE e.tconst <> e.parentTconst;

-- ---------- 9. TITLE_AKA ----------
INSERT INTO title_aka (tconst, ordering, aka_title, region, language, is_original_title)
SELECT a.titleId, a.ordering::smallint, a.title, a.region, a.language,
       COALESCE(a.isOriginalTitle = '1', false)
FROM staging.title_akas a JOIN keep k ON k.tconst = a.titleId
WHERE a.title IS NOT NULL;

COMMIT;

ANALYZE;

-- ---------- Row counts ----------
SELECT 'title' AS table_name, count(*) FROM title
UNION ALL SELECT 'rating', count(*) FROM rating
UNION ALL SELECT 'genre', count(*) FROM genre
UNION ALL SELECT 'title_genre', count(*) FROM title_genre
UNION ALL SELECT 'person', count(*) FROM person
UNION ALL SELECT 'title_director', count(*) FROM title_director
UNION ALL SELECT 'title_principal', count(*) FROM title_principal
UNION ALL SELECT 'episode', count(*) FROM episode
UNION ALL SELECT 'title_aka', count(*) FROM title_aka;
