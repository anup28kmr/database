"""Pre-filter the raw IMDb files to the project subset before loading.

Keep rule (same as sql/03_load.sql):
    K = titles with >= MIN_VOTES votes
      ∪ episodes whose parent series is in K
      ∪ parent series of episodes in K
People are kept if they appear in title.principals or title.crew.directors of a kept title.

Reads  data/*.tsv.gz  ->  writes data/filtered/*.tsv  (header kept, rows unchanged).
"""
import gzip
import pathlib
import sys
import time

MIN_VOTES = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data"
OUT = RAW / "filtered"
OUT.mkdir(parents=True, exist_ok=True)


def rows(name):
    with gzip.open(RAW / name, "rt", encoding="utf-8", newline="\n") as f:
        header = f.readline()
        yield header
        for line in f:
            yield line


def skip_header(it):
    next(it)
    return it


def filter_file(name, keep_fn):
    start = time.time()
    it = rows(name)
    header = next(it)
    kept = total = 0
    with open(OUT / name.removesuffix(".gz"), "w", encoding="utf-8", newline="\n") as out:
        out.write(header)
        for line in it:
            total += 1
            if keep_fn(line.split("\t", 6)):
                out.write(line)
                kept += 1
    print(f"{name:26} {kept:>11,} / {total:>11,} rows kept  ({time.time() - start:.0f}s)", flush=True)


# 1. titles with enough votes
keep = set()
for line in skip_header(rows("title.ratings.tsv.gz")):
    tconst, _, votes = line.rstrip("\n").split("\t")
    if int(votes) >= MIN_VOTES:
        keep.add(tconst)
print(f"rated titles with >= {MIN_VOTES} votes: {len(keep):,}")

# 2. episodes of kept series + parents of kept episodes
rated = frozenset(keep)
for line in skip_header(rows("title.episode.tsv.gz")):
    tconst, parent = line.split("\t", 2)[:2]
    if parent in rated:
        keep.add(tconst)
    if tconst in rated:
        keep.add(parent)
print(f"kept titles incl. episodes/series: {len(keep):,}")

# 3. title-keyed files
filter_file("title.basics.tsv.gz", lambda c: c[0] in keep)
filter_file("title.ratings.tsv.gz", lambda c: c[0] in keep)
filter_file("title.episode.tsv.gz", lambda c: c[0] in keep or c[1] in keep)
filter_file("title.akas.tsv.gz", lambda c: c[0] in keep)

people = set()


def principal(c):
    if c[0] in keep:
        people.add(c[2])
        return True
    return False


def crew(c):
    if c[0] in keep:
        if c[1] != "\\N":
            people.update(c[1].split(","))
        return True
    return False


filter_file("title.principals.tsv.gz", principal)
filter_file("title.crew.tsv.gz", crew)
print(f"kept people: {len(people):,}")
filter_file("name.basics.tsv.gz", lambda c: c[0] in people)
print("done ->", OUT)
