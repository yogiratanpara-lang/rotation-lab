"""Fetch the pinned Lahman source files and prepare only the columns used."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

REVISION = "1dcc2bf5f955cc1224a3e1307256e1fe86b68dae"
BLOBS = {
    "Pitching": "ac6b6b40c429e20bb0a694bfe40f6e340a7747cb",
    "People": "2f9c1fb20199330ba70d057be8d98f92db546ade",
}


def source(name):
    path = f"https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/{REVISION}/csv/Lahman/{name}.csv"
    with urlopen(path, timeout=90) as response:
        raw = response.read()
    sha = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
    if sha != BLOBS[name]:
        raise ValueError(f"Source verification failed: {name} ({sha})")
    return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    keys = ("playerID","yearID","stint","teamID","G","GS","IPouts","ER","HR","BB","SO","HBP")
    pitching = [r for r in source("Pitching") if int(r["yearID"]) >= 1998 and r["lgID"] in ("AL","NL")]
    known = {r["playerID"] for r in pitching}
    people = [r for r in source("People") if r["playerID"] in known]
    with (folder/"pitching.csv").open("w", newline="") as output:
        csv.writer(output).writerows([r[k] for k in keys] for r in pitching)
    with (folder/"people.jsonl").open("w",encoding="utf-8") as output:
        for r in people:
            output.write(json.dumps([r[k] for k in ("playerID","birthYear","nameFirst","nameLast")])+"\n")
    print(f"Prepared {len(pitching):,} pitching stints and {len(people):,} pitchers.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path,nargs="?",default=Path("data"))
    fetch(parser.parse_args().out)
