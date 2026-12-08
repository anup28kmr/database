"""Reads the CREATE TABLE statements of sql/01_schema.sql, so the ER diagrams (er_chen.py,
er_crowsfoot.py) are drawn from the schema itself."""
import pathlib
import re

SCHEMA_SQL = pathlib.Path(__file__).resolve().parent.parent / "sql" / "01_schema.sql"
TYPES = r"varchar|text|boolean|smallint|integer|numeric|bigint|date|timestamp|char"


def read_schema(path=SCHEMA_SQL):
    """{table: [column dict]} in column order. A column dict has name, pk, nullable, unique and
    ref ("table.column" it references, or None)."""
    sql = re.sub(r"--[^\n]*", "", pathlib.Path(path).read_text(encoding="utf-8"))
    tables = {}
    for name, body in re.findall(r"CREATE TABLE (\w+) \((.*?)\n\);", sql, re.S):
        defs, pk, unique = [], [], []           # defs: [column, its full definition text]
        for line in body.splitlines():
            m = re.match(rf"\s{{4}}(\w+)\s+(?:{TYPES})\b", line)
            if m:
                defs.append([m.group(1), line])
            elif re.match(r"\s{4}(CONSTRAINT|PRIMARY KEY|UNIQUE|FOREIGN KEY)\b", line):
                defs.append([None, line])       # a table constraint ends the column before it
                for kw, target in (("PRIMARY KEY", pk), ("UNIQUE", unique)):
                    t = re.match(rf"\s{{4}}{kw} \(([^)]*)\)", line)
                    if t:
                        target.extend(c.strip() for c in t.group(1).split(","))
            elif defs:
                defs[-1][1] += " " + line       # continuation of the previous definition
        cols = []
        for col, text in defs:
            if col is None:
                continue
            ref = re.search(r"REFERENCES (\w+)\s*\((\w+)\)", text)
            cols.append(dict(name=col, pk="PRIMARY KEY" in text, nullable="NOT NULL" not in text,
                             unique=bool(re.search(r"\bUNIQUE\b", text)),
                             ref=f"{ref.group(1)}.{ref.group(2)}" if ref else None))
        for c in cols:
            c["pk"] = c["pk"] or c["name"] in pk
            c["unique"] = c["unique"] or c["name"] in unique
            c["nullable"] = c["nullable"] and not c["pk"]
        tables[name] = cols
    return tables
