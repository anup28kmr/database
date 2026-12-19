package ee.ut.dbproject.imdb;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

/** REST API behaviour: listing, running with parameters, EXPLAIN and error handling. */
@SpringBootTest
@AutoConfigureMockMvc
class QueryControllerTest {

    @Autowired MockMvc mvc;

    @Test
    void listsAllQueries() throws Exception {
        mvc.perform(get("/api/queries"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].id").value("b1"))
                .andExpect(jsonPath("$[?(@.id == 'q10')]").exists());
    }

    @Test
    void runsQueryWithParameter() throws Exception {
        mvc.perform(get("/api/queries/q10").param("fromYear", "2010").param("toYear", "2010"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.parameters.fromYear").value(2010))
                .andExpect(jsonPath("$.rows.length()").value(3))
                .andExpect(jsonPath("$.rows[0].start_year").value(2010));
    }

    @Test
    void explainReturnsPlan() throws Exception {
        mvc.perform(get("/api/queries/q1/explain").param("analyze", "true"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.plan[0]").isString());
    }

    @Test
    void unknownQueryIs404() throws Exception {
        mvc.perform(get("/api/queries/nope")).andExpect(status().isNotFound());
    }

    @Test
    void nonNumericParameterIs400() throws Exception {
        mvc.perform(get("/api/queries/q1").param("year", "abc"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").exists());
    }
}
