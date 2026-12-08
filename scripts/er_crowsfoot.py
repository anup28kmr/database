"""ER diagram in crow's-foot notation -> docs/er_crowsfoot.png (Figure 2 of the report).

Drawn from sql/01_schema.sql (schema_ddl.py): each table's columns and their PK / FK / UQ markers,
and one line per foreign key, starting at the foreign-key row of the referencing table. The line
ends follow from the DDL too: at the referenced table "exactly one" (the foreign key is NOT NULL),
at the referencing table "zero or one" if the foreign key is unique on its own (its whole primary
key, or UNIQUE), else "zero or many". Only table positions and line routes are placed by hand.
Relationship names match the Chen diagram (er_chen.py). No legend: its readers know the notation."""
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from schema_ddl import SCHEMA_SQL, read_schema  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "er_crowsfoot.png"
INK, HEADC, ENT, REL, KEYC, LINE = "#1d1d22", "#2b3a55", "#e8eef9", "#f3ecfa", "#b03a2e", "#333333"
W, ROW, HEAD = 3.4, 0.38, 0.5

SCHEMA = read_schema()
# table: (x, top_y, kind)   kind: "entity" | "rel" (a table that stores a relationship, drawn purple)
PLACE = {
    "title":           (7.0, 8.0, "entity"),
    "rating":          (0.6, 10.6, "entity"),
    "episode":         (0.6, 7.6, "rel"),
    "title_aka":       (0.6, 4.3, "entity"),
    "title_genre":     (7.0, 10.9, "rel"),
    "genre":           (13.4, 10.9, "entity"),
    "title_director":  (13.4, 7.6, "rel"),
    "person":          (13.4, 4.6, "entity"),
    "title_principal": (7.0, 3.2, "rel"),
}
assert set(PLACE) == set(SCHEMA), f"tables in {SCHEMA_SQL.name} {sorted(SCHEMA)} != placed {sorted(PLACE)}"

fig, ax = plt.subplots(figsize=(17.6, 10.85))
ax.set_xlim(0, 17.6); ax.set_ylim(0.25, 11.1); ax.set_aspect("equal"); ax.axis("off")


def cols(t):
    return SCHEMA[t]


def col(t, name):
    return next(c for c in SCHEMA[t] if c["name"] == name)


def key_label(c):
    return ",".join(k for k, on in (("PK", c["pk"]), ("FK", c["ref"]), ("UQ", c["unique"] and not c["pk"])) if on)


def height(t):
    return HEAD + ROW * len(cols(t))


def row_y(t, name):
    i = [c["name"] for c in cols(t)].index(name)
    return PLACE[t][1] - HEAD - ROW * (i + 0.5)


def edge(t, side, name=None):
    """Point on a table's edge: l/r at a column's row, t/b at the centre."""
    x, top, _ = PLACE[t]
    if side in "lr":
        return (x if side == "l" else x + W, row_y(t, name))
    return (x + W / 2, top if side == "t" else top - height(t))


def draw_table(t):
    x, top, kind = PLACE[t]
    h = height(t)
    ax.add_patch(Rectangle((x, top - h), W, h, fc=REL if kind == "rel" else ENT, ec=HEADC, lw=1.6, zorder=3))
    ax.add_patch(Rectangle((x, top - HEAD), W, HEAD, fc=HEADC, ec=HEADC, lw=1.6, zorder=3))
    ax.text(x + W / 2, top - HEAD / 2, t.upper(), ha="center", va="center", color="white",
            fontsize=12, fontweight="bold", zorder=4)
    for c in cols(t):
        y, key = row_y(t, c["name"]), key_label(c)
        ax.text(x + 0.15, y, key, fontsize=8.5, color=KEYC, va="center", fontweight="bold", zorder=4)
        ax.text(x + 0.95, y, c["name"], fontsize=10.5, va="center", zorder=4,
                fontweight="bold" if c["pk"] else "normal", style="italic" if key == "FK" else "normal")


def glyph(p, q, kind):
    """Crow's-foot end symbol at point p, on the segment towards q."""
    (px, py), (qx, qy) = p, q
    L = ((qx - px) ** 2 + (qy - py) ** 2) ** 0.5
    ux, uy = (qx - px) / L, (qy - py) / L
    nx, ny = -uy, ux

    def at(d, s=0.0):
        return (px + ux * d + nx * s, py + uy * d + ny * s)

    def bar(d):
        a, b = at(d, 0.16), at(d, -0.16)
        ax.plot([a[0], b[0]], [a[1], b[1]], color=LINE, lw=1.6, zorder=2)

    def ring(d):
        ax.add_patch(Circle(at(d), 0.09, fc="white", ec=LINE, lw=1.5, zorder=3))

    if kind == "one":            # exactly one  ||
        bar(0.16); bar(0.30)
    elif kind == "zero_one":     # zero or one  o|
        bar(0.18); ring(0.42)
    elif kind == "zero_many":    # zero or many o<
        tip = at(0.34)
        for s in (0.18, 0, -0.18):
            e = at(0, s)
            ax.plot([tip[0], e[0]], [tip[1], e[1]], color=LINE, lw=1.6, zorder=2)
        ring(0.52)


def ends(fk):
    """Line-end symbols (at the referencing table, at the referenced table) from the DDL."""
    t, c = fk.split(".")
    column = col(t, c)
    pk_cols = [x["name"] for x in cols(t) if x["pk"]]
    alone_unique = column["unique"] or pk_cols == [c]
    return ("zero_one" if alone_unique else "zero_many"), ("zero_one" if column["nullable"] else "one")


def connect(points, fk, label, label_seg=None, label_off=(0, 0.2)):
    """Line for foreign key fk ("table.column") through points, from the referencing table."""
    start, end = ends(fk)
    xs, ys = zip(*points)
    ax.plot(xs, ys, color=LINE, lw=1.6, zorder=1, solid_joinstyle="miter")
    glyph(points[0], points[1], start)
    glyph(points[-1], points[-2], end)
    if label_seg is None:
        segs = [(abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1]), i)
                for i in range(len(points) - 1)]
        label_seg = max(segs)[1]
    (ax_, ay), (bx, by) = points[label_seg], points[label_seg + 1]
    ax.text((ax_ + bx) / 2 + label_off[0], (ay + by) / 2 + label_off[1], label, fontsize=10, style="italic",
            color="#444", ha="center", va="center", zorder=5,
            bbox=dict(fc="white", ec="none", pad=1.5, alpha=0.9))
    drawn.append(fk)


def elbow_h(p, q, mx):
    """Horizontal - vertical - horizontal route from p to q via x = mx."""
    return [p, (mx, p[1]), (mx, q[1]), q]


for t in PLACE:
    draw_table(t)

drawn = []
# Routes (hand-placed). Each starts at the referencing table and ends at the referenced one.
p, q = edge("rating", "r", "tconst"), edge("title", "l", "tconst")
connect(elbow_h(p, q, 5.4), "rating.tconst", "has_rating", label_seg=1, label_off=(-0.75, 0))
p = edge("episode", "r", "tconst")
connect([p, (7.0, p[1])], "episode.tconst", "episode_of  (is episode)")
p = edge("episode", "r", "parent_tconst")
connect([p, (7.0, p[1])], "episode.parent_tconst", "episode_of  (series has episodes)", label_off=(0, -0.2))
p, q = edge("title_aka", "r", "tconst"), (7.0, row_y("title", "end_year"))
connect(elbow_h(p, q, 5.4), "title_aka.tconst", "known_as", label_seg=1, label_off=(-0.62, 0))
connect([edge("title_genre", "b"), edge("title", "t")], "title_genre.tconst", "classified_as", label_off=(1.0, 0))
p, q = edge("title_genre", "r", "genre_id"), edge("genre", "l", "genre_id")
connect(elbow_h(p, q, 11.9), "title_genre.genre_id", "classified_as", label_seg=0, label_off=(0.1, -0.3))
p = edge("title_director", "l", "tconst")
connect([p, (10.4, p[1])], "title_director.tconst", "directs")
connect([edge("title_director", "b"), edge("person", "t")], "title_director.nconst", "directs", label_off=(0.65, 0))
connect([edge("title_principal", "t"), edge("title", "b")], "title_principal.tconst", "works_on", label_off=(0.8, 0))
p, q = edge("title_principal", "r", "nconst"), edge("person", "l", "nconst")
connect(elbow_h(p, q, 11.9), "title_principal.nconst", "works_on", label_seg=1, label_off=(0.8, 0))

fks = {f"{t}.{c['name']}" for t in SCHEMA for c in cols(t) if c["ref"]}
assert sorted(drawn) == sorted(fks), \
    f"foreign keys in {SCHEMA_SQL.name} without a line: {sorted(fks - set(drawn))}; lines for no FK: {sorted(set(drawn) - fks)}"
# every line must end at the table its foreign key references
ROUTE_TARGET = {"rating.tconst": "title", "episode.tconst": "title", "episode.parent_tconst": "title",
                "title_aka.tconst": "title", "title_genre.tconst": "title", "title_genre.genre_id": "genre",
                "title_director.tconst": "title", "title_director.nconst": "person",
                "title_principal.tconst": "title", "title_principal.nconst": "person"}
for fk in fks:
    t, c = fk.split(".")
    assert col(t, c)["ref"].split(".")[0] == ROUTE_TARGET[fk], f"{fk} references {col(t, c)['ref']}, line drawn to {ROUTE_TARGET[fk]}"

fig.tight_layout(pad=0.3)
fig.savefig(OUT, dpi=150, facecolor="white")
print("saved", OUT)
