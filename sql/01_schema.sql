-- =====================================================================
-- 01_schema.sql  —  Normalized IMDb schema (PostgreSQL)
-- Source: IMDb non-commercial datasets (https://data.imdb.com/non-commercial-datasets/)
-- Re-runnable: drops and recreates all final tables.
-- =====================================================================

DROP TABLE IF EXISTS title_aka, episode, title_principal, title_director,
                     person, title_genre, genre, rating, title CASCADE;

-- ---------------------------------------------------------------------
-- TITLE: every movie, series, episode, short, ... (title.basics)
-- ---------------------------------------------------------------------
CREATE TABLE title (
    tconst          varchar(12)  PRIMARY KEY,
    title_type      varchar(20)  NOT NULL
        CHECK (title_type IN ('movie','short','tvSeries','tvEpisode','tvMovie',
                              'tvMiniSeries','tvSpecial','tvShort','video',
                              'videoGame','tvPilot')),
    primary_title   text         NOT NULL,
    original_title  text,
    is_adult        boolean      NOT NULL DEFAULT false,
    start_year      smallint     CHECK (start_year BETWEEN 1870 AND 2100),
    end_year        smallint     CHECK (end_year   BETWEEN 1870 AND 2100),
    runtime_minutes integer      CHECK (runtime_minutes > 0),
    CONSTRAINT title_years_ordered
        CHECK (end_year IS NULL OR start_year IS NULL OR end_year >= start_year)
);

-- ---------------------------------------------------------------------
-- RATING: 1:1 with TITLE (title.ratings). Kept separate because not every
-- title is rated and ratings are refreshed independently of title data.
-- ---------------------------------------------------------------------
CREATE TABLE rating (
    tconst          varchar(12)  PRIMARY KEY
                    REFERENCES title(tconst) ON DELETE CASCADE,
    average_rating  numeric(3,1) NOT NULL CHECK (average_rating BETWEEN 1.0 AND 10.0),
    num_votes       integer      NOT NULL CHECK (num_votes >= 0)
);

-- ---------------------------------------------------------------------
-- GENRE + TITLE_GENRE: M:N. The raw file stores genres as a comma list
-- ("Drama,Romance"), which violates 1NF — normalized here.
-- ---------------------------------------------------------------------
CREATE TABLE genre (
    genre_id  smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name      varchar(30) NOT NULL UNIQUE
);

CREATE TABLE title_genre (
    tconst    varchar(12) REFERENCES title(tconst) ON DELETE CASCADE,
    genre_id  smallint    REFERENCES genre(genre_id),
    PRIMARY KEY (tconst, genre_id)
);

-- ---------------------------------------------------------------------
-- PERSON: actors, directors, writers, ... (name.basics)
-- ---------------------------------------------------------------------
CREATE TABLE person (
    nconst        varchar(12) PRIMARY KEY,
    primary_name  text        NOT NULL,
    birth_year    smallint    CHECK (birth_year > 0),
    death_year    smallint    CHECK (death_year > 0),
    CONSTRAINT person_life_ordered
        CHECK (death_year IS NULL OR birth_year IS NULL OR death_year >= birth_year)
);

-- ---------------------------------------------------------------------
-- TITLE_DIRECTOR: M:N "directs" relationship (title.crew.directors,
-- originally a comma list per title).
-- ---------------------------------------------------------------------
CREATE TABLE title_director (
    tconst  varchar(12) REFERENCES title(tconst)  ON DELETE CASCADE,
    nconst  varchar(12) REFERENCES person(nconst) ON DELETE CASCADE,
    PRIMARY KEY (tconst, nconst)
);

-- ---------------------------------------------------------------------
-- TITLE_PRINCIPAL: M:N "works on" relationship with attributes
-- (category, job, characters) — the principal cast/crew of a title.
-- ---------------------------------------------------------------------
CREATE TABLE title_principal (
    tconst      varchar(12) REFERENCES title(tconst)  ON DELETE CASCADE,
    ordering    smallint    CHECK (ordering > 0),
    nconst      varchar(12) NOT NULL REFERENCES person(nconst) ON DELETE CASCADE,
    category    varchar(30) NOT NULL
        CHECK (category IN ('actor','actress','self','director','writer','producer',
                            'composer','cinematographer','editor','production_designer',
                            'casting_director','archive_footage','archive_sound')),
    job         text,
    characters  text,
    PRIMARY KEY (tconst, ordering)
);

-- ---------------------------------------------------------------------
-- EPISODE: unary (recursive) relationship on TITLE — an episode title
-- belongs to exactly one parent series title (series 1:N episodes).
-- ---------------------------------------------------------------------
CREATE TABLE episode (
    tconst          varchar(12) PRIMARY KEY REFERENCES title(tconst) ON DELETE CASCADE,
    parent_tconst   varchar(12) NOT NULL    REFERENCES title(tconst) ON DELETE CASCADE,
    season_number   smallint    CHECK (season_number  >= 0),
    episode_number  integer     CHECK (episode_number >= 0),
    CONSTRAINT episode_not_own_parent CHECK (tconst <> parent_tconst)
);

-- ---------------------------------------------------------------------
-- TITLE_AKA: weak entity — alternative (localized) titles of a title,
-- identified by (tconst, ordering).
-- ---------------------------------------------------------------------
CREATE TABLE title_aka (
    tconst             varchar(12) REFERENCES title(tconst) ON DELETE CASCADE,
    ordering           smallint    CHECK (ordering > 0),
    aka_title          text        NOT NULL,
    region             varchar(10),
    language           varchar(10),
    is_original_title  boolean     NOT NULL DEFAULT false,
    PRIMARY KEY (tconst, ordering)
);
