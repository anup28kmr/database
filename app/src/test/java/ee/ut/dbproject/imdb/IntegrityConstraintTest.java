package ee.ut.dbproject.imdb;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;

/**
 * Ad-hoc test data for the integrity constraints (CHECK, FOREIGN KEY,
 * PRIMARY KEY, UNIQUE, NOT NULL). Every test runs in a transaction that is
 * rolled back afterwards, so the database is never changed.
 */
@SpringBootTest
@Transactional
class IntegrityConstraintTest {

    @Autowired JdbcTemplate jdbc;

    @ParameterizedTest(name = "rejected: {0}")
    @CsvSource(delimiter = '|', textBlock = """
        CHECK rating above 10           | INSERT INTO rating VALUES ('tt0111161', 10.5, 5)
        CHECK negative votes            | UPDATE rating SET num_votes = -1 WHERE tconst = 'tt0111161'
        FK rating of missing title      | INSERT INTO rating VALUES ('tt00000000', 7.0, 100)
        CHECK unknown title_type        | INSERT INTO title (tconst, title_type, primary_title) VALUES ('tt99999910', 'podcast', 'X')
        NOT NULL primary_title          | INSERT INTO title (tconst, title_type, primary_title) VALUES ('tt99999911', 'movie', NULL)
        PK duplicate title              | INSERT INTO title (tconst, title_type, primary_title) VALUES ('tt0111161', 'movie', 'Copy')
        UNIQUE duplicate genre          | INSERT INTO genre (name) VALUES ('Drama')
        CHECK end_year before start     | INSERT INTO title (tconst, title_type, primary_title, start_year, end_year) VALUES ('tt99999912', 'tvSeries', 'X', 2020, 2010)
        CHECK death before birth        | INSERT INTO person VALUES ('nm99999901', 'Test Person', 1990, 1980)
        CHECK episode is its own parent | INSERT INTO episode VALUES ('tt0111161', 'tt0111161', 1, 1)
        CHECK unknown category          | INSERT INTO title_principal VALUES ('tt0111161', 99, 'nm0000209', 'catering', NULL, NULL)
        FK principal of missing person  | INSERT INTO title_principal VALUES ('tt0111161', 99, 'nm00000000', 'actor', NULL, NULL)
        CHECK runtime must be positive  | INSERT INTO title (tconst, title_type, primary_title, runtime_minutes) VALUES ('tt99999913', 'movie', 'X', 0)
        """)
    void invalidDataIsRejected(String constraint, String sql) {
        assertThatThrownBy(() -> jdbc.update(sql))
                .as(constraint)
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    @DisplayName("valid ad-hoc movie with rating and genres is accepted")
    void validDataIsAccepted() {
        jdbc.update("INSERT INTO title (tconst, title_type, primary_title, start_year, runtime_minutes) "
                + "VALUES ('tt99999914', 'movie', 'Valid Movie', 2025, 95)");
        jdbc.update("INSERT INTO rating VALUES ('tt99999914', 7.5, 1500)");
        jdbc.update("INSERT INTO title_genre SELECT 'tt99999914', genre_id FROM genre WHERE name IN ('Drama','Comedy')");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM title_genre WHERE tconst = 'tt99999914'", Long.class))
                .isEqualTo(2);
    }

    @Test
    @DisplayName("ON DELETE CASCADE removes the rating, genres and principals of a deleted title")
    void deleteCascades() {
        jdbc.update("DELETE FROM title WHERE tconst = 'tt0111161'");
        for (String table : new String[] {"rating", "title_genre", "title_principal", "title_director", "title_aka"}) {
            assertThat(jdbc.queryForObject("SELECT count(*) FROM " + table + " WHERE tconst = 'tt0111161'", Long.class))
                    .as(table).isZero();
        }
    }
}
