"""Relational schema derived from the ER diagram (docs/er_chen.png) and a check that the database
and every project query are in line with it.

  1. SCHEMA below is the ER -> relational mapping (one source of truth).
  2. The live database (docker container imdb-postgres) must have exactly these relations,
     attributes, primary keys, foreign keys and UNIQUE constraints.
  3. Every query in sql/04_queries.sql and in the app's QueryCatalog is planned with
     EXPLAIN (VERBOSE, FORMAT JSON). From the plan we collect every base-table column it reads
     and every equality between two columns. Each column must belong to SCHEMA, and each join
     between key columns must follow a PK/FK path, i.e. an ER relationship.
  4. Literal values compared with title_type / category must be allowed by the CHECK domains.

Writes docs/relational_schema.md and results/08_schema_check.txt. Exit code 1 on any violation.
Usage: python scripts/check_schema.py
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PSQL = ["docker", "exec", "-i", "imdb-postgres", "psql", "-U", "postgres", "-d", "imdb",
        "-At", "-v", "ON_ERROR_STOP=1", "-q"]

# ------------------------------------------------------------------ 1. ER -> relational mapping
# cols: (name, type, note); pk: list; fk: {col: "table.col"}; unique: list
SCHEMA = {
    "title": dict(
        er="Entity TITLE",
        rule="Strong entity -> own relation; key attribute tconst becomes the primary key.",
        cols=[("tconst", "varchar(12)", ""), ("title_type", "varchar(20)", "NOT NULL, CHECK in 11 types"),
              ("primary_title", "text", "NOT NULL"), ("original_title", "text", ""),
              ("is_adult", "boolean", "NOT NULL"), ("start_year", "smallint", "1870..2100"),
              ("end_year", "smallint", "1870..2100, >= start_year"), ("runtime_minutes", "integer", "> 0")],
        pk=["tconst"], fk={}, unique=[]),
    "rating": dict(
        er="Weak entity RATING, identifying relationship has_rating (1:1)",
        rule="1:1 weak entity -> relation whose key is the owner's key, which is also the FK.",
        cols=[("tconst", "varchar(12)", ""), ("average_rating", "numeric(3,1)", "NOT NULL, 1.0..10.0"),
              ("num_votes", "integer", "NOT NULL, >= 0")],
        pk=["tconst"], fk={"tconst": "title.tconst"}, unique=[]),
    "genre": dict(
        er="Entity GENRE",
        rule="Strong entity -> own relation; surrogate key genre_id, name is a candidate key.",
        cols=[("genre_id", "smallint", "identity"), ("name", "varchar(30)", "NOT NULL")],
        pk=["genre_id"], fk={}, unique=["name"]),
    "title_genre": dict(
        er="Relationship classified_as (TITLE N : M GENRE)",
        rule="M:N relationship -> own relation; key = keys of both participants.",
        cols=[("tconst", "varchar(12)", ""), ("genre_id", "smallint", "")],
        pk=["tconst", "genre_id"], fk={"tconst": "title.tconst", "genre_id": "genre.genre_id"}, unique=[]),
    "person": dict(
        er="Entity PERSON",
        rule="Strong entity -> own relation; key attribute nconst becomes the primary key.",
        cols=[("nconst", "varchar(12)", ""), ("primary_name", "text", "NOT NULL"),
              ("birth_year", "smallint", "> 0"), ("death_year", "smallint", "> 0, >= birth_year")],
        pk=["nconst"], fk={}, unique=[]),
    "title_director": dict(
        er="Relationship directs (PERSON M : N TITLE)",
        rule="M:N relationship -> own relation; key = keys of both participants.",
        cols=[("tconst", "varchar(12)", ""), ("nconst", "varchar(12)", "")],
        pk=["tconst", "nconst"], fk={"tconst": "title.tconst", "nconst": "person.nconst"}, unique=[]),
    "title_principal": dict(
        er="Relationship works_on (PERSON M : N TITLE) with attributes",
        rule="M:N relationship -> own relation with its attributes. Key (tconst, ordering): "
             "the same person can appear twice on a title in different roles.",
        cols=[("tconst", "varchar(12)", ""), ("ordering", "smallint", "> 0"),
              ("nconst", "varchar(12)", "NOT NULL"), ("category", "varchar(30)", "NOT NULL, CHECK in 13 roles"),
              ("job", "text", ""), ("characters", "text", "")],
        pk=["tconst", "ordering"], fk={"tconst": "title.tconst", "nconst": "person.nconst"}, unique=[]),
    "episode": dict(
        er="Recursive relationship episode_of (series TITLE 1 : N episode TITLE)",
        rule="1:N relationship with attributes -> own relation keyed by the N side (episode); "
             "the 1 side (series) becomes a second FK to the same relation.",
        cols=[("tconst", "varchar(12)", "the episode"), ("parent_tconst", "varchar(12)", "NOT NULL, the series, <> tconst"),
              ("season_number", "smallint", ">= 0"), ("episode_number", "integer", ">= 0")],
        pk=["tconst"], fk={"tconst": "title.tconst", "parent_tconst": "title.tconst"}, unique=[]),
    "title_aka": dict(
        er="Weak entity TITLE_AKA, identifying relationship known_as (1:N)",
        rule="Weak entity -> relation; key = owner's key + partial key ordering.",
        cols=[("tconst", "varchar(12)", ""), ("ordering", "smallint", "partial key, > 0"),
              ("aka_title", "text", "NOT NULL"), ("region", "varchar(10)", ""), ("language", "varchar(10)", ""),
              ("is_original_title", "boolean", "NOT NULL")],
        pk=["tconst", "ordering"], fk={"tconst": "title.tconst"}, unique=[]),
}
# the ER relationship each relation stands for (entity relations stand for no relationship)
RELATIONSHIP_OF = {"rating": "has_rating", "title_genre": "classified_as", "title_director": "directs",
                   "title_principal": "works_on", "episode": "episode_of", "title_aka": "known_as"}
DOMAINS = {
    "title_type": {"movie", "short", "tvSeries", "tvEpisode", "tvMovie", "tvMiniSeries", "tvSpecial",
                   "tvShort", "video", "videoGame", "tvPilot"},
    "category": {"actor", "actress", "self", "director", "writer", "producer", "composer", "cinematographer",
                 "editor", "production_designer", "casting_director", "archive_footage", "archive_sound"},
}


def psql(sql):
    r = subprocess.run(PSQL, input=sql, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout


def root(rel, col):
    """Follow FKs to the entity key this column ultimately identifies (None for non-key columns)."""
    seen = set()
    while (rel, col) not in seen:
        seen.add((rel, col))
        target = SCHEMA[rel]["fk"].get(col)
        if target:
            rel, col = target.split(".")
        elif col in SCHEMA[rel]["pk"] and len(SCHEMA[rel]["pk"]) == 1:
            return f"{rel}.{col}"
        else:
            return None
    return None


# ------------------------------------------------------------------ 2. database vs mapping
def check_database(out):
    rows = json.loads(psql("""
    SELECT json_build_object(
      'cols', (SELECT json_object_agg(table_name, cols) FROM (
                 SELECT table_name, json_agg(column_name ORDER BY ordinal_position) cols
                 FROM information_schema.columns WHERE table_schema='public' GROUP BY table_name) c),
      'cons', (SELECT json_agg(json_build_object('t', conrelid::regclass::text, 'type', contype,
                 'cols', (SELECT json_agg(a.attname ORDER BY k.ord) FROM unnest(conkey) WITH ORDINALITY k(n, ord)
                          JOIN pg_attribute a ON a.attrelid=conrelid AND a.attnum=k.n),
                 'ref', CASE WHEN contype='f' THEN confrelid::regclass::text || '.' ||
                          (SELECT a.attname FROM pg_attribute a WHERE a.attrelid=confrelid AND a.attnum=confkey[1]) END))
               FROM pg_constraint WHERE connamespace='public'::regnamespace AND contype IN ('p','f','u')));
    """))
    errs = []
    db_tables = set(rows["cols"])
    for extra in sorted(db_tables - set(SCHEMA)):
        errs.append(f"table {extra} exists in the database but not in the ER mapping")
    for t, spec in SCHEMA.items():
        want = [c[0] for c in spec["cols"]]
        have = rows["cols"].get(t)
        if have is None:
            errs.append(f"table {t} missing in the database"); continue
        if have != want:
            errs.append(f"{t}: columns {have} != mapping {want}")
        cons = [c for c in rows["cons"] if c["t"] == t]
        pk = next((c["cols"] for c in cons if c["type"] == "p"), None)
        if pk != spec["pk"]:
            errs.append(f"{t}: primary key {pk} != {spec['pk']}")
        fks = {c["cols"][0]: c["ref"] for c in cons if c["type"] == "f"}
        if fks != spec["fk"]:
            errs.append(f"{t}: foreign keys {fks} != {spec['fk']}")
        uq = sorted(c["cols"][0] for c in cons if c["type"] == "u")
        if uq != sorted(spec["unique"]):
            errs.append(f"{t}: unique {uq} != {spec['unique']}")
    out.append("1. DATABASE vs ER-DERIVED SCHEMA")
    out.append(f"   {len(SCHEMA)} relations, {sum(len(s['cols']) for s in SCHEMA.values())} attributes, "
               f"{sum(len(s['fk']) for s in SCHEMA.values())} foreign keys checked")
    out += [f"   FAIL {e}" for e in errs] or ["   OK  columns, primary keys, foreign keys and UNIQUE match exactly"]
    return errs


# ------------------------------------------------------------------ 3. queries
def load_queries():
    qs = []
    text = (ROOT / "sql" / "04_queries.sql").read_text(encoding="utf-8")
    label, buf = None, []
    for line in text.splitlines() + ["\\echo 'END'"]:
        if line.startswith("\\echo"):
            sql = "\n".join(buf).strip().rstrip(";")
            if label and sql:
                qs.append(("sql/04_queries.sql", label, sql))
            label = re.sub(r"^\\echo '[-=]+ ?|[-=]+ ?'$", "", line).strip()
            m = re.match(r"(B\d|Q\d+(?: version [A-C])?)", label)
            label = m.group(1) + (" version A" if m and m.group(1).startswith("Q") and "version" not in m.group(1) else "") if m else label
            buf = []
        elif not line.startswith("\\") and not line.lstrip().startswith("--"):
            buf.append(re.sub(r"--.*$", "", line))
    java = (ROOT / "app/src/main/java/ee/ut/dbproject/imdb/query/QueryCatalog.java").read_text(encoding="utf-8")
    for chunk in java.split('add(new QueryDefinition("')[1:]:
        key = chunk.split('"', 1)[0]
        m = (re.search(r'"""\n(.*?)"""', chunk, re.S)
             or re.search(r'"((?:SELECT|WITH)\b[^"]*)"', chunk))  # text block or one-line string
        sql, rest = m.group(1), chunk[m.end():]
        params = dict(re.findall(r'(?:int|dec)Param\("(\w+)", "[^"]*", ([\d.]+)\)', rest))
        sql = re.sub(r"(?<!:):(\w+)\b", lambda p: params[p.group(1)], sql)
        qs.append(("app QueryCatalog", key, sql.strip()))
    return qs


COND_KEYS = ("Hash Cond", "Merge Cond", "Join Filter", "Index Cond", "Recheck Cond", "Filter")
EQ = re.compile(r"(?<![\w.])(?:(\w+)\.)?(\w+) = (?:(\w+)\.)?(\w+)(?![\w.(])")
COL = re.compile(r"\b(\w+)\.(\w+)\b")


def analyse(plan):
    """Return (base columns read, column equalities) resolved to base relations where possible."""
    alias = {}      # alias -> base relation
    derived = {}    # alias -> plan node producing it (subquery / CTE)
    ctes = {}
    nodes = []

    def walk(n):
        nodes.append(n)
        if n.get("Subplan Name", "").startswith("CTE "):
            ctes[n["Subplan Name"][4:]] = n
        if "Relation Name" in n:
            alias[n["Alias"]] = n["Relation Name"]
        for c in n.get("Plans", []):
            walk(c)
    walk(plan)
    for n in nodes:
        if n["Node Type"] == "Subquery Scan":
            derived[n["Alias"]] = n["Plans"][0]
        elif n["Node Type"] == "CTE Scan":
            derived[n["Alias"]] = ctes.get(n["CTE Name"])

    def resolve(a, col, depth=0):
        if a in alias:
            return (alias[a], col)
        src = derived.get(a)
        if src is None or depth > 5:
            return None
        hits = {m for e in src.get("Output", []) for m in COL.findall(e) if m[1] == col}
        return resolve(*hits.pop(), depth + 1) if len(hits) == 1 else None

    single = next(iter(alias.values())) if len(alias) == 1 else None
    names = {c[0] for c in SCHEMA[single]["cols"]} if single in SCHEMA else set()

    def norm(e):
        cast = r"::(?:character varying|double precision|\w+)(?:\[\])?"
        e = re.sub(r"\(((?:\w+\.)?\w+)\)" + cast, r"\1", e)   # (t.tconst)::text -> t.tconst
        return re.sub(cast, "", e)

    def bare(e):  # a single-relation plan prints its columns without the alias prefix
        e = re.sub(r"'[^']*'", "", e)
        return {(single, w) for w in re.findall(r"(?<![\w.])(\w+)(?![\w.(])", e) if w in names}

    cols, eqs = set(), set()
    for n in nodes:
        own = n.get("Alias")
        for e in map(norm, n.get("Output", [])):
            cols |= bare(e)
            for a, c in COL.findall(e):
                if a in alias:
                    cols.add((alias[a], c))
        for k in COND_KEYS:
            if k not in n:
                continue
            cond = norm(n[k])
            cols |= bare(cond)
            for a, c in COL.findall(cond):
                if a in alias:
                    cols.add((alias[a], c))
            for a1, c1, a2, c2 in EQ.findall(cond):
                if not a1 and not a2:
                    continue
                a1, a2 = a1 or own, a2 or own
                eqs.add((resolve(a1, c1) or ("?" + a1, c1), resolve(a2, c2) or ("?" + a2, c2)))
    return cols, eqs


def check_queries(out):
    errs, report = [], []
    out.append("")
    out.append("2. QUERIES vs ER-DERIVED SCHEMA")
    for src, label, sql in load_queries():
        q_errs = []
        try:
            plan = json.loads(psql(f"EXPLAIN (VERBOSE, FORMAT JSON) {sql};"))[0]["Plan"]
        except Exception as e:  # noqa: BLE001
            q_errs.append(f"does not plan: {e}")
            plan = None
        rels, joins = set(), []
        if plan:
            cols, eqs = analyse(plan)
            for rel, c in sorted(cols):
                rels.add(rel)
                if c not in [x[0] for x in SCHEMA.get(rel, {"cols": []})["cols"]]:
                    q_errs.append(f"column {rel}.{c} is not in the schema")
            for l, r in sorted(eqs):
                if l[0].startswith("?") or r[0].startswith("?"):
                    continue  # derived value (e.g. computed decade, generate_series) - not a key join
                rl, rr = root(*l), root(*r)
                if rl is None and rr is None:
                    continue  # comparison of two non-key attributes (e.g. start_year/10), not a join path
                if rl != rr:
                    q_errs.append(f"join {l[0]}.{l[1]} = {r[0]}.{r[1]} follows no PK/FK path")
                    continue
                joins.append(f"{l[0]}.{l[1]} = {r[0]}.{r[1]}")
        for col, allowed in DOMAINS.items():
            for lits in re.findall(col + r"\s*(?:=\s*('[^']*')|IN\s*\(([^)]*)\))", sql):
                for v in re.findall(r"'([^']*)'", "".join(lits)):
                    if v not in allowed:
                        q_errs.append(f"{col} = '{v}' is outside the CHECK domain")
        status = "OK  " if not q_errs else "FAIL"
        out.append(f"   {status} [{src}] {label}: relations {', '.join(sorted(rels))}")
        for j in sorted(set(joins)):
            out.append(f"          join {j}")
        out += [f"          !! {e}" for e in q_errs]
        errs += [f"{src} {label}: {e}" for e in q_errs]
        report.append((src, label, sorted(rels), sorted({RELATIONSHIP_OF[r] for r in rels if r in RELATIONSHIP_OF}),
                       not q_errs, len(set(joins))))
    return errs, report


# ------------------------------------------------------------------ 4. outputs
def write_markdown(report, db_ok):
    L = ["# Relational Schema (derived from the ER diagram)", "",
         "Generated by `scripts/check_schema.py` from the ER model in `docs/er_chen.png`. "
         "Primary keys are **bold**, foreign keys are marked with *(FK → table.column)*.", "",
         "## Relations", ""]
    for t, s in SCHEMA.items():
        attrs = []
        for c, _, _ in s["cols"]:
            a = f"**{c}**" if c in s["pk"] else c
            if c in s["fk"]:
                a += f" *(FK → {s['fk'][c]})*"
            attrs.append(a)
        L.append(f"- **{t.upper()}**({', '.join(attrs)})")
    L += ["", "## How each ER construct was mapped", "",
          "| Relation | From the ER diagram | Mapping rule |", "|---|---|---|"]
    L += [f"| {t} | {s['er']} | {s['rule']} |" for t, s in SCHEMA.items()]
    L += ["", "## Attributes and constraints", ""]
    for t, s in SCHEMA.items():
        L += [f"### {t}", "", "| Attribute | Type | Key | Constraint |", "|---|---|---|---|"]
        for c, ty, note in s["cols"]:
            key = " ".join(filter(None, ["PK" if c in s["pk"] else "", f"FK → {s['fk'][c]}" if c in s["fk"] else "",
                                         "UNIQUE" if c in s["unique"] else ""]))
            L.append(f"| {c} | {ty} | {key} | {note} |")
        L.append("")
    L += ["## Verification of the queries", "",
          f"Database matches this schema exactly: **{'yes' if db_ok else 'NO'}** "
          "(columns, primary keys, foreign keys, UNIQUE).", "",
          "Every query was planned with `EXPLAIN (VERBOSE)`. All columns it reads belong to the relations "
          "above, every join between key columns follows a PK/FK path (i.e. an ER relationship), and "
          "every `title_type` / `category` literal is inside its CHECK domain. Full log: "
          "`results/08_schema_check.txt`.", "",
          "| Source | Query | Relations used | ER relationships used | In line |", "|---|---|---|---|---|"]
    for src, label, rels, via, ok, _ in report:
        L.append(f"| {src} | {label} | {', '.join(rels)} | {', '.join(via) or '—'} | {'✓' if ok else '✗'} |")
    (ROOT / "docs" / "relational_schema.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    out = []
    db_errs = check_database(out)
    q_errs, report = check_queries(out)
    total = len(report)
    out += ["", f"SUMMARY: database {'OK' if not db_errs else 'FAIL'}; "
                f"{sum(r[4] for r in report)}/{total} queries in line with the ER model"]
    text = "\n".join(out)
    (ROOT / "results" / "08_schema_check.txt").write_text(text + "\n", encoding="utf-8")
    write_markdown(report, not db_errs)
    (ROOT / "results" / "08_schema_check.json").write_text(json.dumps({
        "database_ok": not db_errs,
        "relations": len(SCHEMA), "attributes": sum(len(s["cols"]) for s in SCHEMA.values()),
        "foreign_keys": sum(len(s["fk"]) for s in SCHEMA.values()),
        "queries": [dict(source=s, query=l, relations=r, relationships=v, ok=ok, joins=j)
                    for s, l, r, v, ok, j in report],
    }, indent=1), encoding="utf-8")
    print(text)
    sys.exit(1 if db_errs or q_errs else 0)


if __name__ == "__main__":
    main()
