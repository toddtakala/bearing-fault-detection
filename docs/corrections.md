# Corrections and additions, January 1, 2027

After the results were in, the study was gone over from the side of engineering standards, measurement, mechanical, reliability and cost engineering, statistics and machine learning.
No number published earlier was found wrong except where a page says so. Several conclusions were too strong, and some things that matter were not said. The pages are corrected, and
this one holds what was added. **All of it was worked out after seeing the results,** and nothing is adjusted for the number of comparisons.

Code: `scripts/failure_modes.py`, `scripts/economics.py`, `scripts/risk_auc.py`. Tests: `tests/test_failure_modes.py`, `tests/test_economics.py`, `tests/test_risk_auc.py`.

## What was too strong

| It said | It is |
|---|---|
| Overall vibration is hard to beat | It did as well as anything tried. The rivals were not tuned ([detection.md](detection.md)) |
| The confirmed alarm is the safer bet | The two cost about the same, and its narrower interval depends on how the start of damage is judged ([decision.md](decision.md)) |
| Both Ferrara predictions held | They did, but an alarm with no skill would nearly always have passed the first ([fourth-rig.md](fourth-rig.md)) |
| A limit chosen on bearings left out costs 33% on XJTU-SY and 23% on IMS | With the whole rig left out, the limits are ×1.75, ×1.4 and ×2.5 on XJTU-SY, IMS and FEMTO, and the costs 33%, 34% and 75% (`cost_limits.csv`) |
| The mill alarm caught 6 of 10 | It did, but in the seven cases with a second bearing it was on for the faulty one in five, and for the other one in the same five ([in-service.md](in-service.md)) |
| A fault-line rule holds on new bearings where a classifier falls | A classifier on signal shape falls. Logistic regression on the same fault lines does as well as the rule on new Paderborn bearings, 82% against 80% ([diagnosis.md](diagnosis.md)) |

## Two of the rigs overload their bearings

| Rig | Load, share of the dynamic rating | Rated L10 life | Lives in the tests |
|---|---|---|---|
| XJTU-SY | 0.79 to 0.94 | 9 to 14 h | 0.7 to 42 h, 12 of 15 below L10 |
| FEMTO | 1.0 to 1.25 | 6 to 9 h | medians of 1.4 to 6.6 h by load |
| Ferrara | 0.25 to 0.42 | 97 to 450 h | 42 to 470 h |

XJTU-SY uses the catalog rating for its bearing size, 12.7 kN. The other two are worked out from the bearing's dimensions by the standard formula. Bearings meant to last for years carry about a tenth
of their rating or less. So XJTU-SY and FEMTO are overload tests, and what ended them need not be what ends a bearing's life in service. Life at the lightest XJTU-SY load was about 12 times that at the
heaviest, where the standard load-life relation gives about 1.5. No rating for the IMS bearing could be confirmed.

Part of the healthy drift may also be avoidable: the baseline covers the first 100 seconds on FEMTO and 10 minutes on XJTU-SY, while a new bearing is still warming up and running in.

## Detection by the part that failed

Caught, and caught with more than 15 minutes of warning, on XJTU-SY, IMS and Ferrara (`detection_by_mode.csv`). FEMTO's failures are not described.

| Part | Failures | Overall vibration, ×1.29 | Overall vibration, ×1.75 | Impacts, ×1.3 |
|---|---|---|---|---|
| Outer race | 16 | 16, 15 | 16, 15 | 15, 15 |
| Inner race | 4 | 4, 4 | 4, 4 | 4, 4 |
| Ball or roller | 1 | 1, 1 | 1, 1 | 1, 1 |
| Cage | 2 | 1, 1 | 1, 1 | 1, 1 |
| More than one part | 2 | 2, 1 | 2, 1 | 1, 0 |

Most of the evidence is on outer race failures, the easiest to detect. Overall vibration caught all four inner race failures on the rigs and missed all three turbine faults.

## False alarms in running time

The caution's 6 false alarms on IMS are about 10 a year for each bearing (90% limits 5 to 20 at a constant rate, `false_alarm_rates.csv`). The rate was not constant: five of the six came from one test.
None, as for the confirmed alarm, still allows 5 a year. On the five healthy turbines the alarm could be judged on only 22% of the recordings, so quiet is not the same as watching.

## What the saving is worth

A share of running to failure hides the size of the saving. In planned changes over an average bearing life, before any cost of monitoring (`economics.csv`):

| | Failure costs 3 | 5 | 10 | Breaks even at | Cost at 10 if a change at short notice costs two |
|---|---|---|---|---|---|
| XJTU-SY, caution ×1.29 | 0.7 | 2.1 | 5.4 | 1.9 | 59% and not 46% |
| XJTU-SY, confirmed | 0.9 | 2.2 | 5.3 | 1.6 | 57% and not 47% |
| IMS, caution ×1.29 | −1.0 | 1.0 | 6.0 | 4.0 | 80% and not 40% |
| IMS, confirmed | 0.2 | 2.2 | 7.2 | 2.8 | 56% and not 28% |
| Ferrara, caution ×1.75 | 2.0 | 4.0 | 9.0 | 1.0 | 21% and not 10% |

On XJTU-SY at a failure cost of ten, the caution cost 78%, 46% and 16% from the heaviest load to the lightest, with five bearings each (`cost_by_load.csv`).

## Smaller additions

- **The chance of failing within the hour:** AUC 0.81, with a 90% interval of 0.68 to 0.90 over 14 bearings (`risk_auc.csv`).
- **Life shapes:** treating the two cage failures as suspensions lowers the XJTU-SY Weibull shape from 1.7 to 1.5, and FEMTO's four runs that never reached the stop level raise that rig's from 2.1 to 2.3
  (`shape_by_mode.csv`). Fifteen lives are too few to fit each kind of failure.
- **Software:** `environment.yml` lists the versions in the environment used for the heavy runs.
