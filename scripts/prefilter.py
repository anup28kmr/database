"""Pre-filter the raw IMDb files to the project subset before loading.

Keep rule (same as sql/03_load.sql):
    K = titles with >= MIN_VOTES votes
      ∪ episodes whose parent series is in K
      ∪ parent series of episodes in K
People are kept if they appear in title.principals or title.crew.directors of a kept title.

Usage:  python scripts/prefilter.py [MIN_VOTES]     (default 1000; run_all.sh --quick uses 50000)
Reads  data/*.tsv.gz  ->  writes data/filtered/*.tsv  (header kept, rows unchanged).

The files are read as bytes and only the leading columns of each line are split off,
which is several times faster than decoding and splitting every line in full.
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
TAB = b"\t"
BUF = 16 * 1024 * 1024


def open_raw(name):
    return gzip.open(RAW / name, "rb")


def filter_file(name, keep_fn):
    """Copy the header and every line for which keep_fn(line) is true."""
    start = time.time()
    kept = total = 0
    with open_raw(name) as f, open(OUT / name.removesuffix(".gz"), "wb", buffering=BUF) as out:
        out.write(f.readline())
        for line in f:
            total += 1
            if keep_fn(line):
                out.write(line)
                kept += 1
    print(f"{name:26} {kept:>11,} / {total:>11,} rows kept  ({time.time() - start:.0f}s)", flush=True)


def first(line):
    return line[:line.index(TAB)]


# 1. titles with enough votes
keep = set()
with open_raw("title.ratings.tsv.gz") as f:
    f.readline()
    for line in f:
        tconst, _, votes = line.rstrip(b"\n").split(TAB)
        if int(votes) >= MIN_VOTES:
            keep.add(tconst)
print(f"rated titles with >= {MIN_VOTES} votes: {len(keep):,}")

# 2. episodes of kept series + parents of kept episodes
rated = frozenset(keep)
with open_raw("title.episode.tsv.gz") as f:
    f.readline()
    for line in f:
        tconst, parent = line.split(TAB, 2)[:2]
        if parent in rated:
            keep.add(tconst)
        if tconst in rated:
            keep.add(parent)
print(f"kept titles incl. episodes/series: {len(keep):,}")

# 3. title-keyed files
filter_file("title.basics.tsv.gz", lambda l: first(l) in keep)
filter_file("title.ratings.tsv.gz", lambda l: first(l) in keep)
filter_file("title.episode.tsv.gz", lambda l: (c := l.split(TAB, 2))[0] in keep or c[1] in keep)
filter_file("title.akas.tsv.gz", lambda l: first(l) in keep)

people = set()


def principal(line):
    if first(line) in keep:
        people.add(line.split(TAB, 3)[2])
        return True
    return False


def crew(line):
    if first(line) in keep:
        directors = line.split(TAB, 2)[1]
        if directors != b"\\N":
            people.update(directors.split(b","))
        return True
    return False


filter_file("title.principals.tsv.gz", principal)
filter_file("title.crew.tsv.gz", crew)
print(f"kept people: {len(people):,}")
filter_file("name.basics.tsv.gz", lambda l: first(l) in people)
print("done ->", OUT)
