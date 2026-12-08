"""Draw PostgreSQL query plans as left-to-right trees with their relational algebra operator.

Reads the queries from sql/04_queries.sql (blocks introduced by \\echo lines), runs
EXPLAIN (ANALYZE, FORMAT JSON) for the selected ones and saves docs/plans/<key>.png.
Also writes docs/plans/plans.json with a compact summary (operators, timings) for the report.

Usage: python scripts/plan_figures.py            (database from docker-compose.yml must be up)
"""
import json
import os
import pathlib
import re
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "plans"
PSQL = os.environ.get("PSQL", r"C:\Program Files\PostgreSQL\18\bin\psql.exe")
ENV = {**os.environ, "PGHOST": "localhost", "PGPORT": os.environ.get("PGPORT", "5433"),
       "PGUSER": "postgres", "PGDATABASE": "imdb",
       "PGPASSWORD": os.environ.get("PGPASSWORD", "imdb_project"), "PGCLIENTENCODING": "UTF8"}

# key -> regex matched against the \echo label of the block in 04_queries.sql
SELECT = {
    "b3": r"^--- B3", "q1": r"^=== Q1:", "q2": r"^=== Q2:", "q3": r"^=== Q3:", "q4": r"^=== Q4:",
    "q5": r"^=== Q5:", "q5_except": r"^--- Q5 version B", "q5_having": r"^--- Q5 version C",
    "q6": r"^=== Q6:", "q6_join": r"^--- Q6 version B", "q7": r"^=== Q7:", "q7_distinct_on": r"^--- Q7 version B",
    "q8": r"^=== Q8:", "q9": r"^=== Q9:", "q9_correlated": r"^--- Q9 version B", "q9_window": r"^--- Q9 version C",
    "q10": r"^=== Q10:", "q10_lateral": r"^--- Q10 version B",
}


def blocks():
    text = (ROOT / "sql" / "04_queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^\\echo '(.*)'\s*$", text, flags=re.M)
    for label, body in zip(parts[1::2], parts[2::2]):
        sql = "\n".join(l for l in body.splitlines() if not l.strip().startswith("--")).strip()
        sql = sql.split(";")[0].strip()
        if sql:
            yield label, sql


def explain(sql):
    cmd = [PSQL, "-X", "-q", "-tA", "-c", "SET statement_timeout = '300s'",
           "-c", f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}"]
    out = subprocess.run(cmd, env=ENV, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)[0]


# ---------------------------------------------------------------- RA mapping (Lecture 7 notation, v2)
# Only operators of Lecture 7 get a symbol: σ π ⋈ ∪ ∩ − and the grouping extension γ.
# An anti-join (NOT EXISTS) computes a set difference, so it is labelled −; a DISTINCT (Unique)
# is a projection π (set semantics). Sort, Limit, window functions and outer joins have no
# RA operator in the lecture and get no symbol.
NO_RA = ""


def ra_symbol(n):
    t = n["Node Type"]
    jt = n.get("Join Type", "Inner")
    if t in ("Hash Join", "Merge Join", "Nested Loop"):
        return {"Inner": "⋈", "Anti": "−", "Semi": "⋈"}.get(jt, NO_RA)
    if t in ("Seq Scan", "Index Scan", "Index Only Scan", "Bitmap Heap Scan", "Bitmap Index Scan"):
        return "σ" if ("Filter" in n or "Index Cond" in n or "Recheck Cond" in n) else NO_RA
    if t in ("Aggregate", "HashAggregate", "GroupAggregate"):
        return "γ"
    if t == "Unique":
        return "π"
    if t in ("SetOp", "HashSetOp"):
        cmd = n.get("Command", "")
        return "∩" if "Intersect" in cmd else "−" if "Except" in cmd else "∪"
    if t in ("Append", "Merge Append"):
        return "∪"
    return NO_RA


def node_color(n):
    t = n["Node Type"]
    if t in ("Hash Join", "Merge Join", "Nested Loop"):
        return "#ffd9d9" if n.get("Join Type") == "Anti" else "#d9e7ff"
    if "Scan" in t and t not in ("Subquery Scan", "CTE Scan", "Function Scan"):
        return "#e3f4e1" if ra_symbol(n) == "σ" else "#eef0f3"
    if t in ("Aggregate", "HashAggregate", "GroupAggregate", "WindowAgg"):
        return "#f3e3fb"
    if t in ("Sort", "Incremental Sort", "Limit", "Unique"):
        return "#fff4cc"
    if t in ("SetOp", "HashSetOp", "Append", "Merge Append"):
        return "#ffe0f0"
    return "#f5f5f5"


def label(n):
    t = n["Node Type"]
    if n.get("Join Type") and t in ("Hash Join", "Merge Join", "Nested Loop") and n["Join Type"] != "Inner":
        t = f"{t} ({n['Join Type']})"
    if t in ("SetOp", "HashSetOp"):
        t = f"{t} {n.get('Command', '')}"
    if t == "Aggregate" and n.get("Strategy"):
        t = {"Hashed": "HashAggregate", "Sorted": "GroupAggregate", "Plain": "Aggregate"}.get(n["Strategy"], t)
    rel = n.get("Relation Name") or n.get("CTE Name") or n.get("Alias") if "Scan" in n["Node Type"] else None
    sub = n.get("Parent Relationship")
    lines = [t]
    if rel:
        lines.append(rel)
    if n.get("Index Name"):
        lines.append(f"idx: {n['Index Name']}")
    rows = n.get("Actual Rows")
    loops = n.get("Actual Loops", 1)
    if rows is not None:
        lines.append(f"rows {int(rows):,}" + (f" × {loops:,} loops" if loops and loops > 1 else ""))
    if sub in ("SubPlan", "InitPlan"):
        lines.insert(0, f"[{n.get('Subplan Name', sub)}]")
    return lines


# ---------------------------------------------------------------- drawing
def layout(node, depth=0, nodes=None, edges=None, counter=None):
    """Assign (depth, y) to nodes; leaves get consecutive y slots."""
    if nodes is None:
        nodes, edges = [], []
    if counter is None:
        counter = [0]
    kids = node.get("Plans", [])
    child_ids = [layout(k, depth + 1, nodes, edges, counter) for k in kids]
    if child_ids:
        y = sum(nodes[c]["y"] for c in child_ids) / len(child_ids)
    else:
        y = counter[0]
        counter[0] += 1
    nid = len(nodes)
    nodes.append({"depth": depth, "y": y, "node": node})
    edges.extend((c, nid) for c in child_ids)
    return nid


def draw(key, title, plan):
    nodes, edges = [], []
    layout(plan["Plan"], nodes=nodes, edges=edges)
    max_depth = max(n["depth"] for n in nodes)
    max_y = max(n["y"] for n in nodes)
    W, H, GX, GY = 2.5, 1.0, 0.8, 0.35
    fig_w = (max_depth + 1) * (W + GX) + 0.6
    fig_h = (max_y + 1) * (H + GY) + 1.0
    fig, ax = plt.subplots(figsize=(max(fig_w, 7), max(fig_h, 2.4)))
    ax.set_xlim(-0.3, fig_w)
    ax.set_ylim(-0.4, fig_h)
    ax.axis("off")

    def pos(n):  # leaves on the left, root on the right
        x = (max_depth - n["depth"]) * (W + GX) + 0.2
        y = fig_h - 1.0 - n["y"] * (H + GY) - H
        return x, y

    for c, p in edges:
        (x1, y1), (x2, y2) = pos(nodes[c]), pos(nodes[p])
        ax.annotate("", xy=(x2, y2 + H / 2), xytext=(x1 + W, y1 + H / 2),
                    arrowprops=dict(arrowstyle="-|>", color="#555", lw=1.1,
                                    connectionstyle="angle3,angleA=0,angleB=90" if abs(y1 - y2) > 0.01 else "arc3"))
    for n in nodes:
        x, y = pos(n)
        sym = ra_symbol(n["node"])
        ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc=node_color(n["node"]), ec="#3a4660", lw=1.1))
        if sym:
            ax.text(x + W - 0.12, y + H - 0.2, sym, ha="right", va="center", fontsize=14,
                    fontweight="bold", color="#8a1c1c", family="DejaVu Sans")
        lines = label(n["node"])
        ax.text(x + 0.1, y + H - 0.2, lines[0], ha="left", va="center", fontsize=8.2, fontweight="bold")
        for i, l in enumerate(lines[1:4]):
            ax.text(x + 0.1, y + H - 0.44 - i * 0.2, l, ha="left", va="center", fontsize=7.4, color="#333")
    ax.text(0.2, fig_h - 0.35, f"{title}   —   execution {plan['Execution Time']:.1f} ms",
            fontsize=10, fontweight="bold", color="#1d2330")
    fig.tight_layout()
    fig.savefig(OUT / f"{key}.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- compact (report) version
PLUMBING = {"Hash", "Gather", "Gather Merge", "Memoize", "Materialize", "Result", "Subquery Scan",
            "Bitmap Index Scan"}


def collapse(node):
    """Return a simplified copy: plumbing nodes are replaced by their children."""
    kids = []
    for k in node.get("Plans", []):
        kids.extend(collapse(k))
    if node["Node Type"] in PLUMBING and node.get("Parent Relationship") not in ("SubPlan", "InitPlan"):
        if node["Node Type"] == "Bitmap Index Scan":
            return []          # its index name is shown on the Bitmap Heap Scan
        return kids
    copy = {k: v for k, v in node.items() if k != "Plans"}
    if node["Node Type"] == "Bitmap Heap Scan":
        idx = [k.get("Index Name") for k in node.get("Plans", []) if k.get("Index Name")]
        if idx:
            copy["Index Name"] = idx[0]
    copy["Plans"] = kids
    return [copy]


def short_label(n):
    t = n["Node Type"].replace("Bitmap Heap Scan", "Bitmap Scan").replace("Index Only Scan", "Index-only Scan")
    if t == "Aggregate" and n.get("Strategy"):
        t = {"Hashed": "HashAggregate", "Sorted": "GroupAggregate"}.get(n["Strategy"], t)
    if t in ("SetOp", "HashSetOp"):
        t = f"SetOp {n.get('Command', '')}"
    if n.get("Join Type") not in (None, "Inner") and "Join" in t or (n.get("Join Type") not in (None, "Inner") and t == "Nested Loop"):
        t = f"{t} {n['Join Type']}"
    if n.get("Parent Relationship") in ("SubPlan", "InitPlan"):
        t = f"{n.get('Subplan Name', 'SubPlan')}: {t}"
    lines = [t]
    rel = n.get("Relation Name") or (n.get("CTE Name") if "Scan" in n["Node Type"] else None)
    if rel:
        lines.append(rel + (f" ({n['Index Name']})" if n.get("Index Name") else ""))
    rows, loops = n.get("Actual Rows"), n.get("Actual Loops", 1)
    if rows is not None:
        lines.append(f"{int(rows):,} rows" + (f" ×{loops:,}" if loops and loops > 1 else ""))
    return lines


def draw_compact(key, title, plan):
    root = collapse(plan["Plan"])[0]
    nodes, edges = [], []
    layout(root, nodes=nodes, edges=edges)          # "y" = leaf slot -> used as x here
    max_depth = max(n["depth"] for n in nodes)
    slots = max(n["y"] for n in nodes) + 1
    W, H, GX, GY = 2.0, 0.62, 0.16, 0.32
    fig_w = slots * (W + GX) + 0.2
    fig_h = (max_depth + 1) * (H + GY) + 0.45
    fig, ax = plt.subplots(figsize=(max(fig_w, 4.5), fig_h))
    ax.set_xlim(0, max(fig_w, 4.5))
    ax.set_ylim(0, fig_h)
    ax.axis("off")

    def pos(n):  # root on top, leaves at the bottom
        return 0.1 + n["y"] * (W + GX), fig_h - 0.45 - (n["depth"] + 1) * (H + GY) + GY

    for c, p in edges:
        (x1, y1), (x2, y2) = pos(nodes[c]), pos(nodes[p])
        ax.annotate("", xy=(x2 + W / 2, y2), xytext=(x1 + W / 2, y1 + H),
                    arrowprops=dict(arrowstyle="-|>", color="#666", lw=0.9, shrinkA=0, shrinkB=0))
    for n in nodes:
        x, y = pos(n)
        sym = ra_symbol(n["node"])
        ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.01,rounding_size=0.05",
                                    fc=node_color(n["node"]), ec="#3a4660", lw=0.8))
        if sym:
            ax.text(x + W - 0.06, y + H - 0.14, sym, ha="right", va="center", fontsize=10,
                    fontweight="bold", color="#8a1c1c")
        lines = short_label(n["node"])
        ax.text(x + 0.06, y + H - 0.14, lines[0], ha="left", va="center", fontsize=6.3, fontweight="bold")
        for i, l in enumerate(lines[1:3]):
            ax.text(x + 0.06, y + H - 0.32 - i * 0.16, l, ha="left", va="center", fontsize=5.8, color="#333")
    ax.text(0.1, fig_h - 0.2, f"{title}  ({plan['Execution Time']:.0f} ms)", fontsize=7.5,
            fontweight="bold", color="#1d2330", va="center")
    fig.savefig(OUT / "compact" / f"{key}.png", dpi=220, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def operators(node, acc=None):
    acc = [] if acc is None else acc
    acc.append(node["Node Type"] + (f" ({node['Join Type']})" if node.get("Join Type") not in (None, "Inner") else ""))
    for k in node.get("Plans", []):
        operators(k, acc)
    return acc


REUSE = "--reuse" in os.sys.argv   # redraw from saved docs/plans/raw/*.json without the database


def main():
    for d in (OUT, OUT / "compact", OUT / "raw"):
        d.mkdir(parents=True, exist_ok=True)
    summary = {}
    found = dict(blocks())
    for key, pattern in SELECT.items():
        match = [(lbl, sql) for lbl, sql in found.items() if re.search(pattern, lbl)]
        if not match:
            print("!! no block for", key)
            continue
        lbl, sql = match[0]
        raw = OUT / "raw" / f"{key}.json"
        if REUSE and raw.exists():
            plan = json.loads(raw.read_text(encoding="utf-8"))
        else:
            plan = explain(sql)
            raw.write_text(json.dumps(plan, indent=1), encoding="utf-8")
        title = lbl.strip("=- ").split(" ---")[0]
        draw(key, title, plan)
        draw_compact(key, key.upper().replace("_", " · "), plan)
        summary[key] = {"label": lbl, "execution_ms": round(plan["Execution Time"], 1),
                        "planning_ms": round(plan["Planning Time"], 1),
                        "operators": operators(plan["Plan"])}
        print(f"{key:15} {plan['Execution Time']:10.1f} ms  -> docs/plans/{key}.png")
    (OUT / "plans.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
