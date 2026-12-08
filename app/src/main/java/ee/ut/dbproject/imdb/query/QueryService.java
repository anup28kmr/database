package ee.ut.dbproject.imdb.query;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;

import javax.sql.DataSource;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** Executes catalog queries with typed parameters, timing and EXPLAIN support. */
@Service
public class QueryService {

    private final QueryCatalog catalog;
    private final NamedParameterJdbcTemplate jdbc;

    public QueryService(QueryCatalog catalog, DataSource dataSource,
                        @Value("${imdb.query-timeout-seconds:120}") int timeoutSeconds,
                        @Value("${imdb.max-rows:500}") int maxRows) {
        this.catalog = catalog;
        JdbcTemplate template = new JdbcTemplate(dataSource);
        template.setQueryTimeout(timeoutSeconds);
        template.setMaxRows(maxRows);
        this.jdbc = new NamedParameterJdbcTemplate(template);
    }

    public record QueryResult(String id, Map<String, Object> parameters, List<String> columns,
                              List<Map<String, Object>> rows, long elapsedMillis) {}

    public QueryResult run(String id, Map<String, String> overrides) {
        QueryDefinition q = get(id);
        MapSqlParameterSource params = bind(q, overrides);
        long start = System.nanoTime();
        List<Map<String, Object>> rows = jdbc.queryForList(q.sql(), params);
        long elapsed = (System.nanoTime() - start) / 1_000_000;
        List<String> columns = rows.isEmpty() ? List.of() : new ArrayList<>(rows.getFirst().keySet());
        return new QueryResult(id, params.getValues(), columns, rows, elapsed);
    }

    /** Returns the PostgreSQL plan, one line per element. analyze=true actually executes the query. */
    public List<String> explain(String id, Map<String, String> overrides, boolean analyze) {
        QueryDefinition q = get(id);
        String prefix = analyze ? "EXPLAIN (ANALYZE, BUFFERS OFF) " : "EXPLAIN ";
        return jdbc.queryForList(prefix + q.sql(), bind(q, overrides), String.class);
    }

    private QueryDefinition get(String id) {
        return catalog.find(id).orElseThrow(() -> new NoSuchElementException("Unknown query: " + id));
    }

    private static MapSqlParameterSource bind(QueryDefinition q, Map<String, String> overrides) {
        Map<String, Object> values = new LinkedHashMap<>();
        for (QueryDefinition.Parameter p : q.parameters()) {
            String raw = overrides == null ? null : overrides.get(p.name());
            Object value = p.defaultValue();
            if (raw != null && !raw.isBlank()) {
                try {
                    value = switch (p.type()) {
                        case INT -> Integer.parseInt(raw.trim());
                        case DECIMAL -> Double.parseDouble(raw.trim());
                    };
                } catch (NumberFormatException e) {
                    throw new IllegalArgumentException("Parameter '" + p.name() + "' must be a number, got: " + raw);
                }
            }
            values.put(p.name(), value);
        }
        return new MapSqlParameterSource(values);
    }
}
