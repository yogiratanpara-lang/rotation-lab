# Rotation Lab interview notes

**Résumé bullet**

Built an MLB pitcher scouting model that forecasts next-season workload and ERA improvement. Reduced Brier score 4.3% versus an ERA, workload, and role baseline across 1,393 held-out pitcher-seasons and surfaced 61 breakouts across four 25-pitcher shortlists versus 46 for the baseline.

**Walkthrough**

The question was which pitchers deserve a closer look when a scout has time to review only 25 names. Predicting ERA improvements only among pitchers who returned would leave out an important risk. Rotation Lab first predicts whether they pitch enough innings, then predicts improvement conditional on that workload. Historical backtests compare both forecast accuracy and how many names a scout would have found at the same review capacity.

**Discuss**

- Why aggregate stints by pitcher and year before calculating the rates?
- Why keep low-workload and absent pitchers in the evaluation?
- Why do results cluster by pitcher in the bootstrap?
- Where are the probabilities miscalibrated, and how might you recalibrate using a separate validation period?
- How could you adjust the target to separate genuine improvement from regression toward the mean?

Codex helped produce the implementation. Run the pipeline and review the model before using the bullet. Describe the decisions and verification you personally handled.
