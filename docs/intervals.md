# Intervals that hold the truth as often as they say

Code: `src/bvib/intervals.py`, `scripts/check_intervals.py`, `scripts/paper_intervals.py`. Tests: `tests/test_intervals.py`. Tables:
`interval_coverage.csv`, `paper_intervals.csv`, `cost_change_by_bearing.csv`. Table numbers in the second one belong to a longer write-up of the study, which isn't
included here.

The study's 90% intervals came from resampling bearings and taking the middle 90% of the results. With 6 to 17 bearings that is too narrow. This
page measures by how much, picks better methods by simulation, and lists what changed in the main results. No estimate changed, only intervals.

## How often a "90%" interval held the truth

Samples of the study's sizes were drawn from populations whose true value is known: the study's own bearings standing in for all bearings,
and made-up ones in which failures are missed and bearings changed early at set rates. 2,000 samples a case.

| Interval for | Cases | Plain bootstrap | Method chosen | Chosen method held |
|---|---|---|---|---|
| Cost | 42 | 75% (21–90) | Bootstrap-t, widened for misses | 90% (59–100) |
| Balanced accuracy | 36 | 80% (55–88) | Student's t, one bearing all right and one all wrong added to each class | 95% (83–100) |
| Percentiles of warning time | 10 | 83% (77–89) | Order statistics | 98% (96–99) |
| Weibull shape of life | 2 | 68% (60–76) | Exact for Weibull lives | 88% (87–89) |
| Gain from a healthy reference | 8 | 83% (78–85) | Welch's t | 89% (84–92) |
| Difference in cost, two alarms | 32 | 66% (8–89) | None | best tried: 69% |

Averages, with the lowest and highest case in brackets.

- **Costs go wrong because of what the sample doesn't contain.** If no failure was missed in six, no resample has a miss either. Six out of six is
  consistent with missing up to 39%, so the interval now includes the cost at that rate. Its weak spot is the confirmed alarm on
  FEMTO (59 to 63%), for which no interval is given. For the alarms listed below, it held 88% or more.
- **Differences between alarms hang on one or two bearings,** and a sample without them says nothing about them. The bearings are named
  instead of giving an interval.

## How the methods were chosen

The rule was set before any of the study's intervals was recomputed: the narrowest method that holds 90% of the time on average, or the closest
if none does. Two choices depart from it, and both were made before seeing what they did to the results:

- **Differences in cost.** The closest method held 69%. Calling that a 90% interval would mislead, so none is given.
- **The gain from a healthy reference.** The rule picks "one right, one wrong added", which held every time and was two and a half times as wide.
  Welch's t is used, at 89%.

## What changed

| Where | Value | Was | Now |
|---|---|---|---|
| Cost of the confirmed alarm, XJTU-SY, failure costs 10 | 47% | 24–76 | 23–82 |
| The same, failure costs 5 | 57% | 36–86 | 33–94 |
| Cost of the caution, XJTU-SY, failure costs 10 | 46% | 20–108 | 21–123 |
| The same, failure costs 20 | 39% | 14–96 | 16–105 |
| Cost on FEMTO, frozen limits | 96% | 49–161 | 42–175 |
| Cost on Ferrara, ×1.75 | 10% | 10–11 | 10–46 |
| Cost on Ferrara, ×1.29 | 37% | 19–77 | 10–95 |
| Median warning, hours | 1.6 | 0.6–2.1 | 0.5–2.5 |
| 25th percentile of warning, hours | 0.5 | 0.2–1.5 | 0–1.6 |
| Accuracy of the fault-line rule, new Paderborn bearings | 80% | 72–88 | 63–85 |
| Accuracy of the shape classifier, same test | 44% | 31–56 | 31–58 |
| Weibull shape of life, all loads on one line | 0.8 | 0.7–1.1 | 0.5–1.0 |

`paper_intervals.csv` has them all.

**What still stands.** The confirmed alarm's interval stays below 100% from a failure cost of 5 upward. Both Ferrara predictions held, and both costs stay under
100%. On new Paderborn bearings the fault-line rule and the shape classifier still don't overlap. This page also said that lives still show no wear-out age.
That was wrong: the fit mixed three loads ([decision.md](decision.md#do-these-bearings-wear-out)).

**What got weaker.** The caution's interval still passes 100% when a failure costs 20; before, it stopped there. The Ferrara cost of 10% could be as high as 46%. The
savings from the cost-chosen limit on XJTU-SY and IMS no longer carry an interval that excludes zero.

## Limits

- The chosen methods were tested on populations like this study's own. A real machine can differ.
- The alarm limits are taken as given, though some were learned on the same rig with the scored bearing left out.
- Bearings are treated as independent. The four on an IMS test shared a shaft and a life.
- Other intervals in the documents keep the plain bootstrap, and say so. The remaining-life forecasts are not
  affected: their intervals are predictions, and how often they held was measured directly.
