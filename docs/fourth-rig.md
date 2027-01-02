# A fourth rig and a machine in service: the rule, frozen before the data

Written December 31, 2026, before any file of either dataset was downloaded or opened. Results will be added below the line at
the end of this page, and nothing above it will be changed afterwards.

## Why

The limit chosen by cost ([checks.md](checks.md), sections 9 and 12) came from reading results on three rigs. The held-out version there
tests the rule on bearings it had not seen, but the idea itself came from those rigs. This page fixes the rule and two predictions, then
scores them on data the study has never used.

## The data

| | University of Ferrara | Wind turbine high-speed shaft |
|---|---|---|
| What | Six accelerated run-to-failure tests of a self-aligning double-row ball bearing (SKF 1205 ETN9), E1 to E6 | One bearing on a 2 MW wind turbine in service, which failed at the inner race |
| Recordings | 5 s at 25.6 kHz, every 5 minutes, one accelerometer. Tests stopped at a peak of 20 g | 6 s at 97,656 Hz, once a day for 50 days, with a tachometer signal |
| Source | Mendeley Data, DOI 10.17632/htk59pp5wx (part 1) and 10.17632/zz8hpyx939 (part 2). Gabrielli, Arpa, Battarra and Mucchi, 2024 | github.com/mathworks/WindTurbineHighSpeedBearingPrognosis-Data. Bechhoefer, Van Hecke and He, PHM Society conference, 2013 |
| Terms | CC BY 4.0 | CC BY-NC-SA 4.0, as listed by a third-party index. To be confirmed from the repository |
| Size | 12.05 GB compressed | about 214 MB |

Why these two: Ferrara is the public set closest in kind to the three rigs already used, with six failures. The wind turbine is one
bearing, so it can prove little, but it is the only public record found of a bearing failing on a machine in service.

## The rule, unchanged from the study

- **Indicator.** Log RMS of each recording, less the bearing's own baseline. The baseline is the median of its first 10 recordings, as on
  XJTU-SY and FEMTO.
- **Caution.** The median of the last five recordings passes the limit.
- **The limit under test: a rise of 75% (×1.75).** This is what cost chose on all three rigs at failure prices of ten and twenty.
- **Comparison limit: a rise of 29% (×1.29),** the limit the study set in advance from a false-alarm target.
- **Confirmed alarm.** The caution, and the 2–6 kHz fault line over 5.3 dB above its baseline, as published. It is scored only if the
  bearing's geometry and the shaft speed can be taken from the dataset's own documents or the maker's catalog. That source is written
  into `src/bvib/geometry.py` before any signal is read. If neither gives it, the confirmed alarm is not scored on that data.
- **Start of damage,** for false alarms: the published rule, where a flat line fitted to log RMS best turns upward. The fault-line rule
  of section 13 of checks.md is reported beside it where the fault line can be measured.
- **Caught** means at least two recordings of warning.
- **Cost.** The Phase 5 replay: a planned change costs 1, a failure 10, and a change happens 15 minutes after the alarm (three
  recordings on Ferrara). As a share of running every bearing to failure. Every Ferrara test counts as a failure.
- **Time** is counted in recordings unless the files carry usable timestamps.
- Nothing is tuned on either dataset. Anything tried after the first results is reported as after the fact.

## Predictions, on the six Ferrara tests

Each can fail.

1. **Acting on the caution at ×1.75 costs less than running to failure** (under 100%).
2. **It costs less than acting at ×1.29.**

Also reported, without a prediction: failures caught at each limit, median warning in hours and as a share of life, false alarms per
1,000 healthy recordings, healthy time spent in alarm, failures left, and the cost with a 90% interval from resampling the six
bearings. A sweep of fixed limits from ×1.1 to ×4 is drawn for description only.

Six failures cannot establish either prediction. A cost above 100% at ×1.75, or above the ×1.29 cost, would count against the rule.
Intervals will be wide either way, and the page will say so.

## The wind turbine

One bearing, so no false-alarm rate and no cost. Reported: the day of the first caution at each limit out of 50, and whether the
median of five was over the limit on each later day. The baseline is the first 10 days. The published study of this bearing found
the fault from about the middle of the record; that is a reference for reading the result and not a label used here.

## What would be reported as a failure of the rule

- The caution at ×1.75 misses more Ferrara failures than at ×1.29 and costs more.
- The caution is on for a large share of healthy running at ×1.75, as the ×1.29 limit was on FEMTO.
- The wind turbine caution comes only in the last days, or never.

---

*Results are added below this line.*

The rule above was committed to the private working repository before either dataset was downloaded. This public copy was updated afterwards,
so its own history can't show that order.

## Results: the wind turbine (December 31, 2026)

Code: `scripts/detect_windturbine.py`. Table: `reports/tables/windturbine.csv`. The repository's readme confirms the terms as
CC BY-NC-SA 4.0, so that table carries the same terms. The record has 50 recordings from March 7 to April 25, 2013.

**The caution never sounded, at either limit.** Over the 50 days the median of five rose to 1.25 times the baseline at most
(recordings 38 and 39) and stood at 1.22 on the last day. The highest single recording was 1.56 times the baseline, on the day
before the last. Neither the 29% limit nor the 75% limit was passed.

By what this page wrote beforehand, that counts as a failure of the rule: "the wind turbine caution comes only in the last days, or
never". On the one bearing here from a machine in service, an inner race fault grew to failure while overall vibration rose by
about a fifth. On XJTU-SY it rose 5 to 15 times before the end of a test, and on IMS 3 to 7 times.

- The confirmed alarm was not scored. The repository gives no bearing geometry, and none was sought elsewhere.
- This is one bearing, on a gearbox whose other vibration is in the same signal. It shows that the rule can miss, and not how often.
- Published analyses of this record use measures aimed at impacts (envelope analysis, spectral kurtosis), not overall level.

## Results: the six Ferrara tests (December 31, 2026)

Code: `scripts/extract_ferrara.py`, `detect_ferrara.py`, `fourth_rig_figure.py`. Tables: `ferrara_alarms.csv`, `ferrara_summary.csv`,
`ferrara_sweep.csv`. The six archives matched Mendeley Data's SHA-256 values. They hold 12,187 recordings, numbered without gaps, each
128,000 samples at 25.6 kHz. Lives ran from 42 to 470 hours.

**Both predictions held, and neither was demanding.** At a failure cost of ten, an alarm at a random moment of each life would also have cost less than running to failure, in 99.98% of draws and typically 20%.
A looser limit can cost more than a tighter one only by preventing fewer failures. What the test adds is no missed failure in six, no false alarm, and half the cost of a random alarm.

| Caution, six tests | Rise of 75% (under test) | Rise of 29% (set in advance) |
|---|---|---|
| Failures caught | 6 of 6 | 6 of 6 |
| Median warning | 6.3 h (4% of life) | 8.8 h (4%) |
| False alarms in 9,912 healthy recordings | 0 | 15, on 4 bearings |
| Healthy time spent in alarm | 0% | 60% |
| Bearings changed before any damage | 0 | 4 |
| Failures left | 0 | 0 |
| Cost, share of running to failure (90% interval) | **10%** (10–11) | 37% (19–77) |

1. **Acting at ×1.75 cost less than running to failure:** 10% against 100%, in every resample of the six bearings.
2. **It cost less than acting at ×1.29:** by 27 points (90% interval 9 to 67), in every resample.

![Vibration against each bearing's own baseline, on the Ferrara tests and the wind turbine](../reports/figures/23_fourth_rig.png)

- **Why 10%.** Every failure became a planned change, which costs a tenth of a failure, and the median bearing gave up about 4% of its life. One, E6, gave up 31%.
  That is close to the least this replay can cost.
- **Why ×1.29 did badly.** Healthy vibration on this rig rose slowly to 1.1 to 1.6 times the baseline before any damage, as it did on
  XJTU-SY. The 29% limit sat inside that drift on four of the six bearings.
- **The margin was not large.** The highest healthy value of the median of five was 1.59 times the baseline, on E2. A limit of ×1.5
  already gives false alarms here (1.0 per 1,000 in the sweep).
- **The confirmed alarm worked on this rig.** At ×1.29, requiring the fault line removed all 15 false alarms and cost 11% (10–13). At
  ×1.75 it changed nothing, because there were no false alarms to remove.
- **The start of damage judged from the fault line** gives the same costs. It turns the false-alarm counts to 16 on 5 bearings at
  ×1.29, and still none at ×1.75.
- **The sweep,** for description only: the caution costs under 20% at every fixed limit from ×1.4 to ×3. At ×4 it misses two failures.

**What weakens it.**

- Six bearings of one model, all failing at the outer race, on one rig. The intervals come from resampling those six.
- Damage here was slow, as on IMS: the warnings were 5 to 14 hours. The rule was not tested again on fast damage, where FEMTO showed
  that no limit helps much.
- E5's first three recordings and E6's first are near zero, before the rig was up to speed. They fall inside the 10-recording
  baseline, whose median is not moved by them.
- The first 453 recordings of E4 were taken an hour apart, as the data paper says, so its median of five spans five hours there.
- The bearing's pitch diameter is not printed in the data paper. The value used is the one that reproduces the two fault frequencies
  the paper does print.

## What the two results say together

The limit chosen by cost held on a fourth test rig, with no false alarms and every failure caught. On the one bearing from a machine
in service, the same rule never sounded at all. Both are true of the same rule. On a test rig a failing bearing is most of the
vibration, and overall level rises several times over. On a gearbox it is one source among many, and level may hardly move. A limit
on overall vibration, however it is chosen, has been shown here only on test rigs.

## Forecasts of hours left on Ferrara: the rule, written before any forecast was scored

Added December 31, 2026, after the alarm results above. The vibration curves of the six tests had been seen by then (the figure
above), so this is not blind in the way the alarm test was. No forecast had been made or scored on Ferrara when this was written.

Phase 4 found that a forecast of hours left did not carry from XJTU-SY to IMS, and that two or three failures from the same rig
helped more than 14 from another ([life.md](life.md)). Ferrara is a second chance for that finding to fail.

- **Models.** The five of Phase 4, fitted on the 14 XJTU-SY bearings exactly as they were for IMS, with nothing changed: no
  vibration, Brownian motion with drift, gamma process, Bayesian with each bearing its own rate, and gradient boosting.
- **Start.** The first caution after the start of damage at the published limit (×1.29), as on XJTU-SY and IMS, since that is where
  the models were fitted to start.
- **Inputs.** The same features as on the other rigs, from the same code, against each bearing's first 10 recordings.
- **Score.** As in Phase 4: quantile loss on log hours, how often the 90% interval holds the truth, and how far off the median is.
  Each bearing counts once.
- **Local data.** As on IMS: each model fitted on XJTU-SY only, on XJTU-SY and the other five Ferrara tests, and on the other five
  Ferrara tests only. The two-signal Bayesian model is included here, as it was there.

Expected, if the finding holds:

1. Fitted on XJTU-SY only, no model that uses vibration beats ignoring it on Ferrara.
2. For the models tried all three ways, the other five Ferrara tests alone do better than the 14 XJTU-SY bearings alone.

Either can fail, and six bearings cannot settle either.

## Results: forecasts of hours left on Ferrara (December 31, 2026)

Code: `scripts/extract_ferrara.py full`, `life_ferrara.py`. Tables: `life_ferrara.csv`, `life_ferrara_by_bearing.csv`. From the caution
to the end of the test took 5.5 to 14 hours on five bearings and 89 hours on E3.

| Model | Loss, fitted on XJTU-SY | 90% interval holds | Median off by | Loss, XJTU-SY and other Ferrara | Loss, other Ferrara only |
|---|---|---|---|---|---|
| No vibration, survival only | **0.34** | 94% | 2.8× | 0.36 | 0.48 |
| Gamma process | 0.40 | 40% | 2.2× | 0.32 | – |
| Brownian motion with drift | 0.43 | 47% | 2.6× | **0.31** | 0.35 |
| Bayesian, two signals | 0.45 | 65% | 2.9× | 0.49 | 0.57 |
| Gradient boosting | 0.46 | 39% | 2.5× | 0.34 | – |
| Bayesian, own rate | 0.60 | 62% | 3.7× | 0.61 | 0.63 |

**The first expectation held, on average.** Fitted on XJTU-SY alone, every model that uses vibration had a higher loss on Ferrara than
ignoring vibration (0.40 to 0.60 against 0.34), and claimed 90% intervals that held 39% to 65% of the time.

- The average is carried by one bearing. E3 ran 89 hours after its caution, far longer than anything on XJTU-SY, and every vibration
  model called its failure much too early. On four of the other bearings the gamma and Brownian models did better than ignoring
  vibration. The differences from the baseline are not established for those two (Brownian −0.09, 90% interval −0.30 to +0.06).
- The Bayesian model with a rate for each bearing, the best on XJTU-SY, was the worst here, and clearly worse than ignoring vibration
  (−0.25, −0.63 to −0.03). On IMS it was also worse than ignoring vibration.

**The second expectation did not hold.** On IMS, a few failures from the same rig helped more than 14 from another. Here that was true
for one model of four. The other five Ferrara tests alone beat XJTU-SY alone for Brownian motion (0.35 against 0.43), and did worse
for the two Bayesian models and for the baseline itself (0.48 against 0.34). Five bearings, one of them E3, are too few to fit a spread of
lives.

- Adding the five local tests to XJTU-SY did help the three simplest vibration models, and brought them level with ignoring vibration
  or a little better (0.31 to 0.34 against 0.36). None of those differences is established.

**What it means.** The claim that survives is the narrow one: a forecast of hours left fitted on one rig was not useful on another,
now on two other rigs. The claim that local failures help more than borrowed ones rested on four IMS bearings, and Ferrara does not
support it. The study's documents say so.

## Corrected intervals (January 1, 2027)

The plain bootstrap intervals above are too narrow for six bearings ([intervals.md](intervals.md)). Corrected, the cost of acting on the caution is
10% (10–46) at ×1.75 and 37% (10–95) at ×1.29. Both predictions still held. "In every resample" says little here: a sample with no missed failure can't
show one when it is resampled, and six out of six is consistent with missing up to 39%. No interval is given for the 27-point difference.
