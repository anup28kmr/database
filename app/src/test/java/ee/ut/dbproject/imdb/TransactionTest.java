package ee.ut.dbproject.imdb;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

/** Transactions: atomicity (rollback on failure), savepoints, and row locking under concurrency. */
@SpringBootTest
class TransactionTest {

    private static final String ID = "tt99999920";

    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate tx;

    @AfterEach
    void cleanup() {
        jdbc.update("DELETE FROM title WHERE tconst = ?", ID);   // cascades to rating / genres
    }

    private long count(String table) {
        return jdbc.queryForObject("SELECT count(*) FROM " + table + " WHERE tconst = ?", Long.class, ID);
    }

    private void insertMovie() {
        jdbc.update("INSERT INTO title (tconst, title_type, primary_title, start_year) VALUES (?, 'movie', 'Tx Test', 2026)", ID);
        jdbc.update("INSERT INTO rating VALUES (?, 8.0, 1000)", ID);
    }

    @Test
    @DisplayName("Atomicity: a failing statement rolls back the whole transaction")
    void failureRollsBackEverything() {
        assertThatThrownBy(() -> tx.executeWithoutResult(status -> {
            jdbc.update("INSERT INTO title (tconst, title_type, primary_title) VALUES (?, 'movie', 'Half Inserted')", ID);
            jdbc.update("INSERT INTO rating VALUES (?, 11.0, 10)", ID);  // violates CHECK
        })).isInstanceOf(DataIntegrityViolationException.class);

        assertThat(count("title")).as("title must not survive the rollback").isZero();
    }

    @Test
    @DisplayName("Commit: title, rating and genres become visible together")
    void successfulTransactionCommits() {
        tx.executeWithoutResult(status -> {
            insertMovie();
            jdbc.update("INSERT INTO title_genre SELECT ?, genre_id FROM genre WHERE name = 'Drama'", ID);
        });
        assertThat(count("title")).isEqualTo(1);
        assertThat(count("rating")).isEqualTo(1);
        assertThat(count("title_genre")).isEqualTo(1);
    }

    @Test
    @DisplayName("Savepoint: roll back only the failed part of a transaction")
    void savepointKeepsEarlierWork() {
        tx.executeWithoutResult(status -> {
            insertMovie();
            Object savepoint = status.createSavepoint();
            try {
                jdbc.update("INSERT INTO title_genre VALUES (?, 32000)", ID);  // FK violation
            } catch (DataIntegrityViolationException expected) {
                status.rollbackToSavepoint(savepoint);
            }
            jdbc.update("UPDATE rating SET num_votes = num_votes + 1 WHERE tconst = ?", ID);
        });
        assertThat(jdbc.queryForObject("SELECT num_votes FROM rating WHERE tconst = ?", Integer.class, ID))
                .isEqualTo(1001);
        assertThat(count("title_genre")).isZero();
    }

    @Test
    @DisplayName("SELECT ... FOR UPDATE prevents lost updates between two concurrent voters")
    void rowLockPreventsLostUpdate() throws Exception {
        tx.executeWithoutResult(status -> insertMovie());

        String vote = """
                UPDATE rating
                SET    average_rating = ROUND((average_rating * num_votes + ?) / (num_votes + 1), 1),
                       num_votes      = num_votes + 1
                WHERE  tconst = ?
                """;
        CountDownLatch firstHasLock = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> first = pool.submit(() -> tx.executeWithoutResult(s -> {
                jdbc.queryForMap("SELECT * FROM rating WHERE tconst = ? FOR UPDATE", ID);
                firstHasLock.countDown();
                sleep(500);                       // hold the lock while the second voter waits
                jdbc.update(vote, 10, ID);
            }));
            Future<?> second = pool.submit(() -> {
                await(firstHasLock);
                tx.executeWithoutResult(s -> {
                    jdbc.queryForMap("SELECT * FROM rating WHERE tconst = ? FOR UPDATE", ID); // blocks
                    jdbc.update(vote, 1, ID);
                });
            });
            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
        }

        Map<String, Object> r = jdbc.queryForMap("SELECT average_rating, num_votes FROM rating WHERE tconst = ?", ID);
        assertThat(r.get("num_votes")).as("both votes counted").isEqualTo(1002);
        // (8.0*1000 + 10)/1001 = 8.0 ; (8.0*1001 + 1)/1002 = 8.0
        assertThat((BigDecimal) r.get("average_rating")).isEqualByComparingTo("8.0");
    }

    private static void sleep(long ms) {
        try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    private static void await(CountDownLatch latch) {
        try { latch.await(5, TimeUnit.SECONDS); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }
}
