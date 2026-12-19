-- =====================================================================
-- 02_staging.sql  —  Raw staging tables, one per IMDb TSV file.
-- All columns are TEXT so that COPY never fails on dirty values;
-- cleaning/typing happens in 03_load.sql.
-- Files are loaded by scripts/load_staging.sh (gzip -dc | \copy ... FROM STDIN).
-- =====================================================================

DROP SCHEMA IF EXISTS staging CASCADE;
CREATE SCHEMA staging;

CREATE UNLOGGED TABLE staging.title_basics (
    tconst text, titleType text, primaryTitle text, originalTitle text,
    isAdult text, startYear text, endYear text, runtimeMinutes text, genres text);

CREATE UNLOGGED TABLE staging.title_ratings (
    tconst text, averageRating text, numVotes text);

CREATE UNLOGGED TABLE staging.title_crew (
    tconst text, directors text, writers text);

CREATE UNLOGGED TABLE staging.title_episode (
    tconst text, parentTconst text, seasonNumber text, episodeNumber text);

CREATE UNLOGGED TABLE staging.title_principals (
    tconst text, ordering text, nconst text, category text, job text, characters text);

CREATE UNLOGGED TABLE staging.title_akas (
    titleId text, ordering text, title text, region text, language text,
    types text, attributes text, isOriginalTitle text);

CREATE UNLOGGED TABLE staging.name_basics (
    nconst text, primaryName text, birthYear text, deathYear text,
    primaryProfession text, knownForTitles text);
