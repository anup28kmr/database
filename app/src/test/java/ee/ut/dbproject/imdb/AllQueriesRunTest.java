package ee.ut.dbproject.imdb;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.stream.Stream;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import ee.ut.dbproject.imdb.query.QueryCatalog;
import ee.ut.dbproject.imdb.query.QueryService;

/**
 * Smoke test: every query in the catalog executes without error, returns at
 * least one row, and can be EXPLAINed.
 * Requires the Docker database (docker compose up -d) with data loaded.
 */
@SpringBootTest
class AllQueriesRunTest {

    @Autowired QueryService service;

    static Stream<String> queryIds() {
        return new QueryCatalog().all().stream().map(q -> q.id());
    }

    @ParameterizedTest(name = "{0} runs and returns rows")
    @MethodSource("queryIds")
    @DisplayName("Every query returns rows")
    void everyQueryReturnsRows(String id) {
        QueryService.QueryResult result = service.run(id, Map.of());
        System.out.printf("%-20s %6d rows %8d ms%n", id, result.rows().size(), result.elapsedMillis());
        assertThat(result.rows()).as("rows of %s", id).isNotEmpty();
        assertThat(result.columns()).isNotEmpty();
    }

    @ParameterizedTest(name = "{0} has a query plan")
    @MethodSource("queryIds")
    void everyQueryCanBeExplained(String id) {
        assertThat(service.explain(id, Map.of(), false)).isNotEmpty();
    }
}
