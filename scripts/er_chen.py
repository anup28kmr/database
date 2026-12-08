"""Conceptual ER diagram in ERDPlus style -> docs/er_chen.png (Figure 1 of the report; Figure 2 is
the crow's-foot table diagram, er_crowsfoot.py).

ERDPlus style: entities are rectangles, relationships diamonds, attributes ovals (all unfilled);
cardinality and participation are crow's-foot symbols at the entity end of each line; weak entities
and their identifying relationships have double borders; keys are underlined (partial keys dashed);
optional (nullable) attributes are marked (O). Every attribute of sql/01_schema.sql is shown;
the diagram has no legend, as its readers know the notation."""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, Polygon, Rectangle

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "er_chen.png"
INK, LINE = "#1d1d22", "#8a8a8a"
EW, EH = 2.3, 0.8           # entity box
RW, RH = 2.3, 1.0           # relationship diamond
STUB = 0.55                 # straight part of a line at the entity, carries the symbol

fig, ax = plt.subplots(figsize=(21.5, 12.6))
ax.set_xlim(0, 21.5); ax.set_ylim(0, 12.6); ax.set_aspect("equal"); ax.axis("off")


def entity(x, y, name, weak=False):
    ax.add_patch(Rectangle((x - EW / 2, y - EH / 2), EW, EH, fc="white", ec=INK, lw=1.4, zorder=3))
    if weak:
        ax.add_patch(Rectangle((x - EW / 2 + 0.07, y - EH / 2 + 0.07), EW - 0.14, EH - 0.14,
                               fc="none", ec=INK, lw=1.1, zorder=4))
    ax.text(x, y, name, ha="center", va="center", fontsize=13, color=INK, zorder=5)
    return (x, y)


def relation(x, y, name, weak=False):
    pts = [(x - RW / 2, y), (x, y + RH / 2), (x + RW / 2, y), (x, y - RH / 2)]
    ax.add_patch(Polygon(pts, closed=True, fc="white", ec=INK, lw=1.4, zorder=3))
    if weak:
        s = 0.82
        ax.add_patch(Polygon([(x - RW / 2 * s, y), (x, y + RH / 2 * s), (x + RW / 2 * s, y), (x, y - RH / 2 * s)],
                             closed=True, fc="none", ec=INK, lw=1.1, zorder=4))
    ax.text(x, y, name, ha="center", va="center", fontsize=12, color=INK, zorder=5)
    return (x, y)


def attr(owner, x, y, name, key=False, partial=False, optional=False):
    label = name + (" (O)" if optional else "")
    w = max(1.55, 0.118 * len(label) + 0.6)
    ax.plot([owner[0], x], [owner[1], y], color=LINE, lw=1.1, zorder=1)
    ax.add_patch(Ellipse((x, y), w, 0.56, fc="white", ec=INK, lw=1.2, zorder=3))
    ax.text(x, y + 0.02, label, ha="center", va="center", fontsize=11, color=INK, zorder=5)
    if key or partial:
        half = len(name) * 0.053
        cx = x - (len(label) - len(name)) * 0.053   # underline the name only, not "(O)"
        ax.plot([cx - half, cx + half], [y - 0.15, y - 0.15], color=INK, lw=1.1, zorder=5,
                linestyle=(0, (2.5, 1.8)) if partial else "-")


def glyph(p, u, kind):
    """Crow's-foot symbol at entity edge point p; u = unit vector pointing away from the entity."""
    n = (-u[1], u[0])

    def at(d, s=0.0):
        return (p[0] + u[0] * d + n[0] * s, p[1] + u[1] * d + n[1] * s)

    def bar(d):
        a, b = at(d, 0.15), at(d, -0.15)
        ax.plot([a[0], b[0]], [a[1], b[1]], color=INK, lw=1.4, zorder=2)

    def ring(d):
        ax.add_patch(Circle(at(d), 0.075, fc="white", ec=INK, lw=1.3, zorder=3))

    def foot():
        tip = at(0.3)
        for s in (0.16, 0, -0.16):
            e = at(0, s)
            ax.plot([tip[0], e[0]], [tip[1], e[1]], color=INK, lw=1.4, zorder=2)

    if kind == "one":           # exactly one
        bar(0.12); bar(0.24)
    elif kind == "zero_one":    # zero or one
        bar(0.14); ring(0.36)
    elif kind == "zero_many":   # zero or many
        foot(); ring(0.42)


def link(edge_pt, out, target, kind):
    """Line from an entity edge point, out along unit vector `out` for STUB, then to `target`."""
    s = (edge_pt[0] + out[0] * STUB, edge_pt[1] + out[1] * STUB)
    ax.plot([edge_pt[0], s[0], target[0]], [edge_pt[1], s[1], target[1]], color=LINE, lw=1.3, zorder=1)
    glyph(edge_pt, out, kind)


UP, DOWN, LEFT, RIGHT = (0, 1), (0, -1), (-1, 0), (1, 0)

# ---------------------------------------------------------------- entities
T = entity(9.5, 6.0, "TITLE")
G = entity(9.5, 10.7, "GENRE")
R = entity(15.6, 10.7, "RATING", weak=True)
P = entity(17.4, 6.0, "PERSON")
A = entity(2.6, 1.8, "TITLE_AKA", weak=True)
tx0, tx1, ty0, ty1 = T[0] - EW / 2, T[0] + EW / 2, T[1] - EH / 2, T[1] + EH / 2

# ---------------------------------------------------------------- relationships
# The symbol at an entity says how many of THAT entity one instance on the other side relates to.
CL = relation(9.5, 8.35, "classified_as")
link((9.5, ty1), UP, (9.5, CL[1] - RH / 2), "zero_many")                 # a genre has 0..N titles
link((9.5, G[1] - EH / 2), DOWN, (9.5, CL[1] + RH / 2), "zero_many")     # a title has 0..N genres

HR = relation(12.9, 8.9, "has_rating", weak=True)
link((10.3, ty1), UP, (HR[0] - RW / 2, HR[1]), "one")                    # a rating has exactly 1 title
link((R[0] - EW / 2, R[1]), LEFT, (HR[0], HR[1] + RH / 2), "zero_one")   # a title has 0 or 1 rating

DI = relation(13.6, 7.3, "directs")
link((tx1, 6.2), RIGHT, (DI[0] - RW / 2, DI[1]), "zero_many")
link((P[0] - EW / 2, 6.2), LEFT, (DI[0] + RW / 2, DI[1]), "zero_many")

WO = relation(13.6, 4.4, "works_on")
link((tx1, 5.8), RIGHT, (WO[0] - RW / 2, WO[1]), "zero_many")
link((P[0] - EW / 2, 5.8), LEFT, (WO[0] + RW / 2, WO[1]), "zero_many")

KA = relation(5.7, 1.8, "known_as", weak=True)
link((8.62, ty0), DOWN, (KA[0] + RW / 2, KA[1]), "one")                   # an aka has exactly 1 title
link((A[0] + EW / 2, A[1]), RIGHT, (KA[0] - RW / 2, KA[1]), "zero_many") # a title has 0..N akas

# episode_of: recursive, one line per role
EP = relation(9.5, 1.9, "episode_of")
for x, kind, role, dx in [(9.25, "zero_many", "episode", -0.48), (9.85, "one", "series", 0.42)]:
    dy = (RH / 2) * (1 - abs(x - EP[0]) / (RW / 2))
    link((x, ty0), DOWN, (x, EP[1] + dy), kind)
    ax.text(x + dx, 3.75, role, fontsize=11, style="italic", color="#555", ha="center", va="center")

# ---------------------------------------------------------------- attributes, read from the DDL
# Which ER element each table is drawn as. Columns that are foreign keys to the element's owner or
# participants are the relationship lines themselves, so they get no oval.
ROLE = {"title": T, "rating": R, "genre": G, "title_genre": CL, "person": P,
        "title_director": DI, "title_principal": WO, "episode": EP, "title_aka": A}
WEAK = {"rating", "title_aka"}
# Where each drawn attribute's oval sits (the only hand-made part).
LAYOUT = {
    "title.tconst": (5.6, 8.35), "title.title_type": (5.6, 7.7), "title.primary_title": (5.6, 7.05),
    "title.original_title": (5.6, 6.4), "title.is_adult": (5.6, 5.75), "title.start_year": (5.6, 5.1),
    "title.end_year": (5.6, 4.45), "title.runtime_minutes": (5.6, 3.8),
    "genre.genre_id": (7.0, 11.75), "genre.name": (12.0, 11.75),
    "rating.average_rating": (14.2, 11.95), "rating.num_votes": (17.3, 11.95),
    "person.nconst": (17.0, 8.0), "person.primary_name": (19.8, 7.5),
    "person.birth_year": (20.2, 5.9), "person.death_year": (19.6, 4.4),
    "title_principal.ordering": (11.8, 2.75), "title_principal.category": (13.5, 2.3),
    "title_principal.job": (15.2, 2.6), "title_principal.characters": (17.2, 3.05),
    "episode.season_number": (8.1, 0.5), "episode.episode_number": (11.3, 0.5),
    "title_aka.ordering": (1.1, 3.1), "title_aka.aka_title": (3.4, 3.25), "title_aka.region": (1.0, 0.45),
    "title_aka.language": (3.05, 0.35), "title_aka.is_original_title": (5.45, 0.45),
}
# The foreign keys the relationship lines above stand for.
DRAWN_FKS = {"rating.tconst", "title_genre.tconst", "title_genre.genre_id", "title_director.tconst",
             "title_director.nconst", "title_principal.tconst", "title_principal.nconst",
             "episode.tconst", "episode.parent_tconst", "title_aka.tconst"}


def read_schema(path):
    """{table: [(column, primary_key, nullable, foreign_key)]} from the CREATE TABLE statements."""
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    from schema_ddl import read_schema as ddl
    return {t: [(c["name"], c["pk"], c["nullable"], c["ref"] is not None) for c in cols]
            for t, cols in ddl(path).items()}


SCHEMA_SQL = OUT.parent.parent / "sql" / "01_schema.sql"
tables = read_schema(SCHEMA_SQL)
assert set(tables) == set(ROLE), f"tables in SQL {sorted(tables)} != drawn {sorted(ROLE)}"
fks = {f"{t}.{c}" for t, cols in tables.items() for c, _, _, fk in cols if fk}
assert fks == DRAWN_FKS, f"foreign keys in SQL not drawn: {sorted(fks - DRAWN_FKS)}, drawn but gone: {sorted(DRAWN_FKS - fks)}"
for t, cols in tables.items():
    for col, pk, nullable, fk in cols:
        if fk:
            continue                                      # shown as a relationship line
        key = f"{t}.{col}"
        assert key in LAYOUT, f"column {key} from {SCHEMA_SQL.name} has no place in the diagram (add it to LAYOUT)"
        partial = t in WEAK and pk                        # key only together with the owner's key
        attr(ROLE[t], *LAYOUT[key], col, key=pk and not partial and t in ("title", "genre", "person"),
             partial=partial, optional=nullable and not pk)
assert all(k.split(".")[0] in tables and any(c[0] == k.split(".")[1] for c in tables[k.split(".")[0]])
           for k in LAYOUT), "LAYOUT names a column that is not in the SQL"

fig.tight_layout(pad=0.2)
fig.savefig(OUT, dpi=150, facecolor="white")
print("saved", OUT)
