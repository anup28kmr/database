-- =====================================================================
-- 04_queries.sql  —  The 10 project questions (+ basic no-join queries)
-- Relational algebra (RA) is given in comments above each query.
-- Notation (Lecture 7): σ selection, π projection (removes duplicates), ρ rename with ↦,
--   × product, ⋈ natural join, ⋈_θ theta join, ∪ ∩ − set operators, := names an intermediate
--   result, γ_{G ; f↦a} grouping and aggregation (extension). Subscripts are written _{…}.
--   ORDER BY, LIMIT and window functions have no RA operator.
-- =====================================================================
\pset pager off
\pset footer on

-- =====================================================================
-- PART A. BASIC SQL — single table, no joins (RA correspondence)
-- =====================================================================

\echo '--- B1: Movies released after 2015 (selection + projection) ---'
-- RA (Lecture 7 notation):
--   π_{tconst, primary_title, start_year}(σ_{title_type='movie' ∧ start_year>2015}(title))
SELECT tconst, primary_title, start_year
FROM   title
WHERE  title_type = 'movie' AND start_year > 2015
ORDER  BY start_year, primary_title
LIMIT  10;

\echo '--- B2: Highly rated titles with many votes (selection on rating) ---'
-- RA (Lecture 7 notation):
--   π_{tconst, average_rating, num_votes}(σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))
SELECT tconst, average_rating, num_votes
FROM   rating
WHERE  average_rating > 8.5 AND num_votes >= 100000
ORDER  BY average_rating DESC
LIMIT  10;

\echo '--- B3: Q1 without joins: intersection of B1 and B2 keys ---'
-- RA (Lecture 7 notation):
--   π_{tconst}(σ_{title_type='movie' ∧ start_year>2015}(title)) ∩ π_{tconst}(σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))
SELECT tconst FROM title  WHERE title_type = 'movie' AND start_year > 2015
INTERSECT
SELECT tconst FROM rating WHERE average_rating > 8.5 AND num_votes >= 100000;

\echo '--- B4: Distinct title types (projection with duplicate elimination) ---'
-- RA (Lecture 7 notation):
--   π_{title_type}(title)
SELECT DISTINCT title_type FROM title ORDER BY title_type;

\echo '--- B5: Number of titles per type (grouping on one table) ---'
-- RA (Lecture 7 notation):
--   γ_{title_type ; count(∗)↦n}(title)
SELECT title_type, COUNT(*) AS n
FROM   title
GROUP  BY title_type
ORDER  BY n DESC;

-- =====================================================================
-- PART B. THE 10 QUESTIONS
-- =====================================================================

\echo '=== Q1: Movies released after 2015 with rating > 8.5 and >= 100,000 votes ==='
-- RA (Lecture 7 notation):
--   π_{primary_title, start_year, average_rating, num_votes}(σ_{title_type='movie' ∧ start_year>2015}(title) ⋈ σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))
SELECT t.primary_title, t.start_year, r.average_rating, r.num_votes
FROM   title  t
JOIN   rating r ON r.tconst = t.tconst
WHERE  t.title_type = 'movie'
  AND  t.start_year > 2015
  AND  r.average_rating > 8.5
  AND  r.num_votes >= 100000
ORDER  BY r.average_rating DESC, r.num_votes DESC;


\echo '=== Q2: Directors of the 10 highest-rated movies with > 500,000 votes ==='
-- RA (Lecture 7 notation):
--   M := σ_{title_type='movie' ∧ num_votes>500000}(title ⋈ rating)
--   Top10 := the 10 tuples of M with the highest average_rating   (ORDER BY … LIMIT: beyond RA)
--   π_{primary_title, primary_name}(Top10 ⋈ title_director ⋈ person)
WITH top10 AS (
    SELECT t.tconst, t.primary_title, t.start_year, r.average_rating, r.num_votes
    FROM   title t
    JOIN   rating r ON r.tconst = t.tconst
    WHERE  t.title_type = 'movie' AND r.num_votes > 500000
    ORDER  BY r.average_rating DESC, r.num_votes DESC
    LIMIT  10
)
SELECT tp.primary_title, tp.start_year, tp.average_rating, tp.num_votes,
       string_agg(p.primary_name, ', ' ORDER BY p.primary_name) AS directors
FROM   top10 tp
JOIN   title_director td ON td.tconst = tp.tconst
JOIN   person p          ON p.nconst  = td.nconst
GROUP  BY tp.tconst, tp.primary_title, tp.start_year, tp.average_rating, tp.num_votes
ORDER  BY tp.average_rating DESC, tp.num_votes DESC;


\echo '=== Q3: Average rating and number of movies per genre ==='
-- RA (Lecture 7 notation):
--   γ_{name ; avg(average_rating)↦avg_rating, count(∗)↦movies}(σ_{title_type='movie'}(title) ⋈ rating ⋈ title_genre ⋈ genre)
SELECT g.name                          AS genre,
       ROUND(AVG(r.average_rating), 2) AS avg_rating,
       COUNT(*)                        AS movies
FROM   title t
JOIN   rating r       ON r.tconst   = t.tconst
JOIN   title_genre tg ON tg.tconst  = t.tconst
JOIN   genre g        ON g.genre_id = tg.genre_id
WHERE  t.title_type = 'movie'
GROUP  BY g.name
ORDER  BY avg_rating DESC;


\echo '=== Q4: Actors in more than 50 movies, with the average rating of those movies ==='
-- RA (Lecture 7 notation):
--   AM := π_{nconst, tconst}(σ_{category='actor' ∨ category='actress'}(title_principal) ⋈ σ_{title_type='movie'}(title))
--   π_{primary_name, movies, avg_rating}(σ_{movies>50}(γ_{nconst ; count(∗)↦movies, avg(average_rating)↦avg_rating}(AM ⋈ rating)) ⋈ person)
WITH actor_movie AS (
    SELECT DISTINCT tp.nconst, tp.tconst
    FROM   title_principal tp
    JOIN   title t ON t.tconst = tp.tconst
    WHERE  tp.category IN ('actor', 'actress')
      AND  t.title_type = 'movie'
)
SELECT p.primary_name,
       COUNT(*)                        AS movies,
       ROUND(AVG(r.average_rating), 2) AS avg_rating
FROM   actor_movie am
JOIN   rating r ON r.tconst = am.tconst
JOIN   person p ON p.nconst = am.nconst
GROUP  BY p.nconst, p.primary_name
HAVING COUNT(*) > 50
ORDER  BY movies DESC, avg_rating DESC;


\echo '=== Q5: Directors who never directed a movie rated below 7.0 (top 25 by #movies) ==='
-- RA (Lecture 7 notation):
--   DM := title_director ⋈ σ_{title_type='movie'}(title) ⋈ rating
--   π_{nconst}(DM) − π_{nconst}(σ_{average_rating<7.0}(DM))
-- Version A: NOT EXISTS (anti-join)
SELECT p.primary_name,
       COUNT(*)                        AS movies,
       MIN(r.average_rating)           AS lowest_rating,
       ROUND(AVG(r.average_rating), 2) AS avg_rating
FROM   title_director td
JOIN   title  t ON t.tconst = td.tconst AND t.title_type = 'movie'
JOIN   rating r ON r.tconst = td.tconst
JOIN   person p ON p.nconst = td.nconst
WHERE  NOT EXISTS (
         SELECT 1
         FROM   title_director td2
         JOIN   title  t2 ON t2.tconst = td2.tconst AND t2.title_type = 'movie'
         JOIN   rating r2 ON r2.tconst = td2.tconst
         WHERE  td2.nconst = td.nconst
           AND  r2.average_rating < 7.0)
GROUP  BY p.nconst, p.primary_name
ORDER  BY movies DESC, avg_rating DESC
LIMIT  25;

\echo '--- Q5 version B: EXCEPT (literal set difference), count only ---'
SELECT COUNT(*) AS directors_never_below_7 FROM (
    SELECT td.nconst
    FROM   title_director td JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
    JOIN   rating r ON r.tconst = td.tconst
  EXCEPT
    SELECT td.nconst
    FROM   title_director td JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
    JOIN   rating r ON r.tconst = td.tconst
    WHERE  r.average_rating < 7.0
) s;

\echo '--- Q5 version C: GROUP BY + HAVING MIN(rating) >= 7.0, count only ---'
SELECT COUNT(*) AS directors_never_below_7 FROM (
    SELECT td.nconst
    FROM   title_director td JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
    JOIN   rating r ON r.tconst = td.tconst
    GROUP  BY td.nconst
    HAVING MIN(r.average_rating) >= 7.0
) s;


\echo '=== Q6: People who were both director and actor on the same title ==='
-- RA (Lecture 7 notation):
--   π_{nconst, tconst}(title_director) ∩ π_{nconst, tconst}(σ_{category='actor' ∨ category='actress'}(title_principal))
-- Version A: INTERSECT, summarised per person (top 25)
WITH both_roles AS (
    SELECT nconst, tconst FROM title_director
    INTERSECT
    SELECT nconst, tconst FROM title_principal WHERE category IN ('actor', 'actress')
)
SELECT p.primary_name,
       COUNT(*) AS titles_directed_and_acted,
       (array_agg(t.primary_title ORDER BY r.num_votes DESC NULLS LAST))[1:3] AS best_known
FROM   both_roles b
JOIN   person p ON p.nconst = b.nconst
JOIN   title  t ON t.tconst = b.tconst
LEFT   JOIN rating r ON r.tconst = b.tconst
GROUP  BY p.nconst, p.primary_name
ORDER  BY titles_directed_and_acted DESC
LIMIT  25;

\echo '--- Q6 version B: equi-join, total number of (person, title) pairs ---'
SELECT COUNT(DISTINCT (td.nconst, td.tconst)) AS director_actor_pairs
FROM   title_director  td
JOIN   title_principal tp ON tp.tconst = td.tconst
                         AND tp.nconst = td.nconst
                         AND tp.category IN ('actor', 'actress');


\echo '=== Q7: Seasons, episodes and best-rated episode per TV series (top 25 by votes) ==='
-- RA (Lecture 7 notation):
--   Seasons := γ_{parent_tconst ; count(∗)↦seasons}(π_{parent_tconst, season_number}(episode))
--   Episodes := γ_{parent_tconst ; count(∗)↦episodes}(episode)
--   ER := π_{parent_tconst, tconst, average_rating}(episode ⋈ rating)
--   Best := ER − π_{parent_tconst, tconst, average_rating}(ER ⋈_{parent_tconst=p2 ∧ average_rating<r2} ρ_{parent_tconst↦p2, tconst↦t2, average_rating↦r2}(ER))
--   ρ_{tconst↦parent_tconst}(π_{tconst, primary_title}(σ_{title_type='tvSeries' ∨ title_type='tvMiniSeries'}(title))) ⋈ Seasons ⋈ Episodes ⋈ Best
-- Version A: window function ROW_NUMBER()
WITH stats AS (
    SELECT parent_tconst,
           COUNT(DISTINCT season_number) AS seasons,
           COUNT(*)                      AS episodes
    FROM   episode
    GROUP  BY parent_tconst
),
ranked AS (
    SELECT e.parent_tconst, e.tconst, e.season_number, e.episode_number, r.average_rating,
           ROW_NUMBER() OVER (PARTITION BY e.parent_tconst
                              ORDER BY r.average_rating DESC, r.num_votes DESC) AS rn
    FROM   episode e
    JOIN   rating  r ON r.tconst = e.tconst
)
SELECT s.primary_title                           AS series,
       st.seasons, st.episodes,
       et.primary_title                          AS best_episode,
       'S' || b.season_number || 'E' || b.episode_number AS code,
       b.average_rating                          AS best_rating
FROM   title  s
JOIN   rating sr ON sr.tconst = s.tconst
JOIN   stats  st ON st.parent_tconst = s.tconst
LEFT   JOIN ranked b  ON b.parent_tconst = s.tconst AND b.rn = 1
LEFT   JOIN title  et ON et.tconst = b.tconst
WHERE  s.title_type IN ('tvSeries', 'tvMiniSeries')
ORDER  BY sr.num_votes DESC
LIMIT  25;

\echo '--- Q7 version B: best episode via DISTINCT ON (PostgreSQL-specific), 5 most-voted series ---'
SELECT DISTINCT ON (s.tconst)
       s.primary_title AS series, et.primary_title AS best_episode, r.average_rating
FROM   (SELECT t.tconst, t.primary_title
        FROM title t JOIN rating sr ON sr.tconst = t.tconst
        WHERE t.title_type IN ('tvSeries', 'tvMiniSeries')
        ORDER BY sr.num_votes DESC LIMIT 5) s
JOIN   episode e  ON e.parent_tconst = s.tconst
JOIN   rating  r  ON r.tconst = e.tconst
JOIN   title   et ON et.tconst = e.tconst
ORDER  BY s.tconst, r.average_rating DESC, r.num_votes DESC;


\echo '=== Q8: Movies released in the most regions / languages (top 15) ==='
-- RA (Lecture 7 notation):
--   M := σ_{title_type='movie'}(title)
--   Reg := γ_{tconst ; count(region)↦regions}(π_{tconst, region}(M ⋈ title_aka))
--   Lang := γ_{tconst ; count(language)↦languages}(π_{tconst, language}(M ⋈ title_aka))
--   π_{primary_title, regions, languages}(M ⋈ Reg ⋈ Lang)
SELECT t.primary_title, t.start_year,
       COUNT(DISTINCT a.region)   AS regions,
       COUNT(DISTINCT a.language) AS languages
FROM   title t
JOIN   title_aka a ON a.tconst = t.tconst
WHERE  t.title_type = 'movie'
GROUP  BY t.tconst, t.primary_title, t.start_year
ORDER  BY regions DESC, languages DESC
LIMIT  15;


\echo '=== Q9: Movies rated above the average of their own genre and decade ==='
-- RA (Lecture 7 notation):
--   MG := π_{tconst, primary_title, genre_id, decade, average_rating}(σ_{title_type='movie'}(title) ⋈ rating ⋈ title_genre)   (decade = start_year/10·10)
--   Avg := γ_{genre_id, decade ; avg(average_rating)↦avg}(MG)
--   σ_{average_rating>avg}(MG ⋈ Avg)
-- Version A: CTE + join (the per-group average is computed once)
WITH mg AS (
    SELECT t.tconst, t.primary_title, tg.genre_id,
           (t.start_year / 10) * 10 AS decade, r.average_rating, r.num_votes
    FROM   title t
    JOIN   rating r       ON r.tconst  = t.tconst
    JOIN   title_genre tg ON tg.tconst = t.tconst
    WHERE  t.title_type = 'movie' AND t.start_year IS NOT NULL
),
avg_gd AS (
    SELECT genre_id, decade, AVG(average_rating) AS avg_rating
    FROM   mg
    GROUP  BY genre_id, decade
)
SELECT mg.primary_title, g.name AS genre, mg.decade,
       mg.average_rating, ROUND(a.avg_rating, 2) AS genre_decade_avg,
       ROUND(mg.average_rating - a.avg_rating, 2) AS above_by
FROM   mg
JOIN   avg_gd a ON a.genre_id = mg.genre_id AND a.decade = mg.decade
JOIN   genre  g ON g.genre_id = mg.genre_id
WHERE  mg.average_rating > a.avg_rating
  AND  mg.num_votes >= 100000            -- display filter: well-known movies only
ORDER  BY above_by DESC
LIMIT  20;

\echo '--- Q9 version B: correlated subquery, count of (movie, genre) pairs above average (movies with >= 1M votes; ~100 ms per outer row!) ---'
SELECT COUNT(*) AS movie_genre_pairs_above_avg
FROM   title t
JOIN   rating r       ON r.tconst  = t.tconst
JOIN   title_genre tg ON tg.tconst = t.tconst
WHERE  t.title_type = 'movie'
  AND  t.start_year IS NOT NULL
  AND  r.num_votes >= 1000000  -- outer filter only: averages still use ALL movies
  AND  r.average_rating > (
         SELECT AVG(r2.average_rating)
         FROM   title t2
         JOIN   rating r2       ON r2.tconst  = t2.tconst
         JOIN   title_genre tg2 ON tg2.tconst = t2.tconst
         WHERE  t2.title_type = 'movie'
           AND  tg2.genre_id = tg.genre_id
           AND  t2.start_year / 10 = t.start_year / 10);

\echo '--- Q9 version C: window function AVG() OVER (PARTITION BY genre, decade), same count ---'
SELECT COUNT(*) AS movie_genre_pairs_above_avg FROM (
    SELECT r.average_rating, r.num_votes,
           AVG(r.average_rating) OVER (PARTITION BY tg.genre_id, t.start_year / 10) AS avg_gd
    FROM   title t
    JOIN   rating r       ON r.tconst  = t.tconst
    JOIN   title_genre tg ON tg.tconst = t.tconst
    WHERE  t.title_type = 'movie' AND t.start_year IS NOT NULL
) s
WHERE average_rating > avg_gd AND num_votes >= 1000000;


\echo '=== Q10: Top 3 highest-rated movies of each year, 2000-2024 ==='
-- RA (Lecture 7 notation):
--   M := π_{tconst, start_year, average_rating}(σ_{title_type='movie' ∧ start_year≥2000 ∧ start_year≤2024}(title ⋈ rating))
--   B := γ_{tconst ; count(∗)↦better}(M ⋈_{start_year=y2 ∧ average_rating<r2} ρ_{tconst↦t2, start_year↦y2, average_rating↦r2}(M))
--   Top3 := (π_{tconst}(M) − π_{tconst}(B)) ∪ π_{tconst}(σ_{better<3}(B))
-- Version A: window function
WITH ranked AS (
    SELECT t.start_year, t.primary_title, r.average_rating, r.num_votes,
           ROW_NUMBER() OVER (PARTITION BY t.start_year
                              ORDER BY r.average_rating DESC, r.num_votes DESC) AS rnk
    FROM   title t
    JOIN   rating r ON r.tconst = t.tconst
    WHERE  t.title_type = 'movie'
      AND  t.start_year BETWEEN 2000 AND 2024
)
SELECT start_year, rnk, primary_title, average_rating, num_votes
FROM   ranked
WHERE  rnk <= 3
ORDER  BY start_year, rnk;

\echo '--- Q10 version B: LATERAL join (top-N per group), first 3 years only ---'
SELECT y.year, x.primary_title, x.average_rating, x.num_votes
FROM   generate_series(2000, 2002) AS y(year)
CROSS  JOIN LATERAL (
    SELECT t.primary_title, r.average_rating, r.num_votes
    FROM   title t
    JOIN   rating r ON r.tconst = t.tconst
    WHERE  t.title_type = 'movie' AND t.start_year = y.year
    ORDER  BY r.average_rating DESC, r.num_votes DESC
    LIMIT  3
) x
ORDER  BY y.year, x.average_rating DESC;
