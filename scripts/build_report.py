"""Build the project report (docs/report.docx) from the project files.

SQL comes from sql/04_queries.sql, result excerpts from results/*.txt, plan figures and
timings from docs/plans/ (scripts/plan_figures.py). Export to PDF with scripts/docx_to_pdf.ps1.
"""
import json
import pathlib
import re
import sys

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ra_v2 import RA  # noqa: E402  (Lecture 7 notation, v2)
from check_schema import SCHEMA  # noqa: E402  (ER -> relational mapping)

VERSION = "Version 3 · 8 December 2026 · ER diagrams, relational schema and its verification"
PLANS = json.loads((DOCS / "plans" / "plans.json").read_text(encoding="utf-8"))
BODY_FONT, CODE_FONT = "Cambria", "Consolas"
GREY = RGBColor(0x55, 0x5D, 0x6B)


# =====================================================================
# Sources
# =====================================================================
def sql_blocks():
    text = (ROOT / "sql" / "04_queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^\\echo '(.*)'\s*$", text, flags=re.M)
    out = {}
    for label, body in zip(parts[1::2], parts[2::2]):
        sql = "\n".join(l.rstrip() for l in body.splitlines()
                        if l.strip() and not l.strip().startswith("--")).strip()
        sql = sql.split(";")[0].strip() + ";"
        out[label] = sql
    return out


SQL = sql_blocks()


def sql_for(prefix):
    for label, sql in SQL.items():
        if label.startswith(prefix):
            return sql
    raise KeyError(prefix)


def result_rows(prefix, n=5, maxlen=46):
    """First n rows of a psql result block in results/04_queries.txt -> (header, rows)."""
    lines = (ROOT / "results" / "04_queries.txt").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith(prefix))
    header = [c.strip() for c in lines[start + 1].split("|")]
    rows = []
    for l in lines[start + 3:]:
        if not l.strip() or l.startswith("(") or l.startswith("---") or l.startswith("==="):
            break
        cells = [c.strip() for c in l.split("|")]
        # psql prints text[] as {"a b",c}: show it as  a b | c
        cells = [" | ".join(x.strip('"') for x in re.findall(r'"[^"]*"|[^,]+', c[1:-1]))
                 if c.startswith("{") and c.endswith("}") else c for c in cells]
        rows.append([c if len(c) <= maxlen else c[:maxlen - 1] + "…" for c in cells])
        if len(rows) == n:
            break
    return header, rows


def ms(key):
    v = PLANS[key]["execution_ms"]
    return f"{v / 1000:.1f} s" if v >= 1000 else f"{v:.0f} ms" if v >= 10 else f"{v:.1f} ms"


# =====================================================================
# Document helpers
# =====================================================================
doc = Document()


def setup():
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin = sec.right_margin = Cm(2.3)
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = BODY_FONT, Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    st.paragraph_format.space_after = Pt(5)
    st.paragraph_format.line_spacing = 1.12
    for lvl, size in ((1, 15), (2, 12), (3, 11)):
        h = doc.styles[f"Heading {lvl}"]
        h.font.name, h.font.size, h.font.bold = BODY_FONT, Pt(size), True
        h.font.color.rgb = RGBColor(0x11, 0x11, 0x11)
        rf = h.element.rPr.rFonts
        for a in ("w:ascii", "w:hAnsi", "w:cs"):
            rf.set(qn(a), BODY_FONT)
        h.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
        h.paragraph_format.space_after = Pt(5)
        h.paragraph_format.keep_with_next = True
    # running header / footer like the example report
    hdr = sec.header.paragraphs[0]
    hdr.text = "IMDb Movie Database — Project for Databases\t\tFall 2026"
    hdr.paragraph_format.tab_stops.add_tab_stop(Cm(16.4), alignment=2)
    for r in hdr.runs:
        r.font.size, r.font.italic, r.font.color.rgb = Pt(8.5), True, GREY
    ftr = sec.footer.paragraphs[0]
    ftr.paragraph_format.tab_stops.add_tab_stop(Cm(16.4), alignment=2)
    run = ftr.add_run("Anup & Dabo · University of Tartu\t\t")
    run.font.size, run.font.color.rgb = Pt(8.5), GREY
    add_field(ftr, "PAGE")
    sec.different_first_page_header_footer = True


def add_field(paragraph, code):
    run = paragraph.add_run()
    run.font.size, run.font.color.rgb = Pt(8.5), GREY
    for tag, text in (("begin", None), (None, code), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


def shade(paragraph, fill="F2F4F7"):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def para(text="", *, bold_lead=None, italic=False, size=None, align=None, after=None, color=None):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead + " ")
        r.bold = True
        if size:
            r.font.size = Pt(size)
    add_rich(p, text, italic=italic, size=size, color=color)
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def add_rich(p, text, italic=False, size=None, color=None):
    """**bold**, ++underline++, `code` and RA subscripts _{…} as inline markup."""
    for tok in re.split(r"(\*\*[^*]+\*\*|\+\+[^+]+\+\+|`[^`]+`|_\{[^{}]*\})", text):
        if not tok:
            continue
        if tok.startswith("_{"):
            r = p.add_run(tok[2:-1]); r.font.subscript = True
        elif tok.startswith("**"):
            r = p.add_run(tok[2:-2]); r.bold = True
        elif tok.startswith("++"):
            r = p.add_run(tok[2:-2]); r.underline = True
        elif tok.startswith("`"):
            r = p.add_run(tok[1:-1]); r.font.name = CODE_FONT; r.font.size = Pt(9)
        else:
            r = p.add_run(tok)
        if italic:
            r.italic = True
        if size and not tok.startswith("`"):
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color


def bullets(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(2)
        add_rich(p, it)


def code(text, size=8.3):
    lines = text.strip("\n").split("\n")
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(0) if i < len(lines) - 1 else Pt(6)
        pf.space_before = Pt(4) if i == 0 else Pt(0)
        pf.line_spacing = 1.0
        pf.left_indent = Cm(0.3)
        pf.keep_with_next = i < len(lines) - 1
        r = p.add_run(line if line else " ")
        r.font.name, r.font.size = CODE_FONT, Pt(size)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), CODE_FONT)
        shade(p)


def ra_runs(p, text):
    """Write RA text; `_{…}` becomes a subscript (Lecture 7 style, e.g. σ_{cid='DB101'})."""
    for tok in re.split(r"(_\{[^{}]*\})", text):
        if not tok:
            continue
        sub = tok.startswith("_{")
        r = p.add_run(tok[2:-1] if sub else tok)
        r.font.name, r.font.size = "Cambria Math", Pt(10.5)
        r._element.rPr.rFonts.set(qn("w:hAnsi"), "Cambria Math")
        r.font.subscript = sub


def ra(lines, label="Relational algebra:"):
    """One RA expression, or a list of steps (shown one per line, as in Lecture 7)."""
    if isinstance(lines, str):
        lines = [lines]
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.3)
    r = p.add_run(label)
    r.bold, r.font.size = True, Pt(10)
    for i, line in enumerate(lines):
        if i == 0 and len(lines) == 1:
            p.add_run(" ")
        else:
            p.add_run().add_break()
            p.add_run("    ")
        ra_runs(p, line)
    return p


FIG = [0]
TAB = [0]


def figure(path, caption, width_cm=15.5):
    FIG[0] += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(f"Figure {FIG[0]}: ")
    r.bold, r.font.size = True, Pt(9)
    add_rich(c, caption, size=9)
    c.paragraph_format.space_after = Pt(10)
    return FIG[0]


def set_cell_bg(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def table(header, rows, widths=None, caption=None, size=8.8, mono_cols=()):
    if caption:
        TAB[0] += 1
        c = doc.add_paragraph()
        r = c.add_run(f"Table {TAB[0]}: ")
        r.bold, r.font.size = True, Pt(9)
        add_rich(c, caption, size=9)
        c.paragraph_format.keep_with_next = True
        c.paragraph_format.space_after = Pt(3)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold, run.font.size = True, Pt(size)
        set_cell_bg(cell, "E4E8EF")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            add_rich(p, str(v), size=size)
            if i in mono_cols:
                for r in p.runs:
                    r.font.name = CODE_FONT
            if re.fullmatch(r"[\d.,]+( ms| s| MB| kB|×)?", str(v)):
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(1)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def result_table(prefix, caption, n=5, widths=None):
    header, rows = result_rows(prefix, n)
    table(header, rows, widths=widths, caption=caption, size=8.3)


def owner(name):
    p = doc.add_paragraph()
    r = p.add_run(f"Owner: {name}")
    r.italic, r.font.size, r.font.color.rgb = True, Pt(9), GREY
    p.paragraph_format.space_after = Pt(2)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def compact(key):
    return DOCS / "plans" / "compact" / f"{key}.png"


# =====================================================================
# Content
# =====================================================================
setup()

# ---------------------------------------------------------------- title block
p = para("DATABASES — UNIVERSITY OF TARTU", align=WD_ALIGN_PARAGRAPH.CENTER, size=10, color=GREY, after=10)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Building a Movie Database\nfrom the IMDb Datasets with PostgreSQL"); r.bold = True; r.font.size = Pt(19)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Domain: Movies and TV series (IMDb)"); r.bold = True; r.font.size = Pt(12.5)
p.paragraph_format.space_after = Pt(14)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
r = p.add_run("Anup, Dabo"); r.font.size = Pt(11.5)
p = para("Fall 2026", align=WD_ALIGN_PARAGRAPH.RIGHT, size=9.5, color=GREY, after=2)
p = para(VERSION, align=WD_ALIGN_PARAGRAPH.RIGHT, size=8.5, color=GREY, after=14)

abstract = doc.add_paragraph()
abstract.paragraph_format.left_indent = abstract.paragraph_format.right_indent = Cm(1.2)
add_rich(abstract,
         "In this project we built a relational database from the non-commercial IMDb datasets "
         "(titles, ratings, crew, cast, episodes, alternative titles and people) and used it to answer "
         "ten questions about movies and TV series. The raw tab-separated files were cleaned, normalized "
         "into nine tables and loaded into PostgreSQL 18, which runs in a Docker container. Every "
         "question is implemented in SQL and expressed in relational algebra; for five questions we "
         "compared two or three alternative implementations using their query plans. We also measured "
         "the effect of secondary indexes, demonstrated transactions, tested all integrity constraints "
         "with ad-hoc data, and built a small Spring Boot application with an automated test suite that "
         "runs every query.", italic=True, size=10)
kw = doc.add_paragraph()
kw.paragraph_format.left_indent = Cm(1.2)
r = kw.add_run("Keywords "); r.bold = True; r.font.size = Pt(10)
add_rich(kw, "Relational database; PostgreSQL; IMDb; relational algebra; query plans; indexes; transactions",
         size=10)

# ---------------------------------------------------------------- 1 Step by step
doc.add_heading("1  Step by step", 1)
para("We started from the questions. We wrote ten questions about movies, directors, actors and TV "
     "series and had them approved. We then picked the data set that answers all of them: the IMDb "
     "non-commercial datasets [1], which IMDb republishes daily as seven gzipped TSV files.")
table(["File", "Rows (full)", "Content", "Used by"], [
    ["title.basics", "13,009,052", "type, title, years, runtime, genres", "all questions"],
    ["title.ratings", "1,737,368", "average rating, number of votes", "Q1–Q5, Q7, Q9, Q10"],
    ["title.crew", "13,009,052", "directors and writers per title", "Q2, Q5, Q6"],
    ["title.principals", "103,047,110", "principal cast/crew per title", "Q4, Q6"],
    ["title.episode", "10,073,396", "episode → parent series, season, episode", "Q7"],
    ["title.akas", "≈ 55 M", "alternative titles per region / language", "Q8"],
    ["name.basics", "≈ 15 M", "people: name, birth and death year", "Q2, Q4–Q6"],
], widths=[3.0, 2.4, 6.2, 3.6], caption="The seven IMDb source files.")
para("The work then followed five steps:")
bullets([
    "**Environment.** PostgreSQL 18 runs in a Docker container (`docker-compose.yml`). We use `psql` "
    "for the SQL scripts and Python for downloading and preparing the files.",
    "**Design.** We analysed the files, identified the entities, and drew the ER model (Section 2).",
    "**Data entry.** A Python script keeps only the part of the data we need. The files are bulk-loaded "
    "into an all-text `staging` schema and then cleaned and copied into the final tables inside one "
    "transaction (Section 3).",
    "**Queries.** We wrote the basic queries and the ten questions with their relational algebra, "
    "examined the plans with `EXPLAIN ANALYZE`, and compared alternative versions (Sections 4–5).",
    "**Advanced features.** Constraint tests with ad-hoc data, an index experiment, transaction demos, "
    "and a Spring Boot application with 86 automated tests (Sections 6–9).",
])
para("All scripts are in the project folder and run with one command (`scripts/run_all.sh`). Its "
     "output is stored in `results/`, so every number in this report can be reproduced.")

# ---------------------------------------------------------------- 2 Database design
doc.add_heading("2  Database Design", 1)
para("The IMDb files are already split by topic, but they are not in first normal form, and they "
     "use their own conventions. For example, `\\N` stands for NULL, and `genres` holds a "
     "comma-separated list such as `Drama,Romance`. We therefore designed the schema from the "
     "entities rather than copying the files one-to-one.")
doc.add_heading("Entity Relationship Model", 2)
para("The conceptual model (Figure 1, drawn in the ERDPlus style of Chen notation) has three regular entity types (**Title**, "
     "**Person**, **Genre**) and two weak entities that depend on Title (**Rating** and **Title_Aka**). "
     "They are connected by six relationships: `has_rating` (1:1), `known_as` (1:N), the recursive "
     "`episode_of` (one series has N episodes), and the many-to-many `classified_as`, `directs` and "
     "`works_on`. Attributes drawn on a diamond belong to the relationship, not to either entity. "
     "Cardinality is shown with crow's-foot symbols at the entity end of each line: the symbol at an "
     "entity says how many of that entity one instance on the other side is related to. Optional "
     "attributes, which may be NULL, are marked (O).")
figure(DOCS / "er_chen.png", "Entity Relationship Model (ERDPlus-style Chen notation with crow's-foot cardinalities, all attributes).", 16.3)
para("Figure 2 shows how the model is mapped to tables. Each many-to-many relationship becomes its "
     "own table (**Title_Genre**, **Title_Director**, **Title_Principal**) and `episode_of` becomes "
     "the table **Episode**. Each line starts at the foreign-key row of the child table, and the "
     "cardinality is read at the far end of the line: two bars mean exactly one, a circle and a bar "
     "zero or one, and a circle and a crow's foot zero or many.")
figure(DOCS / "er_crowsfoot.png", "Relational schema derived from the ER model (crow's-foot notation).", 16.3)
para("**Title** is the central entity, identified by the IMDb key `tconst`. Movies, series, "
     "episodes, shorts and video games are all titles and differ only in `title_type`. We use one "
     "table with a CHECK on the allowed types, because the questions always filter on the type "
     "and the types share all attributes.", after=4)
para("**Rating** has a one-to-zero-or-one relationship with Title. Many titles have no rating, and "
     "IMDb publishes ratings in a separate file that changes daily. A separate table avoids NULL "
     "columns in Title, and the rating can be refreshed without touching titles. Its primary key "
     "`tconst` is also a foreign key to Title; it has no key of its own, which is why Figure 1 "
     "draws it as a weak entity identified through its title.", after=4)
para("**Genre** / **Title_Genre** normalize the comma-separated genre list (1NF). A title has zero "
     "or many genres and a genre belongs to many titles, so this is a many-to-many relationship "
     "with the composite key (`tconst`, `genre_id`). Genre names are UNIQUE.", after=4)
para("**Person** (`nconst`) is linked to titles in two ways. **Title_Director** stores the directors "
     "from `title.crew`, which were another comma list. **Title_Principal** stores the principal "
     "cast and crew with the relationship attributes `category` (actor, director, …), `job` and "
     "`characters`, identified by (`tconst`, `ordering`). Both are many-to-many: a person works on "
     "many titles and a title has many people.", after=4)
para("**Episode** is a recursive (unary) relationship on Title. Each episode title references "
     "exactly one parent series title (`parent_tconst`), and a series has zero or many episodes. "
     "A CHECK forbids a title from being its own parent.", after=4)
para("**Title_Aka** is a weak entity. An alternative title only exists for its title and is "
     "identified by (`tconst`, `ordering`). A title has zero or many akas; `region` and `language` "
     "make Q8 possible.")
doc.add_heading("Relational Schema", 2)
para("Mapping the ER model (Figure 1) with the standard rules gives nine relations. Primary-key "
     "attributes are underlined; a foreign key is written as `attribute → relation`, the relation "
     "whose primary key it references.")
def rel_name(r):
    return "_".join(w.capitalize() for w in r.split("_"))


for rel, spec in SCHEMA.items():
    attrs = []
    for col, _, _ in spec["cols"]:
        a = f"++{col}++" if col in spec["pk"] else col
        if col in spec["fk"]:
            a += f" → {rel_name(spec['fk'][col].split('.')[0])}"
        attrs.append(a)
    para(f"**{rel_name(rel)}**({', '.join(attrs)})", after=2)
para("", after=2)
table(["Relation", "From the ER model", "Mapping rule"],
      [[f"`{rel}`", spec["er"], spec["rule"].replace("->", "→")] for rel, spec in SCHEMA.items()],
      widths=[3.0, 5.6, 7.4], caption="How each construct of the ER model became a relation.", size=8.3)
para("`scripts/check_schema.py` holds this mapping as data and compares it with the live database: "
     f"all {len(SCHEMA)} relations, {sum(len(s['cols']) for s in SCHEMA.values())} attributes, "
     f"{sum(len(s['fk']) for s in SCHEMA.values())} foreign keys, the primary keys and the UNIQUE "
     "constraint match exactly. Section 5 uses the same mapping to check every query.")
doc.add_heading("Constraints", 2)
para("Besides primary and foreign keys (with `ON DELETE CASCADE` from Title to its dependent tables), "
     "the schema enforces the domain rules with CHECK constraints. Excerpt of `sql/01_schema.sql`:")
code("""CREATE TABLE title (
    tconst          varchar(12)  PRIMARY KEY,
    title_type      varchar(20)  NOT NULL
        CHECK (title_type IN ('movie','short','tvSeries','tvEpisode','tvMovie', ...)),
    primary_title   text         NOT NULL,
    start_year      smallint     CHECK (start_year BETWEEN 1870 AND 2100),
    end_year        smallint     CHECK (end_year   BETWEEN 1870 AND 2100),
    runtime_minutes integer      CHECK (runtime_minutes > 0),
    CONSTRAINT title_years_ordered
        CHECK (end_year IS NULL OR start_year IS NULL OR end_year >= start_year));

CREATE TABLE rating (
    tconst          varchar(12)  PRIMARY KEY REFERENCES title(tconst) ON DELETE CASCADE,
    average_rating  numeric(3,1) NOT NULL CHECK (average_rating BETWEEN 1.0 AND 10.0),
    num_votes       integer      NOT NULL CHECK (num_votes >= 0));

CREATE TABLE episode (
    tconst          varchar(12) PRIMARY KEY REFERENCES title(tconst) ON DELETE CASCADE,
    parent_tconst   varchar(12) NOT NULL    REFERENCES title(tconst) ON DELETE CASCADE,
    season_number   smallint    CHECK (season_number  >= 0),
    episode_number  integer     CHECK (episode_number >= 0),
    CONSTRAINT episode_not_own_parent CHECK (tconst <> parent_tconst));""")

# ---------------------------------------------------------------- 3 Data entry
doc.add_heading("3  Data Entry", 1)
para("The full data set is more than 200 million rows, so loading all of it would make every "
     "experiment slow. We therefore load a **subset that still answers every question**:")
ra("K := π_{tconst}(σ_{num_votes≥1000}(title.ratings)) ∪ (episodes of series in K) ∪ (parent series of episodes in K)",
   label="Kept titles:")
para("People are kept if they appear as principal or director of a kept title. All the thresholds "
     "in our questions (100k / 500k votes, more than 50 movies) are far above 1,000 votes, so the "
     "answers do not change.")
para("The load runs in three stages:")
bullets([
    "`scripts/prefilter.py` streams the gzipped files and writes only the rows of the subset "
    "(for example, 17.0 M of the 103 M principal rows).",
    "`scripts/load_staging.sh` bulk-loads each file with `\\copy … FROM STDIN` into an all-`text` "
    "staging table. We use CSV mode with a tab delimiter, `NULL '\\N'` and a quote character that "
    "never occurs, so IMDb's stray quotes are read literally.",
    "`sql/03_load.sql` cleans and types the data inside a **single transaction**, so the database "
    "is either fully loaded or unchanged. It splits the lists with `string_to_array` + `unnest`, "
    "casts the types, and turns impossible values (for example, end year before start year, or a "
    "runtime of 0) into NULL so that the CHECK constraints hold.",
])
code("""-- normalizing the comma list "Drama,Romance" into Title_Genre (1NF)
INSERT INTO title_genre (tconst, genre_id)
SELECT DISTINCT b.tconst, gn.genre_id
FROM staging.title_basics b JOIN keep USING (tconst),
     unnest(string_to_array(b.genres, ',')) AS g
     JOIN genre gn ON gn.name = g;""")
table(["Table", "Rows", "Table", "Rows"], [
    ["title", "1,354,114", "title_principal", "17,010,968"],
    ["rating", "604,801", "title_aka", "7,390,871"],
    ["person", "840,147", "title_genre", "2,938,474"],
    ["episode", "1,282,392", "title_director", "1,153,314"],
    ["genre", "28", "", ""],
], widths=[3.4, 2.8, 3.4, 2.8], caption="Row counts after loading (49,626 of the titles are movies).")

# ---------------------------------------------------------------- 4 Basic SQL
doc.add_heading("4  Basic Queries and Relational Algebra", 1)
para("Before the ten questions, we wrote single-table queries (no joins) that map one-to-one to "
     "the basic relational algebra operators. Throughout the report we use the notation of "
     "Lecture 7: selection σ, projection π, rename ρ (with ↦), product ×, natural join ⋈, theta join "
     "⋈_θ, the set operators ∪ ∩ −, `:=` to name an intermediate result, and the grouping extension "
     "γ_{G ; f↦a} from the lecture's supplement. Relational algebra uses set semantics, so π "
     "removes duplicates; SQL needs `DISTINCT` for the same effect. Sorting (`ORDER BY`), `LIMIT` "
     "and window functions have no RA operator; where a question needs them we say so, or express "
     "the idea with the operators above.")
for lbl, title_, ra_text in [
    ("--- B1", "B1. Movies released after 2015 (selection and projection)", RA["b1"]),
    ("--- B2", "B2. Titles rated above 8.5 with at least 100,000 votes", RA["b2"]),
    ("--- B3", "B3. Question 1 without a join: intersection of the two key sets", RA["b3"]),
    ("--- B4", "B4. Which title types exist? (projection; π removes duplicates, SQL needs DISTINCT)", RA["b4"]),
    ("--- B5", "B5. Number of titles per type (grouping on one table)", RA["b5"]),
]:
    doc.add_heading(title_, 3)
    code(sql_for(lbl))
    ra(ra_text)
para("B3 answers Question 1 without a join, as the example project did with `INTERSECT`: both "
     "selections produce sets of `tconst`, and ∩ keeps the keys that are in both. It returns the "
     "same four movies as the join version Q1 (checked automatically, Section 9). The plan "
     "(Figure 3) shows the two bitmap index scans (σ) feeding a `HashSetOp Intersect` (∩).")
figure(compact("b3"), "Plan of B3. Two selections (σ) are combined by a hashed set intersection (∩).", 8.5)

# ---------------------------------------------------------------- 5 Questions
doc.add_heading("5  Performed Queries", 1)
para("Each question below shows the owner, the SQL, the relational algebra, an explanation, and "
     "the query plan from `EXPLAIN ANALYZE` (compact form). Plan nodes carry the matching Lecture 7 "
     "operator: σ scan with a condition, ⋈ join, γ aggregation, π duplicate removal, ∩ ∪ − set "
     "operators; an anti-join node (PostgreSQL's plan for `NOT EXISTS`) computes a difference and "
     "is marked −. Sort, Limit, window and outer-join nodes have no RA operator and carry no symbol. "
     "Timings are with the indexes from Section 7.")

# Q1
doc.add_heading("Q1. Which movies released after 2015 have a rating above 8.5 and at least 100,000 votes?", 2)
owner("Anup")
code(sql_for("=== Q1:"))
ra(RA["q1"])
para("Both selections are pushed down to their relations before the join, as the optimizer does "
     f"(Figure {FIG[0] + 1}). The plan uses the composite index `rating(num_votes DESC, average_rating)` "
     "to find directly the 164 titles that satisfy both rating conditions, then looks up each one in "
     f"`title` by primary key (index nested loop ⋈) and checks the type and year. Execution: {ms('q1')}. Only four movies qualify, all of them "
     "Indian productions: very few recent films have an average above 8.5 with that many votes.")
result_table("=== Q1:", "Result of Q1.", n=4)
figure(compact("q1"), "Plan of Q1. σ on rating via index, then index nested-loop join (⋈) with title.", 7.5)

# Q2
doc.add_heading("Q2. Who directed the 10 highest-rated movies of all time with more than 500,000 votes?", 2)
owner("Dabo")
code(sql_for("=== Q2:"))
ra(RA["q2"])
para("Choosing 'the 10 highest' needs sorting and LIMIT, which are not relational algebra operators "
     "(the middle step above is therefore written in words). The top-10 movies are computed first in a "
     "CTE (`ORDER BY … LIMIT 10`), and only these 10 rows are joined "
     "with `title_director` and `person`. Joining all movies with their directors first would be "
     "much more work. `string_agg` merges movies with several directors into one row. The plan "
     f"applies the limit before the director joins, and the query runs in {ms('q2')}. The ranking uses "
     "`num_votes` as a tie-breaker because several movies share the rating 9.0.")
result_table("=== Q2:", "Result of Q2 (first 5 of 10 rows).", n=5)

# Q3
doc.add_heading("Q3. What is the average rating and the total number of movies for each genre?", 2)
owner("Anup")
code(sql_for("=== Q3:"))
ra(RA["q3"])
para("This is the standard join plus aggregation pattern (the final `ORDER BY` is outside RA). "
     "Because of the M:N table, a movie with "
     "three genres is counted once in each genre, which is the intended meaning of 'movies per "
     "genre'. PostgreSQL first aggregates in parallel workers and then combines the partial "
     f"results (two Aggregate nodes, partial and final γ). Execution: {ms('q3')}. Documentary and "
     "Biography have the highest averages. The small genre News (29 movies) tops the list, which "
     "shows how sensitive an average is to small groups.")
result_table("=== Q3:", "Result of Q3 (first 5 of 25 genres).", n=5)

# Q4
doc.add_heading("Q4. Which actors have appeared in more than 50 movies, and what is the average rating of those movies?", 2)
owner("Dabo")
code(sql_for("=== Q4:"))
ra(RA["q4"])
para("The HAVING clause is a selection σ applied after the grouping γ, which is why it cannot "
     "be written in WHERE. In RA the projection π in AM already removes duplicate (actor, movie) pairs; "
     "in SQL the CTE needs `DISTINCT` for this, because the same person can "
     "appear twice in the principals of one title. Without this the counts would be inflated. "
     f"The plan has two aggregations (the DISTINCT as HashAggregate, then γ) over hash joins. It is one of "
     f"the heavier queries ({ms('q4')}) because it reads the 17 M principal rows. 246 actors "
     "qualify, led by Nassar (151 movies) and Prakash Raj (150).")
result_table("=== Q4:", "Result of Q4 (first 5 of 246 rows).", n=5)

# Q5
doc.add_heading("Q5. Which directors have never directed a movie rated below 7.0?", 2)
owner("Anup")
para("'Never' is a universal condition, which relational algebra expresses with a **set "
     "difference**: all directors of rated movies, minus the directors of at least one movie "
     "rated below 7.0.")
ra(RA["q5"])
para("We implemented it in three ways. Version A uses `NOT EXISTS`, the SQL form of a difference "
     "(Lecture 7, supplement 'Difference and NOT EXISTS'):")
code(sql_for("=== Q5:"))
para("Version B uses `EXCEPT`, which is the literal set difference −, and version C uses "
     "`GROUP BY … HAVING MIN(average_rating) >= 7.0`:")
code(sql_for("--- Q5 version B"))
code(sql_for("--- Q5 version C"))
para(f"All three return **4,412 directors**. In Figure {FIG[0] + 1} the `NOT EXISTS` becomes a **Hash "
     "Join Anti** node (marked −): PostgreSQL builds a hash table of the 'bad' directors and keeps "
     "only those outer rows that find no match, which computes exactly the difference "
     "π_{nconst}(DM) − π_{nconst}(σ_{average_rating<7.0}(DM)) without materializing both sets. Version B "
     "computes both sets and uses a `HashSetOp Except`; version C needs only one pass over the "
     f"data. Measured: A {ms('q5')} (includes the person join and sort), B {ms('q5_except')}, "
     f"C {ms('q5_having')}. The HAVING version is the fastest, because it reads the joined data "
     "only once. Satyajit Ray (28 movies, none below 7.0), Kenji Mizoguchi and Christopher Nolan "
     "lead the list.")
result_table("=== Q5:", "Result of Q5 (first 5 rows, ordered by number of movies).", n=5)
figure(compact("q5"), "Plan of Q5 version A: two join subtrees combined by a hash anti-join, which computes the difference (−).", 15.5)

# Q6
doc.add_heading("Q6. Which people have worked as both director and actor on the same title?", 2)
owner("Dabo")
para("Here the condition is that the same (person, title) pair appears in both relationships, "
     "which is a **set intersection**:")
ra(RA["q6"])
code(sql_for("=== Q6:"))
para("Version B writes the same intersection as an equi-join on both columns:")
code(sql_for("--- Q6 version B"))
para(f"Both find **28,830** (person, title) pairs. The INTERSECT plan sorts or hashes both inputs "
     f"completely (`HashSetOp Intersect`), whereas the join can hash the smaller `title_director` "
     f"table and probe it with the filtered principals. The join is therefore faster: "
     f"{ms('q6_join')} for the count, against {ms('q6')} for the INTERSECT version with names and "
     "examples. The top results are creators of web series (Doug Walker, Brad Jones), because "
     "every episode counts as a title. Restricting to `title_type = 'movie'` would give the "
     "classic actor-directors.")
result_table("=== Q6:", "Result of Q6 (first 5 rows).", n=5)

# Q7
doc.add_heading("Q7. For each TV series, how many seasons and episodes does it have, and which episode has the highest rating?", 2)
owner("Anup")
code(sql_for("=== Q7:"))
ra(RA["q7"])
para("The question combines two things per series: counts (γ) and the best episode. Counting "
     "distinct seasons is a projection (which removes duplicates) followed by γ. The best episode "
     "needs no new operator: it is an episode for which no other episode of the same series has a "
     "higher rating, so Best is ER minus the episodes that lose a theta self-join against a renamed "
     "copy ρ(ER). With ties, Best keeps all tied episodes (42 rows for the 25 most-voted series). "
     "In SQL we used the window function "
     "`ROW_NUMBER() OVER (PARTITION BY parent_tconst ORDER BY average_rating DESC)` and kept rank 1, "
     "with `num_votes` as tie-breaker; window functions have no RA operator. SQL also uses LEFT JOIN "
     "to keep series without rated episodes, an outer join that goes beyond the lecture's operators. "
     "As an alternative, version B uses "
     "PostgreSQL's `DISTINCT ON (series)`, which keeps the first row per group after sorting:")
code(sql_for("--- Q7 version B"))
para(f"For the whole table the window version takes {ms('q7')} (it ranks all 1.28 M episodes). "
     f"Version B, limited to the 10 most-voted series, takes only {ms('q7_distinct_on')}, because "
     "the index on `episode(parent_tconst)` fetches just those series' episodes. Both agree on the "
     "best ratings, which is checked in Section 9.")
result_table("=== Q7:", "Result of Q7 (first 5 rows, series ordered by votes).", n=5)

# Q8
doc.add_heading("Q8. Which movies were released in the most regions or languages?", 2)
owner("Dabo")
code(sql_for("=== Q8:"))
ra(RA["q8"])
para("A movie's alternative titles (akas) list where it was released under which name. Counting "
     "distinct regions and languages per movie measures how widely it was distributed. "
     "In RA, `COUNT(DISTINCT region)` is a projection π_{tconst, region} (removing duplicates) followed "
     "by γ; `count(region)` skips the missing (NULL) regions, as SQL does. "
     "`COUNT(DISTINCT …)` makes PostgreSQL sort each group (Sort → GroupAggregate) instead of "
     f"hashing. With 7.4 M akas this takes {ms('q8')}. The South Korean animation 'Yobi, the Five "
     "Tailed Fox' leads with 110 regions and 56 languages, ahead of 'Shaun the Sheep Movie' "
     "(104 regions).")
result_table("=== Q8:", "Result of Q8 (first 5 rows).", n=5)

# Q9
doc.add_heading("Q9. Which movies are rated higher than the average rating of their own genre and decade?", 2)
owner("Anup")
para("The comparison value is different for every row: it depends on the movie's genre and "
     "decade. We wrote three versions and compared their plans. Version A computes all "
     "(genre, decade) averages once in a CTE and joins:")
code(sql_for("=== Q9:"))
ra(RA["q9"])
para("Version B is the direct translation of the sentence, a **correlated subquery** that "
     "recomputes the average for each outer row. Version C uses a window function "
     "`AVG(…) OVER (PARTITION BY genre, decade)`:")
code(sql_for("--- Q9 version B"))
para(f"All versions agree (230 movie-genre pairs for movies with at least 1M votes), but the plans "
     f"differ greatly. Figure {FIG[0] + 1} shows why the correlated version takes {ms('q9_correlated')}: "
     "the subquery becomes **SubPlan 1**, executed once per outer row (230 loops). Each run joins "
     "and aggregates all movies of that genre, which adds up to almost 1.9 M index probes. The "
     f"CTE version ({ms('q9')}) and the window version ({ms('q9_window')}) compute each average only "
     "once. Run over all 50k movies, the correlated version did not finish within our 2-minute "
     "timeout. That is why its count is restricted to well-known movies; the averages themselves "
     "are still computed over all movies. **Lesson:** rewrite a correlated aggregate as a join "
     "with a pre-aggregated relation (γ first, then ⋈), which is exactly the RA expression above: "
     "MG ⋈ Avg is a natural join on the shared columns genre_id and decade.")
figure(compact("q9_correlated"), "Plan of Q9 version B: the correlated subquery runs as SubPlan 1, executed 230 times.", 13)
result_table("=== Q9:", "Result of Q9 version A (well-known movies, largest margin first).", n=5)

# Q10
doc.add_heading("Q10. What were the top 3 highest-rated movies of each year between 2000 and 2024?", 2)
owner("Dabo")
code(sql_for("=== Q10:"))
ra(RA["q10"])
para("Relational algebra has no sorting or LIMIT, but 'top 3 of its year' can still be expressed "
     "with the lecture's operators: a movie is in the top 3 if fewer than three movies of the same "
     "year have a higher rating. B counts, for every movie, the better movies of its year (a theta "
     "self-join with a renamed copy, then γ). Movies that nobody beats do not appear in B at all, so "
     "Top3 adds them back with a difference. Because RA has no tie-breaker, this keeps every tied "
     "movie: it returns 90 rows instead of 75, and all 75 SQL rows are among them (we checked this by "
     "translating the expression literally into SQL). SQL offers two direct implementations. Version A ranks "
     "all movies of 2000–2024 with `ROW_NUMBER() OVER (PARTITION BY start_year …)` and keeps "
     "ranks ≤ 3 (WindowAgg over a Sort). Version B is a `LATERAL` join: for each year of "
     "`generate_series(2000, 2024)` it runs a small 'ORDER BY … LIMIT 3' subquery:")
code(sql_for("--- Q10 version B"))
para(f"Both return the same 75 rows (25 years × 3). With the index on `title(title_type, start_year)`, "
     f"the LATERAL version takes {ms('q10_lateral')} because each year is a cheap index range scan. "
     f"The window version takes {ms('q10')}. Before the index existed, the LATERAL version needed "
     "24 s, because it scanned `title` once per year (Section 7). The results also show a weakness "
     "of using the plain average: films with only a few thousand votes (e.g. 'Dr. Babasaheb Ambedkar', "
     "3,065 votes) rank above 'Gladiator' (1.9 M votes). A minimum number of votes per year would "
     "give a more meaningful ranking.")
result_table("=== Q10:", "Result of Q10 (first 5 of 75 rows).", n=5)

CHECK = json.loads((ROOT / "results" / "08_schema_check.json").read_text(encoding="utf-8"))
sql_q = [q for q in CHECK["queries"] if q["source"] == "sql/04_queries.sql"]
app_q = [q for q in CHECK["queries"] if q["source"] != "sql/04_queries.sql"]
doc.add_heading("Verification against the ER model", 2)
para("To check that the queries are in line with the ER model, `scripts/check_schema.py` plans every "
     "query with `EXPLAIN (VERBOSE)`, which lists the base-table columns each step reads and every "
     "join condition. Three rules must hold: each column belongs to the relational schema of "
     "Section 2; each join between key columns follows a primary-key/foreign-key path, that is, an "
     "ER relationship (a join may also connect two foreign keys that reference the same key, such as "
     "`rating.tconst = title_director.tconst`, a path through Title); and each value compared with "
     "`title_type` or `category` lies in its CHECK domain. Table "
     f"{TAB[0] + 1} shows the result for the queries of this report.")
table(["Query", "Relations used", "ER relationships used", "In line"],
      [[q["query"].replace(" version ", " ver. "), ", ".join(q["relations"]),
        ", ".join(q["relationships"]) or "— (single relation)", "✓" if q["ok"] else "✗"] for q in sql_q],
      widths=[2.4, 6.6, 5.4, 1.6], caption="Queries of `sql/04_queries.sql` checked against the ER model.",
      size=8.3)
para(f"All {sum(q['ok'] for q in sql_q)} of {len(sql_q)} queries pass, and so do all "
     f"{sum(q['ok'] for q in app_q)} of {len(app_q)} parameterised queries of the application "
     f"(Section 9), with {sum(q['joins'] for q in CHECK['queries'])} join conditions in total. "
     "Together the queries use all six relationships of the ER model. The check does not pair up "
     "the columns of the two sides of an `INTERSECT` (B3, Q6); there both sides project the same keys, "
     "which we verified by hand. To make sure the check can fail, we fed it four wrong queries (a "
     "director's `tconst` joined to a person's `nconst`, a rating joined to a person, an episode's "
     "series joined to a genre, and an unknown column); all four were reported. The full log is in "
     "`results/08_schema_check.txt`.")

# ---------------------------------------------------------------- 6 Constraints
doc.add_heading("6  Integrity Constraints and Ad-hoc Test Data", 1)
para("To show that the constraints work, `sql/07_constraint_tests.sql` tries 16 statements with "
     "ad-hoc data. Each one runs in its own sub-transaction that is always rolled back, so the "
     "database is not changed. Thirteen must be rejected, and three valid ones must be accepted. "
     "All 16 behaved as expected:")
tests = []
for line in (ROOT / "results" / "07_constraint_tests.txt").read_text(encoding="utf-8").splitlines():
    if "|" in line and ("PASS" in line or "FAIL" in line):
        name, res = [c.strip() for c in line.split("|", 1)]
        status, _, msg = res.partition(" (")
        msg = msg.rstrip(")").replace("rejected: ", "")
        msg = re.sub(r'new row for relation "(\w+)" violates check constraint "(\w+)"', r"CHECK \2", msg)
        msg = re.sub(r'insert or update on table "(\w+)" violates foreign key constraint "(\w+)"', r"FK \2", msg)
        msg = re.sub(r'duplicate key value violates unique constraint "(\w+)"', r"UNIQUE/PK \1", msg)
        msg = re.sub(r'null value in column "(\w+)".*', r"NOT NULL \1", msg)
        msg = re.sub(r"^(CHECK|FK|UNIQUE/PK|NOT NULL) (\w+)", r"\1 `\2`", msg)
        tests.append([name, status, msg])
table(["Test (ad-hoc data)", "Result", "PostgreSQL response"], tests, widths=[6.0, 1.6, 8.2],
      caption="Constraint tests (`results/07_constraint_tests.txt`).", size=8)

# ---------------------------------------------------------------- 7 Indexes
doc.add_heading("7  Indexes", 1)
para("Primary keys automatically get a B-tree index, which already serves the many joins on "
     "`tconst` and `nconst`. In `sql/05_indexes.sql` we added seven **secondary** B-tree indexes "
     "on the columns our queries filter or join on, and compared `EXPLAIN ANALYZE` before and after:")
code("""CREATE INDEX idx_rating_votes      ON rating (num_votes DESC, average_rating);
CREATE INDEX idx_title_type_year   ON title (title_type, start_year);
CREATE INDEX idx_person_name       ON person (primary_name);
CREATE INDEX idx_principal_nconst  ON title_principal (nconst);
CREATE INDEX idx_director_nconst   ON title_director (nconst);
CREATE INDEX idx_episode_parent    ON episode (parent_tconst);
CREATE INDEX idx_title_genre_genre ON title_genre (genre_id);""")
table(["Query", "Before", "After", "What changed in the plan"], [
    ["I1: Q1 (votes + year filter)", "60.3 ms", "6.6 ms", "Seq Scan on rating → Bitmap Index Scan on idx_rating_votes"],
    ["I2: titles of 'Christopher Nolan'", "919.6 ms", "6.4 ms", "Seq Scans on person and title_principal → two index scans"],
    ["I3: Q7 best episode (5 series)", "285.1 ms", "9.4 ms", "Seq Scan on episode → Index Scan on idx_episode_parent"],
    ["I4: one director's movies", "84.7 ms", "0.7 ms", "Seq Scan on title_director → Index Scan on idx_director_nconst"],
    ["Q10 version B (LATERAL)", "24.2 s", "6.2 ms", "25 Seq Scans of title → 25 index range scans"],
], widths=[4.4, 1.7, 1.7, 8.0], caption="Effect of the secondary indexes (`results/05_indexes.txt`).", size=8.3)
para("The indexes help most for **selective** lookups, where few rows match: a person's name, one "
     "series' episodes, or one year. They do not help queries that read most of a table anyway, "
     "such as Q3, Q4 and Q8. There a sequential scan with hash joins remains the best plan, and the "
     "optimizer correctly ignores the indexes. Indexes also cost space and slow down writes. "
     "`idx_principal_nconst` alone is 137 MB, and every insert into `title_principal` must now "
     "update it. For a read-mostly data set like IMDb this trade-off is worth it.")

# ---------------------------------------------------------------- 8 Transactions
doc.add_heading("8  Transactions", 1)
para("Our database has four operations where transactions matter. `sql/06_transactions.sql` "
     "demonstrates each one, and the Java tests check them automatically.")
bullets([
    "**Insert a new movie with its rating and genres (atomicity).** A movie is spread over three "
    "tables. In one `BEGIN … COMMIT` either all rows are stored or none.",
    "**Failure inside a transaction (rollback).** In T2 the second statement inserts a rating of "
    "11.0, which violates the CHECK. PostgreSQL aborts the transaction and refuses further "
    "statements until `ROLLBACK`. Afterwards the title from the first statement does not exist.",
    "**Partial undo with a savepoint.** In T3 a vote increment is kept while a failing genre "
    "insert (FK violation) is undone with `ROLLBACK TO SAVEPOINT`.",
    "**Concurrent votes (isolation).** Registering a vote reads the current average and writes a "
    "new one. If two users do this at the same time, one update can be lost. `SELECT … FOR UPDATE` "
    "locks the row, so the second transaction waits until the first commits and then sees its "
    "values. Our Java test runs this with two threads and checks that both votes are counted.",
])
code("""BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT average_rating, num_votes FROM rating WHERE tconst = 'tt99999901' FOR UPDATE;
UPDATE rating
SET    average_rating = ROUND((average_rating * num_votes + 10) / (num_votes + 1), 1),
       num_votes      = num_votes + 1
WHERE  tconst = 'tt99999901';
COMMIT;""")
para("The data load itself (`03_load.sql`) is one large transaction. If anything fails halfway, "
     "for example a constraint violation on row 10 million, the database stays in its previous "
     "consistent state.")

# ---------------------------------------------------------------- 9 Application
doc.add_heading("9  Application: IMDb Query Explorer (bonus)", 1)
para("To test all queries systematically, we built a small Java Spring Boot application (`app/`). "
     "It contains a catalog of 26 queries (the basic queries, the ten questions and their "
     "alternative versions) with named parameters. It offers:")
bullets([
    "a **web UI** (http://localhost:8080): pick a question from the list, switch between its "
    "alternative versions, change its thresholds (for example, minimum votes or year range), run it, "
    "or show its query plan as an estimate (`EXPLAIN`) or measured (`EXPLAIN ANALYZE`). Results can be "
    "sorted by any column and downloaded as CSV, and the SQL and relational algebra are shown below. "
    "Links such as `#q2/run` or `#q5/analyze` open a question and run it directly, which we use in the demo;",
    "a **REST API**: `GET /api/queries`, `GET /api/queries/{id}?param=…`, `GET /api/queries/{id}/explain`;",
    "an automated **test suite of 86 JUnit tests**, which all pass against the loaded database.",
])
table(["Test class", "Tests", "What it verifies"], [
    ["AllQueriesRunTest", "50", "every query runs, returns rows and has a plan"],
    ["QueryCorrectnessTest", "12", "each answer satisfies its question (e.g. all Q1 rows > 8.5); alternative versions agree "
                                   "(NOT EXISTS = EXCEPT = HAVING, INTERSECT = JOIN, CTE = correlated = window, ROW_NUMBER = LATERAL)"],
    ["IntegrityConstraintTest", "15", "13 kinds of invalid ad-hoc data rejected, valid data accepted, ON DELETE CASCADE"],
    ["TransactionTest", "4", "rollback, commit, savepoint, FOR UPDATE with two concurrent threads"],
    ["QueryControllerTest", "5", "REST endpoints and error handling (404 unknown query, 400 bad parameter)"],
], widths=[4.3, 1.3, 10.2], caption="Test suite of the application (`mvn test`).", size=8.3)
figure(DOCS / "app_q2.png", "The IMDb Query Explorer answering Q2: the question, its parameters, and the "
       "result with readable column names.", 15.5)
figure(DOCS / "app_q5_explain.png", "Q5 version A in the app with its measured plan (`EXPLAIN ANALYZE`): the "
       "NOT EXISTS runs as a Parallel Hash Anti Join.", 15.5)
para("The application was useful while writing the report: the first test run found a mistake in "
     "our own comparison of the Q5 versions, and it showed that the correlated Q9 timed out. "
     "Both are discussed in Section 10.")

# ---------------------------------------------------------------- 10 Problems
doc.add_heading("10  Problems Encountered and Solutions", 1)
bullets([
    "**Data not in 1NF.** Genres and directors are comma-separated lists. We split them with "
    "`string_to_array` + `unnest` into the M:N tables Title_Genre and Title_Director.",
    "**File format.** IMDb uses `\\N` for NULL and contains stray quote characters that break "
    "normal CSV parsing. We load into all-text staging tables in CSV mode with `NULL '\\N'` and a "
    "quote character that never occurs, and do all typing in SQL afterwards.",
    "**Dirty values.** Some rows have an end year before the start year, a runtime of 0, or a "
    "death year before the birth year. These values violate our CHECK constraints, so the load "
    "turns them into NULL instead of dropping the whole row.",
    "**Data volume and a lost load.** The first attempt loaded the full files (103 M principal "
    "rows). After 14 minutes the database container was stopped during the akas file, and because "
    "the staging tables were `UNLOGGED`, PostgreSQL emptied them during crash recovery. We added "
    "a Python pre-filter that keeps only the subset, which reduced the load to about 3 minutes.",
    "**Correlated subquery too slow (Q9).** The literal translation of Q9 ran into the timeout. "
    "The plan explained why (SubPlan executed once per row), and we added the CTE and window "
    "versions (Section 5).",
    "**Wrong test, not wrong SQL (Q5).** Our first automated comparison of the three Q5 versions "
    "failed (500 vs 4,412). The cause was the application's 500-row result limit, not the SQL. We "
    "added a counting version of NOT EXISTS, so that counts are compared with counts.",
    "**Ranking ties.** Several movies share the same rating (e.g. 9.0 in Q2). We added `num_votes` "
    "as a second sort key, so that top-N results are deterministic and the window and LATERAL "
    "versions return identical rows.",
])

# ---------------------------------------------------------------- 11 Work division
doc.add_heading("11  Work Division", 1)
para("We worked as a pair and split the ten questions alternately, so that each of us owns five "
     "questions with a similar mix of techniques. Each owner wrote the SQL, the relational algebra "
     "and the plan analysis of their questions, and presents them. We reviewed each other's "
     "queries, so both of us can explain every part of the project.")
table(["", "Anup", "Dabo"], [
    ["Questions", "Q1, Q3, Q5, Q7, Q9", "Q2, Q4, Q6, Q8, Q10"],
    ["Techniques", "selection and join, GROUP BY, set difference (NOT EXISTS / EXCEPT / HAVING), "
                   "window + aggregation, correlated subquery vs CTE vs window",
     "top-N join, GROUP BY + HAVING, intersection (INTERSECT / JOIN), COUNT(DISTINCT), ROW_NUMBER vs LATERAL"],
    ["Shared parts led", "schema and DDL, data loading, indexes", "ER diagram and design decisions, transactions, constraint tests"],
    ["Together", "choice of domain and questions, the application, the report and the slides", ""],
], widths=[3.0, 6.4, 6.4], size=8.6)

# ---------------------------------------------------------------- 12 AI use
doc.add_heading("12  Use of AI Tools", 1)
para("We used an AI assistant (Claude, by Anthropic, through the Claude Code tool) during the "
     "project. It helped plan the project steps and draft the DDL, the loading scripts and the SQL "
     "of the queries and their alternative versions. It also helped write the Java application with "
     "its tests and the scripts that draw the ER and plan figures, and it produced a first draft of "
     "this report's text.")
para("We checked its output in several ways:")
bullets([
    "We ran every SQL script against PostgreSQL. All outputs in `results/` come from real runs, not "
    "from the AI.",
    "We compared alternative implementations of the same question; they must return the same "
    "result, and the test suite checks this automatically.",
    "The 86 automated tests check that each answer satisfies its question.",
    "We spot-checked answers on imdb.com (e.g. the directors in Q2, the best episodes in Q7).",
    "We reviewed and edited all text and queries ourselves, and each owner can explain their queries "
    "without the tool.",
])
para("The automated checks did find mistakes in the AI-assisted work: the Q5 test comparison and "
     "the Q9 timeout (Section 10).")

# ---------------------------------------------------------------- References
doc.add_heading("References", 1)
refs = [
    "IMDb Non-Commercial Datasets. https://developer.imdb.com/non-commercial-datasets/ (files: https://datasets.imdbws.com/)",
    "PostgreSQL 18 Documentation: Using EXPLAIN. https://www.postgresql.org/docs/18/using-explain.html",
    "PostgreSQL 18 Documentation: Indexes. https://www.postgresql.org/docs/18/indexes.html",
    "PostgreSQL 18 Documentation: Transaction Isolation and Explicit Locking. https://www.postgresql.org/docs/18/mvcc.html",
    "PostgreSQL 18 Documentation: COPY. https://www.postgresql.org/docs/18/sql-copy.html",
    "R. Tommasini, Databases course material, example projects. https://www.riccardotommasini.com/courses/dbm1-ist/",
    "Spring Boot Reference Documentation. https://docs.spring.io/spring-boot/",
]
for i, r_ in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.first_line_indent = Cm(-0.8)
    p.paragraph_format.space_after = Pt(2)
    add_rich(p, f"[{i}]\t{r_}", size=9.5)

# ---------------------------------------------------------------- Appendix
page_break()
doc.add_heading("Appendix A  Project Files", 1)
table(["File", "Content"], [
    ["docker-compose.yml", "PostgreSQL 18 on localhost:5433 (database imdb)"],
    ["scripts/download.py, prefilter.py, load_staging.sh", "download, subset and bulk-load the IMDb files"],
    ["sql/01_schema.sql", "DDL with all constraints"],
    ["sql/02_staging.sql, 03_load.sql", "staging tables; cleaning and transfer in one transaction"],
    ["sql/04_queries.sql", "basic queries B1–B5 and Q1–Q10 with RA and alternative versions"],
    ["sql/05_indexes.sql", "index experiment (EXPLAIN ANALYZE before/after)"],
    ["sql/06_transactions.sql, 07_constraint_tests.sql", "transaction demo; ad-hoc constraint tests"],
    ["scripts/run_all.sh", "runs the full pipeline, output in results/"],
    ["scripts/check_schema.py", "checks database and queries against the ER model (results/08_schema_check.*)"],
    ["scripts/er_chen.py, er_crowsfoot.py, schema_ddl.py", "ER diagrams, drawn from sql/01_schema.sql"],
    ["scripts/plan_figures.py, build_report.py", "plan figures and this report"],
    ["app/", "Spring Boot application with REST API, web UI and 86 JUnit tests"],
], widths=[7.2, 8.6], size=8.5, mono_cols=(0,))
doc.add_heading("Appendix B  Further Query Plans", 1)
figure(compact("q5_except"), "Q5 version B: the EXCEPT is executed as HashSetOp Except (−) over two join subtrees.", 13)
figure(compact("q6_join"), "Q6 version B: the intersection written as an equi-join (⋈) on (nconst, tconst).", 7)
figure(compact("q10_lateral"), "Q10 version B: LATERAL; for each year a small index range scan, then sort and limit (no RA operator).", 8)
figure(compact("q9"), "Q9 version A: the averages (γ) are computed once in a CTE and joined back (⋈).", 15)

out = DOCS / "report_v3.docx"
doc.save(out)
print("saved", out, "figures:", FIG[0], "tables:", TAB[0])
