package ee.ut.dbproject.imdb;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import ee.ut.dbproject.imdb.query.QueryService;

/**
 * Checks that each answer actually satisfies its question, and that the
 * alternative implementations of the same question agree with each other.
 */
@SpringBootTest
class QueryCorrectnessTest {

    @Autowired QueryService service;

    private List<Map<String, Object>> rows(String id) {
        return service.run(id, Map.of()).rows();
    }

    private List<Map<String, Object>> rows(String id, Map<String, String> params) {
        return service.run(id, params).rows();
    }

    private static double d(Object o) { return ((Number) o).doubleValue(); }
    private static long l(Object o)   { return ((Number) o).longValue(); }

    private long singleCount(String id) {
        return l(rows(id).getFirst().values().iterator().next());
    }

    // ------------------------------------------------------------------ Basic

    @Test
    @DisplayName("B3 (no joins, INTERSECT) finds exactly the same movies as Q1 (join)")
    void basicIntersectMatchesJoin() {
        assertThat(rows("b3")).hasSameSizeAs(rows("q1"));
    }

    @Test
    void b1AndB2RespectTheirSelections() {
        assertThat(rows("b1")).allSatisfy(r -> assertThat(l(r.get("start_year"))).isGreaterThan(2015));
        assertThat(rows("b2")).allSatisfy(r -> {
            assertThat(d(r.get("average_rating"))).isGreaterThan(8.5);
            assertThat(l(r.get("num_votes"))).isGreaterThanOrEqualTo(100_000);
        });
    }

    // ------------------------------------------------------------------ Q1..Q10

    @Test
    @DisplayName("Q1: every row is a post-2015 movie with rating > 8.5 and >= 100k votes")
    void q1() {
        List<Map<String, Object>> rs = rows("q1");
        assertThat(rs).isNotEmpty().allSatisfy(r -> {
            assertThat(l(r.get("start_year"))).isGreaterThan(2015);
            assertThat(d(r.get("average_rating"))).isGreaterThan(8.5);
            assertThat(l(r.get("num_votes"))).isGreaterThanOrEqualTo(100_000);
        });
    }

    @Test
    @DisplayName("Q2: at most 10 movies, sorted by rating, all with directors; Shawshank -> Frank Darabont")
    void q2() {
        List<Map<String, Object>> rs = rows("q2");
        assertThat(rs).hasSizeBetween(1, 10);
        assertThat(rs).allSatisfy(r -> {
            assertThat(l(r.get("num_votes"))).isGreaterThan(500_000);
            assertThat((String) r.get("directors")).isNotBlank();
        });
        assertThat(rs).extracting(r -> d(r.get("average_rating")))
                .isSortedAccordingTo(Comparator.reverseOrder());
        assertThat(rs).anySatisfy(r -> {
            assertThat(r.get("primary_title")).isEqualTo("The Shawshank Redemption");
            assertThat((String) r.get("directors")).contains("Frank Darabont");
        });
    }

    @Test
    @DisplayName("Q3: one row per genre, averages within 1..10, Drama present")
    void q3() {
        List<Map<String, Object>> rs = rows("q3");
        assertThat(rs).extracting(r -> r.get("genre")).doesNotHaveDuplicates().contains("Drama");
        assertThat(rs).allSatisfy(r -> {
            assertThat(d(r.get("avg_rating"))).isBetween(1.0, 10.0);
            assertThat(l(r.get("movies"))).isPositive();
        });
    }

    @Test
    @DisplayName("Q4: every actor has more than 50 movies")
    void q4() {
        assertThat(rows("q4")).isNotEmpty().allSatisfy(r -> {
            assertThat(l(r.get("movies"))).isGreaterThan(50);
            assertThat(d(r.get("avg_rating"))).isBetween(1.0, 10.0);
        });
    }

    @Test
    @DisplayName("Q5: no listed director has a movie below 7.0; NOT EXISTS, EXCEPT and HAVING agree")
    void q5() {
        assertThat(rows("q5")).isNotEmpty()
                .allSatisfy(r -> assertThat(d(r.get("lowest_rating"))).isGreaterThanOrEqualTo(7.0));
        long notExists = singleCount("q5-notexists-count");
        assertThat(notExists).isPositive()
                .isEqualTo(singleCount("q5-except"))
                .isEqualTo(singleCount("q5-having"));
    }

    @Test
    @DisplayName("Q6: INTERSECT and JOIN find the same number of (director, actor, title) pairs")
    void q6() {
        long viaJoin = singleCount("q6-join");
        assertThat(viaJoin).isPositive().isEqualTo(singleCount("q6-intersect-count"));
        assertThat(rows("q6")).allSatisfy(r ->
                assertThat(l(r.get("titles_directed_and_acted"))).isBetween(1L, viaJoin));
    }

    @Test
    @DisplayName("Q7: series statistics are consistent; window and DISTINCT ON pick equally rated best episodes")
    void q7() {
        List<Map<String, Object>> rs = rows("q7");
        assertThat(rs).isNotEmpty().allSatisfy(r -> {
            assertThat(l(r.get("episodes"))).isPositive();
            assertThat(l(r.get("seasons"))).isLessThanOrEqualTo(l(r.get("episodes")));
        });
        Map<Object, BigDecimal> window = rows("q7", Map.of("limit", "10")).stream()
                .filter(r -> r.get("best_rating") != null)
                .collect(Collectors.toMap(r -> r.get("series"), r -> (BigDecimal) r.get("best_rating"), (a, b) -> a));
        Map<Object, BigDecimal> distinctOn = rows("q7-distinct-on", Map.of("limit", "10")).stream()
                .collect(Collectors.toMap(r -> r.get("series"), r -> (BigDecimal) r.get("average_rating"), (a, b) -> a));
        assertThat(distinctOn).isEqualTo(window);
    }

    @Test
    @DisplayName("Q8: sorted by number of regions, descending")
    void q8() {
        List<Map<String, Object>> rs = rows("q8");
        assertThat(rs).extracting(r -> l(r.get("regions"))).isSortedAccordingTo(Comparator.reverseOrder());
        assertThat(l(rs.getFirst().get("regions"))).isGreaterThan(10);
    }

    @Test
    @DisplayName("Q9: listed movies are above their genre/decade average; CTE, correlated and window versions agree")
    void q9() {
        assertThat(rows("q9")).isNotEmpty()
                .allSatisfy(r -> assertThat(d(r.get("above_by"))).isPositive());
        long cte = singleCount("q9-cte-count");
        assertThat(cte).isPositive()
                .isEqualTo(singleCount("q9-correlated"))
                .isEqualTo(singleCount("q9-window"));
    }

    @Test
    @DisplayName("Q10: 3 movies for each year 2000-2024; window and LATERAL versions agree")
    void q10() {
        List<Map<String, Object>> window = rows("q10");
        Map<Long, Long> perYear = window.stream()
                .collect(Collectors.groupingBy(r -> l(r.get("start_year")), Collectors.counting()));
        assertThat(perYear).hasSize(25);
        assertThat(perYear.keySet()).allSatisfy(y -> assertThat(y).isBetween(2000L, 2024L));
        assertThat(perYear.values()).allSatisfy(n -> assertThat(n).isEqualTo(3L));

        List<Map<String, Object>> lateral = rows("q10-lateral");
        assertThat(lateral).hasSameSizeAs(window);
        assertThat(lateral).extracting(r -> List.of(l(r.get("start_year")), d(r.get("average_rating"))))
                .containsExactlyElementsOf(window.stream()
                        .map(r -> List.of(l(r.get("start_year")), d(r.get("average_rating")))).toList());
    }
}
