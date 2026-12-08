package ee.ut.dbproject.imdb.web;

import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;

import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import ee.ut.dbproject.imdb.query.QueryCatalog;
import ee.ut.dbproject.imdb.query.QueryDefinition;
import ee.ut.dbproject.imdb.query.QueryService;

/**
 * REST API:
 *   GET /api/queries                         list of all queries
 *   GET /api/queries/{id}?param=value        run a query
 *   GET /api/queries/{id}/explain?analyze=1  query plan
 */
@RestController
@RequestMapping("/api/queries")
public class QueryController {

    private final QueryCatalog catalog;
    private final QueryService service;

    public QueryController(QueryCatalog catalog, QueryService service) {
        this.catalog = catalog;
        this.service = service;
    }

    @GetMapping
    public List<QueryDefinition> list() {
        return catalog.all();
    }

    @GetMapping("/{id}")
    public QueryService.QueryResult run(@PathVariable String id, @RequestParam Map<String, String> params) {
        return service.run(id, params);
    }

    @GetMapping("/{id}/explain")
    public Map<String, Object> explain(@PathVariable String id,
                                       @RequestParam(defaultValue = "false") boolean analyze,
                                       @RequestParam Map<String, String> params) {
        return Map.of("id", id, "analyze", analyze, "plan", service.explain(id, params, analyze));
    }

    @ExceptionHandler(NoSuchElementException.class)
    public ResponseEntity<Map<String, String>> notFound(NoSuchElementException e) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<Map<String, String>> badRequest(IllegalArgumentException e) {
        return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<Map<String, String>> dbError(DataAccessException e) {
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(Map.of("error", e.getMostSpecificCause().getMessage()));
    }
}
