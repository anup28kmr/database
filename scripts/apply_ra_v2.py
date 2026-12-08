"""One-off migration to the Lecture 7 notation (v2): rewrites the RA comments in
sql/04_queries.sql and the algebra strings in the app's QueryCatalog from scripts/ra_v2.py."""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ra_v2 import NOTATION, RA, plain  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- SQL comments
sql_path = ROOT / "sql" / "04_queries.sql"
lines = sql_path.read_text(encoding="utf-8").splitlines()

# header notation (lines 3-5 in v1)
start = next(i for i, l in enumerate(lines) if l.startswith("-- Relational algebra (RA) is given"))
end = next(i for i, l in enumerate(lines) if l.startswith("--           ∪ ∩ −"))
lines[start:end + 1] = ["-- Relational algebra (RA) is given in comments above each query.",
                        "-- " + NOTATION[:95], "--   " + NOTATION[95:190], "--   " + NOTATION[190:]]

# each query's RA block: the comment lines from '-- RA' up to the next non-comment line,
# assigned to the next \echo label that names a query key.
KEY_OF = [(r"^\\echo '--- B(\d)", lambda m: f"b{m.group(1)}"),
          (r"^\\echo '=== Q(\d+):", lambda m: f"q{m.group(1)}")]


def key_after(idx):
    for j in range(idx, -1, -1):
        for pat, fn in KEY_OF:
            m = re.match(pat, lines[j])
            if m:
                return fn(m)
    return None


out, i = [], 0
while i < len(lines):
    line = lines[i]
    if line.startswith("-- RA"):
        j = i
        while j < len(lines) and lines[j].startswith("--") and not lines[j].startswith("-- Version"):
            j += 1
        key = key_after(i)
        if key in RA:
            out.append("-- RA (Lecture 7 notation):")
            out.extend("--   " + part for part in RA[key])
        else:
            out.extend(lines[i:j])
        i = j
        continue
    out.append(line)
    i += 1
sql_path.write_text("\n".join(out) + "\n", encoding="utf-8")
print("updated", sql_path)

# ---------------------------------------------------------------- app catalog
java_path = ROOT / "app" / "src" / "main" / "java" / "ee" / "ut" / "dbproject" / "imdb" / "query" / "QueryCatalog.java"
src = java_path.read_text(encoding="utf-8")


def jstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def set_algebra(qid, text):
    """Replace the 5th argument (algebra) of add(new QueryDefinition("qid", ...))."""
    global src
    pat = re.compile(r'(new QueryDefinition\("' + re.escape(qid) + r'", "[^"]*", [^,]+, "[^"]*",\s*)("(?:[^"\\]|\\.)*"|q\d+Algebra)')
    new, n = pat.subn(lambda m: m.group(1) + jstr(text), src, count=1)
    if n != 1:
        raise SystemExit(f"no algebra for {qid}")
    src = new


for qid, key in [("b1", "b1"), ("b2", "b2"), ("b3", "b3"), ("b4", "b4"), ("b5", "b5"), ("q1", "q1"),
                 ("q2", "q2"), ("q3", "q3"), ("q4", "q4"), ("q7", "q7"), ("q7-distinct-on", "q7"), ("q8", "q8")]:
    set_algebra(qid, plain(key))
for var, key in [("q5Algebra", "q5"), ("q6Algebra", "q6"), ("q9Algebra", "q9"), ("q10Algebra", "q10")]:
    src, n = re.subn(r'(String ' + var + r' = )"(?:[^"\\]|\\.)*";', lambda m: m.group(1) + jstr(plain(key)) + ";", src)
    if n != 1:
        raise SystemExit(f"no {var}")
src = src.replace('"projection + δ"', '"projection (π removes duplicates)"')
java_path.write_text(src, encoding="utf-8")
print("updated", java_path)
