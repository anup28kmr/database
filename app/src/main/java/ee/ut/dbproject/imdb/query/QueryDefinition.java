package ee.ut.dbproject.imdb.query;

import java.util.List;

/**
 * One runnable query of the project.
 *
 * @param id         short id used in URLs, e.g. "q1" or "q5-except"
 * @param group      "Basic" (single table, no joins) or "Q1".."Q10"
 * @param question   the natural-language question
 * @param variant    which implementation this is (e.g. "NOT EXISTS", "EXCEPT")
 * @param algebra    relational algebra expression
 * @param sql        SQL with named parameters (:name)
 * @param parameters parameters the user can change, with defaults
 */
public record QueryDefinition(
        String id,
        String group,
        String question,
        String variant,
        String algebra,
        String sql,
        List<Parameter> parameters) {

    public record Parameter(String name, String label, Type type, Object defaultValue) {
        public enum Type { INT, DECIMAL }
    }

    public static Parameter intParam(String name, String label, int def) {
        return new Parameter(name, label, Parameter.Type.INT, def);
    }

    public static Parameter decParam(String name, String label, double def) {
        return new Parameter(name, label, Parameter.Type.DECIMAL, def);
    }
}
