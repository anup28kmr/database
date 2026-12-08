package ee.ut.dbproject.imdb.query;

import static ee.ut.dbproject.imdb.query.QueryDefinition.decParam;
import static ee.ut.dbproject.imdb.query.QueryDefinition.intParam;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Component;

/**
 * All project queries (mirrors sql/04_queries.sql, but with named parameters
 * so thresholds can be changed from the web UI and from tests).
 */
@Component
public class QueryCatalog {

    private static final String Q1 = "Which movies released after 2015 have a rating above 8.5 and at least 100,000 votes?";
    private static final String Q2 = "Who directed the 10 highest-rated movies of all time with more than 500,000 votes?";
    private static final String Q3 = "What is the average rating and the total number of movies for each genre?";
    private static final String Q4 = "Which actors have appeared in more than 50 movies, and what is the average rating of those movies?";
    private static final String Q5 = "Which directors have never directed a movie rated below 7.0?";
    private static final String Q6 = "Which people have worked as both director and actor on the same title?";
    private static final String Q7 = "For each TV series, how many seasons and episodes does it have, and which episode has the highest rating?";
    private static final String Q8 = "Which movies were released in the most regions or languages?";
    private static final String Q9 = "Which movies are rated higher than the average rating of their own genre and decade?";
    private static final String Q10 = "What were the top 3 highest-rated movies of each year between 2000 and 2024?";

    private final Map<String, QueryDefinition> queries = new LinkedHashMap<>();

    public QueryCatalog() {
        // ------------------------------------------------------------------ BASIC
        add(new QueryDefinition("b1", "Basic", "Movies released after a given year", "selection + projection",
                "π_{tconst, primary_title, start_year}(σ_{title_type='movie' ∧ start_year>2015}(title))",
                """
                SELECT tconst, primary_title, start_year
                FROM   title
                WHERE  title_type = 'movie' AND start_year > :year
                ORDER  BY start_year, primary_title
                LIMIT  :limit
                """,
                List.of(intParam("year", "Released after", 2015), intParam("limit", "Max rows", 20))));

        add(new QueryDefinition("b2", "Basic", "Highly rated titles with many votes", "selection on rating",
                "π_{tconst, average_rating, num_votes}(σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))",
                """
                SELECT tconst, average_rating, num_votes
                FROM   rating
                WHERE  average_rating > :minRating AND num_votes >= :minVotes
                ORDER  BY average_rating DESC, num_votes DESC
                LIMIT  :limit
                """,
                List.of(decParam("minRating", "Rating above", 8.5), intParam("minVotes", "Min votes", 100000),
                        intParam("limit", "Max rows", 20))));

        add(new QueryDefinition("b3", "Basic", Q1 + " (without joins)", "INTERSECT of keys",
                "π_{tconst}(σ_{title_type='movie' ∧ start_year>2015}(title)) ∩ π_{tconst}(σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))",
                """
                SELECT tconst FROM title  WHERE title_type = 'movie' AND start_year > :year
                INTERSECT
                SELECT tconst FROM rating WHERE average_rating > :minRating AND num_votes >= :minVotes
                ORDER BY tconst
                """,
                List.of(intParam("year", "Released after", 2015), decParam("minRating", "Rating above", 8.5),
                        intParam("minVotes", "Min votes", 100000))));

        add(new QueryDefinition("b4", "Basic", "Which title types exist?", "projection (π removes duplicates)",
                "π_{title_type}(title)",
                "SELECT DISTINCT title_type FROM title ORDER BY title_type",
                List.of()));

        add(new QueryDefinition("b5", "Basic", "How many titles of each type?", "grouping on one table",
                "γ_{title_type ; count(∗)↦n}(title)",
                "SELECT title_type, COUNT(*) AS n FROM title GROUP BY title_type ORDER BY n DESC",
                List.of()));

        // ------------------------------------------------------------------ Q1
        add(new QueryDefinition("q1", "Q1", Q1, "join",
                "π_{primary_title, start_year, average_rating, num_votes}(σ_{title_type='movie' ∧ start_year>2015}(title) ⋈ σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))",
                """
                SELECT t.primary_title, t.start_year, r.average_rating, r.num_votes
                FROM   title  t
                JOIN   rating r ON r.tconst = t.tconst
                WHERE  t.title_type = 'movie'
                  AND  t.start_year > :year
                  AND  r.average_rating > :minRating
                  AND  r.num_votes >= :minVotes
                ORDER  BY r.average_rating DESC, r.num_votes DESC
                """,
                List.of(intParam("year", "Released after", 2015), decParam("minRating", "Rating above", 8.5),
                        intParam("minVotes", "Min votes", 100000))));

        // ------------------------------------------------------------------ Q2
        add(new QueryDefinition("q2", "Q2", Q2, "CTE top-N + join",
                "M := σ_{title_type='movie' ∧ num_votes>500000}(title ⋈ rating) ;  Top10 := the 10 tuples of M with the highest average_rating   (ORDER BY … LIMIT: beyond RA) ;  π_{primary_title, primary_name}(Top10 ⋈ title_director ⋈ person)",
                """
                WITH top_movies AS (
                    SELECT t.tconst, t.primary_title, t.start_year, r.average_rating, r.num_votes
                    FROM   title t
                    JOIN   rating r ON r.tconst = t.tconst
                    WHERE  t.title_type = 'movie' AND r.num_votes > :minVotes
                    ORDER  BY r.average_rating DESC, r.num_votes DESC
                    LIMIT  :topN
                )
                SELECT tm.primary_title, tm.start_year, tm.average_rating, tm.num_votes,
                       string_agg(p.primary_name, ', ' ORDER BY p.primary_name) AS directors
                FROM   top_movies tm
                JOIN   title_director td ON td.tconst = tm.tconst
                JOIN   person p          ON p.nconst  = td.nconst
                GROUP  BY tm.tconst, tm.primary_title, tm.start_year, tm.average_rating, tm.num_votes
                ORDER  BY tm.average_rating DESC, tm.num_votes DESC
                """,
                List.of(intParam("minVotes", "More than votes", 500000), intParam("topN", "Top N", 10))));

        // ------------------------------------------------------------------ Q3
        add(new QueryDefinition("q3", "Q3", Q3, "GROUP BY",
                "γ_{name ; avg(average_rating)↦avg_rating, count(∗)↦movies}(σ_{title_type='movie'}(title) ⋈ rating ⋈ title_genre ⋈ genre)",
                """
                SELECT g.name                          AS genre,
                       ROUND(AVG(r.average_rating), 2) AS avg_rating,
                       COUNT(*)                        AS movies
                FROM   title t
                JOIN   rating r       ON r.tconst   = t.tconst
                JOIN   title_genre tg ON tg.tconst  = t.tconst
                JOIN   genre g        ON g.genre_id = tg.genre_id
                WHERE  t.title_type = 'movie'
                GROUP  BY g.name
                ORDER  BY avg_rating DESC
                """,
                List.of()));

        // ------------------------------------------------------------------ Q4
        add(new QueryDefinition("q4", "Q4", Q4, "GROUP BY + HAVING",
                "AM := π_{nconst, tconst}(σ_{category='actor' ∨ category='actress'}(title_principal) ⋈ σ_{title_type='movie'}(title)) ;  π_{primary_name, movies, avg_rating}(σ_{movies>50}(γ_{nconst ; count(∗)↦movies, avg(average_rating)↦avg_rating}(AM ⋈ rating)) ⋈ person)",
                """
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
                HAVING COUNT(*) > :minMovies
                ORDER  BY movies DESC, avg_rating DESC
                """,
                List.of(intParam("minMovies", "More than movies", 50))));

        // ------------------------------------------------------------------ Q5
        String q5Algebra = "DM := title_director ⋈ σ_{title_type='movie'}(title) ⋈ rating ;  π_{nconst}(DM) − π_{nconst}(σ_{average_rating<7.0}(DM))";
        add(new QueryDefinition("q5", "Q5", Q5, "NOT EXISTS (anti-join)", q5Algebra,
                """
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
                           AND  r2.average_rating < :threshold)
                GROUP  BY p.nconst, p.primary_name
                ORDER  BY movies DESC, avg_rating DESC
                LIMIT  :limit
                """,
                List.of(decParam("threshold", "Never below", 7.0), intParam("limit", "Max rows", 25))));

        add(new QueryDefinition("q5-notexists-count", "Q5", Q5, "NOT EXISTS, count", q5Algebra,
                """
                SELECT COUNT(DISTINCT td.nconst) AS directors
                FROM   title_director td
                JOIN   title  t ON t.tconst = td.tconst AND t.title_type = 'movie'
                JOIN   rating r ON r.tconst = td.tconst
                WHERE  NOT EXISTS (
                         SELECT 1
                         FROM   title_director td2
                         JOIN   title  t2 ON t2.tconst = td2.tconst AND t2.title_type = 'movie'
                         JOIN   rating r2 ON r2.tconst = td2.tconst
                         WHERE  td2.nconst = td.nconst
                           AND  r2.average_rating < :threshold)
                """,
                List.of(decParam("threshold", "Never below", 7.0))));

        add(new QueryDefinition("q5-except", "Q5", Q5, "EXCEPT (set difference), count", q5Algebra,
                """
                SELECT COUNT(*) AS directors FROM (
                    SELECT td.nconst
                    FROM   title_director td JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
                    JOIN   rating r ON r.tconst = td.tconst
                  EXCEPT
                    SELECT td.nconst
                    FROM   title_director td JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
                    JOIN   rating r ON r.tconst = td.tconst
                    WHERE  r.average_rating < :threshold
                ) s
                """,
                List.of(decParam("threshold", "Never below", 7.0))));

        add(new QueryDefinition("q5-having", "Q5", Q5, "GROUP BY + HAVING MIN, count", q5Algebra,
                """
                SELECT COUNT(*) AS directors FROM (
                    SELECT td.nconst
                    FROM   title_director td JOIN title t ON t.tconst = td.tconst AND t.title_type = 'movie'
                    JOIN   rating r ON r.tconst = td.tconst
                    GROUP  BY td.nconst
                    HAVING MIN(r.average_rating) >= :threshold
                ) s
                """,
                List.of(decParam("threshold", "Never below", 7.0))));

        // ------------------------------------------------------------------ Q6
        String q6Algebra = "π_{nconst, tconst}(title_director) ∩ π_{nconst, tconst}(σ_{category='actor' ∨ category='actress'}(title_principal))";
        add(new QueryDefinition("q6", "Q6", Q6, "INTERSECT, per person", q6Algebra,
                """
                WITH both_roles AS (
                    SELECT nconst, tconst FROM title_director
                    INTERSECT
                    SELECT nconst, tconst FROM title_principal WHERE category IN ('actor', 'actress')
                )
                SELECT p.primary_name,
                       COUNT(*) AS titles_directed_and_acted,
                       array_to_string((array_agg(t.primary_title ORDER BY r.num_votes DESC NULLS LAST))[1 : 3], ' | ') AS best_known
                FROM   both_roles b
                JOIN   person p ON p.nconst = b.nconst
                JOIN   title  t ON t.tconst = b.tconst
                LEFT   JOIN rating r ON r.tconst = b.tconst
                GROUP  BY p.nconst, p.primary_name
                ORDER  BY titles_directed_and_acted DESC
                LIMIT  :limit
                """,
                List.of(intParam("limit", "Max rows", 25))));

        add(new QueryDefinition("q6-join", "Q6", Q6, "equi-join, count of pairs", q6Algebra,
                """
                SELECT COUNT(DISTINCT (td.nconst, td.tconst)) AS director_actor_pairs
                FROM   title_director  td
                JOIN   title_principal tp ON tp.tconst = td.tconst
                                         AND tp.nconst = td.nconst
                                         AND tp.category IN ('actor', 'actress')
                """,
                List.of()));

        add(new QueryDefinition("q6-intersect-count", "Q6", Q6, "INTERSECT, count of pairs", q6Algebra,
                """
                SELECT COUNT(*) AS director_actor_pairs FROM (
                    SELECT nconst, tconst FROM title_director
                    INTERSECT
                    SELECT nconst, tconst FROM title_principal WHERE category IN ('actor', 'actress')
                ) s
                """,
                List.of()));

        // ------------------------------------------------------------------ Q7
        add(new QueryDefinition("q7", "Q7", Q7, "GROUP BY + ROW_NUMBER() window",
                "Seasons := γ_{parent_tconst ; count(∗)↦seasons}(π_{parent_tconst, season_number}(episode)) ;  Episodes := γ_{parent_tconst ; count(∗)↦episodes}(episode) ;  ER := π_{parent_tconst, tconst, average_rating}(episode ⋈ rating) ;  Best := ER − π_{parent_tconst, tconst, average_rating}(ER ⋈_{parent_tconst=p2 ∧ average_rating<r2} ρ_{parent_tconst↦p2, tconst↦t2, average_rating↦r2}(ER)) ;  ρ_{tconst↦parent_tconst}(π_{tconst, primary_title}(σ_{title_type='tvSeries' ∨ title_type='tvMiniSeries'}(title))) ⋈ Seasons ⋈ Episodes ⋈ Best",
                """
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
                SELECT s.primary_title AS series, st.seasons, st.episodes,
                       et.primary_title AS best_episode,
                       'S' || b.season_number || 'E' || b.episode_number AS code,
                       b.average_rating AS best_rating
                FROM   title  s
                JOIN   rating sr ON sr.tconst = s.tconst
                JOIN   stats  st ON st.parent_tconst = s.tconst
                LEFT   JOIN ranked b  ON b.parent_tconst = s.tconst AND b.rn = 1
                LEFT   JOIN title  et ON et.tconst = b.tconst
                WHERE  s.title_type IN ('tvSeries', 'tvMiniSeries')
                ORDER  BY sr.num_votes DESC
                LIMIT  :limit
                """,
                List.of(intParam("limit", "Max rows", 25))));

        add(new QueryDefinition("q7-distinct-on", "Q7", Q7, "DISTINCT ON (PostgreSQL)",
                "Seasons := γ_{parent_tconst ; count(∗)↦seasons}(π_{parent_tconst, season_number}(episode)) ;  Episodes := γ_{parent_tconst ; count(∗)↦episodes}(episode) ;  ER := π_{parent_tconst, tconst, average_rating}(episode ⋈ rating) ;  Best := ER − π_{parent_tconst, tconst, average_rating}(ER ⋈_{parent_tconst=p2 ∧ average_rating<r2} ρ_{parent_tconst↦p2, tconst↦t2, average_rating↦r2}(ER)) ;  ρ_{tconst↦parent_tconst}(π_{tconst, primary_title}(σ_{title_type='tvSeries' ∨ title_type='tvMiniSeries'}(title))) ⋈ Seasons ⋈ Episodes ⋈ Best",
                """
                SELECT DISTINCT ON (s.tconst)
                       s.primary_title AS series, et.primary_title AS best_episode,
                       'S' || e.season_number || 'E' || e.episode_number AS code, r.average_rating
                FROM   (SELECT t.tconst, t.primary_title
                        FROM title t JOIN rating sr ON sr.tconst = t.tconst
                        WHERE t.title_type IN ('tvSeries', 'tvMiniSeries')
                        ORDER BY sr.num_votes DESC LIMIT :limit) s
                JOIN   episode e  ON e.parent_tconst = s.tconst
                JOIN   rating  r  ON r.tconst = e.tconst
                JOIN   title   et ON et.tconst = e.tconst
                ORDER  BY s.tconst, r.average_rating DESC, r.num_votes DESC
                """,
                List.of(intParam("limit", "Series", 10))));

        // ------------------------------------------------------------------ Q8
        add(new QueryDefinition("q8", "Q8", Q8, "COUNT(DISTINCT)",
                "M := σ_{title_type='movie'}(title) ;  Reg := γ_{tconst ; count(region)↦regions}(π_{tconst, region}(M ⋈ title_aka)) ;  Lang := γ_{tconst ; count(language)↦languages}(π_{tconst, language}(M ⋈ title_aka)) ;  π_{primary_title, regions, languages}(M ⋈ Reg ⋈ Lang)",
                """
                SELECT t.primary_title, t.start_year,
                       COUNT(DISTINCT a.region)   AS regions,
                       COUNT(DISTINCT a.language) AS languages
                FROM   title t
                JOIN   title_aka a ON a.tconst = t.tconst
                WHERE  t.title_type = 'movie'
                GROUP  BY t.tconst, t.primary_title, t.start_year
                ORDER  BY regions DESC, languages DESC
                LIMIT  :limit
                """,
                List.of(intParam("limit", "Max rows", 15))));

        // ------------------------------------------------------------------ Q9
        String q9Algebra = "MG := π_{tconst, primary_title, genre_id, decade, average_rating}(σ_{title_type='movie'}(title) ⋈ rating ⋈ title_genre)   (decade = start_year/10·10) ;  Avg := γ_{genre_id, decade ; avg(average_rating)↦avg}(MG) ;  σ_{average_rating>avg}(MG ⋈ Avg)";
        add(new QueryDefinition("q9", "Q9", Q9, "CTE + join", q9Algebra,
                """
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
                  AND  mg.num_votes >= :minVotes
                ORDER  BY above_by DESC
                LIMIT  :limit
                """,
                List.of(intParam("minVotes", "Display: min votes", 100000), intParam("limit", "Max rows", 20))));

        add(new QueryDefinition("q9-cte-count", "Q9", Q9, "CTE + join, count", q9Algebra,
                """
                WITH mg AS (
                    SELECT tg.genre_id, t.start_year / 10 AS decade, r.average_rating, r.num_votes
                    FROM   title t
                    JOIN   rating r       ON r.tconst  = t.tconst
                    JOIN   title_genre tg ON tg.tconst = t.tconst
                    WHERE  t.title_type = 'movie' AND t.start_year IS NOT NULL
                ),
                avg_gd AS (SELECT genre_id, decade, AVG(average_rating) AS avg_rating FROM mg GROUP BY genre_id, decade)
                SELECT COUNT(*) AS movie_genre_pairs_above_avg
                FROM   mg JOIN avg_gd a USING (genre_id, decade)
                WHERE  mg.average_rating > a.avg_rating
                  AND  mg.num_votes >= :minVotes
                """,
                List.of(intParam("minVotes", "Count only movies with votes ≥", 1000000))));

        add(new QueryDefinition("q9-correlated", "Q9", Q9, "correlated subquery, count", q9Algebra,
                """
                SELECT COUNT(*) AS movie_genre_pairs_above_avg
                FROM   title t
                JOIN   rating r       ON r.tconst  = t.tconst
                JOIN   title_genre tg ON tg.tconst = t.tconst
                WHERE  t.title_type = 'movie'
                  AND  t.start_year IS NOT NULL
                  AND  r.num_votes >= :minVotes
                  AND  r.average_rating > (
                         SELECT AVG(r2.average_rating)
                         FROM   title t2
                         JOIN   rating r2       ON r2.tconst  = t2.tconst
                         JOIN   title_genre tg2 ON tg2.tconst = t2.tconst
                         WHERE  t2.title_type = 'movie'
                           AND  tg2.genre_id = tg.genre_id
                           AND  t2.start_year / 10 = t.start_year / 10)
                """,
                List.of(intParam("minVotes", "Count only movies with votes ≥", 1000000))));

        add(new QueryDefinition("q9-window", "Q9", Q9, "AVG() OVER window, count", q9Algebra,
                """
                SELECT COUNT(*) AS movie_genre_pairs_above_avg FROM (
                    SELECT r.average_rating, r.num_votes,
                           AVG(r.average_rating) OVER (PARTITION BY tg.genre_id, t.start_year / 10) AS avg_gd
                    FROM   title t
                    JOIN   rating r       ON r.tconst  = t.tconst
                    JOIN   title_genre tg ON tg.tconst = t.tconst
                    WHERE  t.title_type = 'movie' AND t.start_year IS NOT NULL
                ) s
                WHERE average_rating > avg_gd AND num_votes >= :minVotes
                """,
                List.of(intParam("minVotes", "Count only movies with votes ≥", 1000000))));

        // ------------------------------------------------------------------ Q10
        String q10Algebra = "M := π_{tconst, start_year, average_rating}(σ_{title_type='movie' ∧ start_year≥2000 ∧ start_year≤2024}(title ⋈ rating)) ;  B := γ_{tconst ; count(∗)↦better}(M ⋈_{start_year=y2 ∧ average_rating<r2} ρ_{tconst↦t2, start_year↦y2, average_rating↦r2}(M)) ;  Top3 := (π_{tconst}(M) − π_{tconst}(B)) ∪ π_{tconst}(σ_{better<3}(B))";
        add(new QueryDefinition("q10", "Q10", Q10, "ROW_NUMBER() window", q10Algebra,
                """
                WITH ranked AS (
                    SELECT t.start_year, t.primary_title, r.average_rating, r.num_votes,
                           ROW_NUMBER() OVER (PARTITION BY t.start_year
                                              ORDER BY r.average_rating DESC, r.num_votes DESC) AS rnk
                    FROM   title t
                    JOIN   rating r ON r.tconst = t.tconst
                    WHERE  t.title_type = 'movie'
                      AND  t.start_year BETWEEN :fromYear AND :toYear
                )
                SELECT start_year, rnk, primary_title, average_rating, num_votes
                FROM   ranked
                WHERE  rnk <= :topN
                ORDER  BY start_year, rnk
                """,
                List.of(intParam("fromYear", "From year", 2000), intParam("toYear", "To year", 2024),
                        intParam("topN", "Top N per year", 3))));

        add(new QueryDefinition("q10-lateral", "Q10", Q10, "LATERAL join", q10Algebra,
                """
                SELECT y.year AS start_year, x.primary_title, x.average_rating, x.num_votes
                FROM   generate_series(:fromYear, :toYear) AS y(year)
                CROSS  JOIN LATERAL (
                    SELECT t.primary_title, r.average_rating, r.num_votes
                    FROM   title t
                    JOIN   rating r ON r.tconst = t.tconst
                    WHERE  t.title_type = 'movie' AND t.start_year = y.year
                    ORDER  BY r.average_rating DESC, r.num_votes DESC
                    LIMIT  :topN
                ) x
                ORDER  BY y.year, x.average_rating DESC, x.num_votes DESC
                """,
                List.of(intParam("fromYear", "From year", 2000), intParam("toYear", "To year", 2024),
                        intParam("topN", "Top N per year", 3))));
    }

    private void add(QueryDefinition q) {
        if (queries.putIfAbsent(q.id(), q) != null) {
            throw new IllegalStateException("Duplicate query id " + q.id());
        }
    }

    public List<QueryDefinition> all() {
        return List.copyOf(queries.values());
    }

    public Optional<QueryDefinition> find(String id) {
        return Optional.ofNullable(queries.get(id));
    }
}
