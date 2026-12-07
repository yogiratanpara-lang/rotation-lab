# Rotation Lab

Rotation Lab is an MLB scouting board for finding pitchers who may improve next season. It ranks candidates by the chance they throw **at least 50 innings** and lower their ERA by **at least 0.50 runs**.

[Open the scouting board](https://yogiratanpara-lang.github.io/rotation-lab/) · [Benchmark data](benchmark.json) · [Interview walkthrough](INTERVIEW.md)

## Results on four held-out seasons

| Model | Brier score ↓ | Log loss ↓ |
| --- | ---: | ---: |
| Historical breakout rate | 0.16067 | 0.50201 |
| ERA, workload, and role | 0.14393 | 0.44676 |
| Full model | **0.13768** | **0.43020** |

The full model reduced Brier score by **4.3%** relative to the ERA, workload, and role baseline across **1,393 pitcher-seasons**. The paired 95% pitcher-cluster bootstrap interval for the absolute Brier difference was **−0.00976 to −0.00274**. Reviewing the top 25 names each year found **61 of 100** breakouts versus **46 of 100** for the baseline.

## How it works

1. Aggregate each pitcher's stints across clubs, computing earned run average from earned runs and outs. Eligible input seasons require 50 innings.
2. Fit two regularized logistic models. One predicts whether the pitcher reaches 50 innings next season. The second predicts ERA improvement among pitchers who reached that threshold. Multiply the probabilities to score the joint outcome.
3. Compare with a historical-rate model and a two-stage model using current ERA, workload, and starting role. The full model adds age, strikeout, walk, home run and hit-by-pitch rates, plus prior-season workload and ERA change.
4. Train on 6,541 pitcher-seasons from 1999–2018, then backtest on 2021–2024 input seasons with outcomes through 2025. Models stay frozen across the holdout. Resample pitchers, keeping their repeated holdout seasons together, for the Brier difference interval.

Keeping pitchers who disappear from MLB or fall below 50 innings in the denominator reflects the scouting decision faced at the end of the input year. The 2020 season is excluded as an input. The final-year board is a historical forecast as of the end of 2025, with outcomes unavailable in the dataset.

The model tends to be overconfident at the low end of its probability range. It uses a relative improvement threshold, which gives pitchers with higher starting ERAs more room to improve. It uses season statistics and has no park adjustments or injury information. It does not model pitch movement.

## Reproduce

[Download the full project tree](Rotation-Lab.zip) for the automated checks and the original build layout.

Python 3.9+ with no third-party packages.

```sh
python3 fetch.py data
python3 -m unittest discover -s tests -v
python3 model.py data
```

Open the included `index.html` in a browser to use the dashboard offline. The source data is the [Lahman Baseball Database](https://sabr.org/lahman-database), retrieved through [Rdatasets](https://github.com/vincentarelbundock/Rdatasets). The downloader checks both upstream Git blob hashes. The repository includes analysis outputs and fetch code. Raw source data stays in the ignored data directory.
