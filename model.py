"""Train and evaluate next-season MLB pitcher scouting models."""
import argparse
import csv
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

ROOT = Path(__file__).resolve().parent
FIELDS = ("games", "starts", "outs", "runs", "homers", "walks", "strikeouts", "hbp")


def load(directory):
    totals = defaultdict(lambda: dict.fromkeys(FIELDS, 0))
    stints = set()
    for file in sorted(directory.glob("pitch*.csv")):
        with file.open() as stream:
            for player, year, stint, team, *values in csv.reader(stream):
                key = player, int(year)
                if (*key, stint) in stints:
                    raise ValueError(f"Duplicate player-season-stint {key} {stint}")
                stints.add((*key, stint))
                for field, value in zip(FIELDS, values):
                    totals[key][field] += int(value or 0)
    people = {}
    for line in (directory / "people.jsonl").read_text().splitlines():
        player, birth, first, last = json.loads(line)
        if birth:
            people[player] = int(birth), f"{first} {last}"
    return totals, people


def era(row):
    return 27 * row["runs"] / row["outs"]


def cohort(totals, people):
    data = []
    for (player, year), now in sorted(totals.items()):
        if year < 1999 or year == 2020 or now["outs"] < 150 or player not in people:
            continue
        before = totals.get((player, year-1)) or dict.fromkeys(FIELDS, 0)
        after = totals.get((player, year+1)) or dict.fromkeys(FIELDS, 0)
        birth, name = people[player]
        current = era(now)
        age = year - birth
        workload = math.log1p(now["outs"] / 3)
        starter = now["starts"] / now["games"]
        baseline = [current, workload, starter]
        out = now["outs"]
        previous = era(before) if before["outs"] >= 75 else current
        rates = [27 * now[k] / out for k in ("strikeouts", "walks", "homers", "hbp")]
        values = baseline + [age, (age-29)**2, *rates, previous-current,
                             math.log1p(before["outs"]/3), int(before["outs"]>=75)]
        available = after["outs"] >= 150
        improved = available and era(after) <= current-.5
        data.append(dict(id=player, name=name, year=year, age=age, innings=out/3, era=current,
                         starter=starter>=.5, rates=rates, futureEra=era(after) if available else None,
                         available=int(available), improved=int(improved), base=baseline, full=values))
    return data


def sigmoid(value):
    a = math.exp(-abs(value))
    return 1/(1+a) if value >= 0 else a/(1+a)


def fit(records, columns, target):
    raw = [r[columns] for r in records]
    coordinates = list(zip(*raw))
    centers = [mean(col) for col in coordinates]
    scales = [pstdev(col) or 1 for col in coordinates]
    matrix = [[1] + [(x-c)/s for x,c,s in zip(row,centers,scales)] for row in raw]
    n = len(matrix)
    weights = [0.] * len(matrix[0])
    for _ in range(180):
        gradient = [0.] * len(weights)
        for row, record in zip(matrix, records):
            error = sigmoid(sum(a*b for a,b in zip(row,weights))) - record[target]
            for j, x in enumerate(row):
                gradient[j] += error*x
        weights = [w - .24*(g/n + (.01*w if j else 0)) for j,(w,g) in enumerate(zip(weights,gradient))]
    return dict(center=centers, scale=scales, weight=weights)


def predict(model, values):
    score = model["weight"][0] + sum((x-c)/s*w for x,c,s,w in
        zip(values, model["center"], model["scale"], model["weight"][1:]))
    return sigmoid(score)


def metrics(rows, key):
    return dict(brier=mean((r[key]-r["improved"])**2 for r in rows),
                logLoss=mean(-math.log(max(1e-12,r[key] if r["improved"] else 1-r[key])) for r in rows),
                rate=mean(r["improved"] for r in rows))


def interval(rows):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["id"]].append((r["prob"]-r["improved"])**2-(r["baseline"]-r["improved"])**2)
    groups = [(sum(vals),len(vals)) for vals in grouped.values()]
    rng = random.Random(91)
    reps = []
    for _ in range(1200):
        chosen = rng.choices(groups,k=len(groups))
        reps.append(sum(a for a,_ in chosen)/sum(b for _,b in chosen))
    reps.sort()
    return [reps[30],reps[1169]]


def train(directory):
    totals, people = load(directory)
    data = cohort(totals, people)
    last = max(year for _,year in totals)
    if last < 2025:
        raise ValueError("Expected 2025 outcomes")
    train_rows = [r for r in data if r["year"] <= 2018]
    test = [r for r in data if 2021 <= r["year"] < last]
    eligible = [r for r in train_rows if r["available"]]
    models = {}
    for feature_set in ("base","full"):
        models[feature_set] = [fit(train_rows,feature_set,"available"),fit(eligible,feature_set,"improved")]
    out = []
    for row in data:
        if row["year"] < 2021:
            continue
        availability, improvement = [predict(m,row["full"]) for m in models["full"]]
        base_a, base_i = [predict(m,row["base"]) for m in models["base"]]
        result = {k:row[k] for k in ("id","name","year","age","innings","era","starter","rates","futureEra","improved","available")}
        if row["year"] == last:
            result.update(futureEra=None,improved=None,available=None)
        result.update(prob=availability*improvement,availability=availability,
                      conditional=improvement,baseline=base_a*base_i)
        out.append(result)
    test = [r for r in out if r["year"] < last]
    rate = mean(r["improved"] for r in train_rows)
    for r in test:
        r["flat"] = rate
    seasons = []
    for year in sorted({r["year"] for r in test}):
        rows = [r for r in test if r["year"] == year]
        selected = sorted(rows,key=lambda r:r["prob"],reverse=True)[:25]
        baseline = sorted(rows,key=lambda r:r["baseline"],reverse=True)[:25]
        seasons.append(dict(year=year,n=len(rows),top=sum(r["improved"] for r in selected),
                            baseline=sum(r["improved"] for r in baseline)))
    bins = []
    for low in range(0, 100, 10):
        in_bin = [r for r in test if low <= r["prob"]*100 < low+10]
        if in_bin:
            bins.append(dict(low=low,n=len(in_bin),pred=mean(r["prob"] for r in in_bin),
                             actual=mean(r["improved"] for r in in_bin)))
    return dict(last=last,training=len(train_rows),holdout=len(test),models=models,
                metrics={k:metrics(test,k) for k in ("flat","baseline","prob")},
                interval=interval(test),seasons=seasons,bins=bins,players=out)


def write(result, output):
    output.mkdir(parents=True,exist_ok=True)
    data = json.dumps(result,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    (output/"index.html").write_text((ROOT/"dashboard.html").read_text().replace("__DATA__",data))
    summary = {k:v for k,v in result.items() if k not in ("players","models")}
    (output/"benchmark.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("--out",type=Path,default=ROOT/"docs")
    args = parser.parse_args()
    write(train(args.data),args.out)
