"""Download the IMDb non-commercial datasets into ./data."""
import pathlib
import urllib.request

BASE = "https://datasets.imdbws.com/"
FILES = [
    "title.basics.tsv.gz",
    "title.ratings.tsv.gz",
    "title.crew.tsv.gz",
    "title.episode.tsv.gz",
    "title.principals.tsv.gz",
    "title.akas.tsv.gz",
    "name.basics.tsv.gz",
]
DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)

for name in FILES:
    target = DATA / name
    if target.exists() and target.stat().st_size > 0:
        print(f"skip {name} (exists)")
        continue
    print(f"downloading {name} ...", flush=True)
    tmp = target.with_suffix(".part")
    urllib.request.urlretrieve(BASE + name, tmp)
    tmp.rename(target)
    print(f"  {target.stat().st_size / 1e6:.1f} MB")
print("done")
