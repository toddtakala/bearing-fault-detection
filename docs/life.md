# Will it fail soon, and how many hours are left? (Phase 4)

> The 90% intervals on this page are the plain bootstrap, which is too narrow for so few bearings. [intervals.md](intervals.md) says by how much, and corrects the main ones.

Code: `src/bvib/life.py`, `scripts/predict_life.py`, `scripts/finish_life.py`, `scripts/phase4_figures.py`. Tests: `tests/test_life.py`.

**In short:** hours left can't be forecast usefully from these records. The same model, asked "will it fail within the hour?", gives a useful answer on the rig it learned from, and not on another.
The risk question was asked after the hours forecast had failed, so read it as a second attempt.

## Will it fail soon?

The forecast's quantiles are read as a chance of failing within a set time. The horizons and the simple comparison model were fixed before scoring, and nothing was tuned. XJTU-SY, each bearing held out, from the
first true alarm on:

| Failing within | Error, average risk | Error, forecast read as a risk | Lower by (90% interval) | AUC | AUC, simple risk model |
|---|---|---|---|---|---|
| 15 min | 0.227 | **0.147** | 0.03 to 0.14 | 0.85 | 0.82 |
| 30 min | 0.267 | **0.165** | 0.05 to 0.15 | 0.84 | 0.84 |
| 1 hour | 0.247 | **0.175** | 0.01 to 0.14 | 0.81 | 0.79 |

![Risk of failing soon](../reports/figures/41_risk_of_failing_soon.png)

- **Error** is the mean squared gap between the chance given and what happened (Brier score). "Average risk" always gives the other bearings' average. Time since the alarm alone does no better than that (AUC 0.41 to 0.59).
- **A low risk is not an all-clear.** When the model gave a chance under 20% (6% on average), the bearing failed within the hour 24% of the time.
- **It doesn't carry over to IMS.** Within 6 hours, the forecast's error is 0.11 and the simple model's 0.23, against 0.09 for always answering "no". The simple model ranks the four bearings well (AUC 0.90),
  so the signal is there, but the probabilities are wrong.
- **Acting on it doesn't clearly save money.** See [decision.md](decision.md).

Estimating risk instead of hours is an established approach: *The Handbook of Reliability, Maintenance, and System Safety through Mathematical Modeling* (p. 380) describes it for bearing vibration, with a proportional hazards
model. The simple model here is a logistic regression.

Code: `scripts/life_risk.py`, `scripts/risk_figure.py`. The rest of this page is about hours left.

## Rules, set before fitting any model

The growth curves had been looked at first, so the choice of models is informed by them.

- **Start:** the Phase 2 RMS alarm. 14 XJTU-SY bearings and 4 IMS bearings have one. XJTU 1_4 has none, so it gets no forecast.
- **Indicator:** log RMS over the bearing's own baseline, worst sensor, median of the last five recordings.
- **Failure:** the end of the test. There is no fixed failure level: tests ended at 5 to 15 times the starting vibration.
- **Forecast:** at every recording after the alarm, five quantiles of hours left, using only recordings up to then.
- **Held out:** each XJTU-SY bearing in turn. IMS is forecast by models fitted on XJTU-SY alone.
- **Score:** quantile loss on log hours (lower is better), and how often the 90% interval holds the truth. Each bearing counts once.
- **Baseline to beat:** how long other bearings lasted after their alarms, given the time already survived. It ignores vibration.

## Results on XJTU-SY

| Model | Loss | 90% interval holds | Median within 2× | Better than baseline on |
|---|---|---|---|---|
| No vibration, survival only | 0.47 | 82% | 33% | – |
| Gamma process, on the running maximum | 0.40 | 59% | 40% | 10 of 14 |
| Brownian motion with drift | 0.35 | 65% | 37% | 11 of 14 |
| Gradient boosting | 0.34 | 69% | 42% | 12 of 14 |
| **Bayesian, each bearing its own rate** | **0.28** | **88%** | 46% | 11 of 14 |

![Forecasts](../reports/figures/40_life_forecasts.png)

Every forecast is shown, on linear axes scaled to the true time from alarm to failure. **They are poor point forecasts.** The median is typically off by a factor of 2.2 on XJTU-SY and 3.9 on IMS, swings widely in the
first third, and leaves the chart on several bearings. An earlier version showed four bearings on a log axis, which made the misses look smaller than they are. The model wasn't changed in response, because these bearings are its test set.

The linear axis cuts off every forecast above three times the true time, so this version shows the same forecasts on a log axis. Each grid line is a tenfold difference, so read the misses from the scale and not from the gap.

![Forecasts on a log scale](../reports/figures/40_life_forecasts_log.png)

- **Vibration helps, later rather than sooner.** The Bayesian model beats the baseline by 0.19 (90% interval 0.09–0.30). The gain is in the second half of the
  time after the alarm, where its median is typically off by a factor of 2.2 against 7.9. In the first half, no model's median beats the baseline's (2.5).
- **Only the Bayesian model's interval is close to honest.** The others claim 90% and deliver 59–82%.
- **The honest interval is very wide.** Its top is typically 40 to 120 times its bottom. At the alarm it says roughly "8 minutes to 14 hours".
  It can't schedule a repair by itself.
- **On this score alone, the ranking of the vibration models isn't settled.** The Bayesian model's lead over Brownian motion is 0.07 (−0.03 to 0.18), and over boosting 0.06 (−0.03 to 0.15).
  Requiring honest intervals settles it (below).
- **A gamma process doesn't suit the indicator.** It can't go down, and the indicator does in up to 30% of steps. Using the running maximum makes it fit by construction,
  and it comes last of the four.

## Would tuning fix it?

No. `scripts/tune_life.py` tries 144 settings of the Bayesian model and 28 of boosting. This was run after the results, and the published model stays as it was. Scored on 40 recordings per bearing, so the
first row differs slightly from the tables above:

| Bayesian model | XJTU-SY: median off by | within 2× | IMS: median off by | within 2× |
|---|---|---|---|---|
| As published | 2.2× | 47% | 4.0× | 19% |
| Tuned on the rig's other bearings | 2.1× | 47% | 2.3× | 31% |
| Best with hindsight | 1.9× | 43% | 2.2× | 38% |
| Told the bearing's true average rate and final level | 1.8× | 58% | 1.3× | 87% |

Boosting tuned the same way is off by 2.4× on XJTU-SY and 8.2× on IMS.

- **Bearings wear at very different rates.** After the alarm, the fastest XJTU-SY bearing wears about 110 times faster than the slowest, and there are 14 to learn from.
- **Damage grows in jumps.** On most bearings over half the growth comes in a tenth of the recordings, so a calm spell looks like a long life. That is why even the true rate and level don't fix XJTU-SY.
- **The failure level isn't fixed.** Tests ended at 5 to 15 times the starting vibration. Jiang (*Introduction to Quality and Reliability Engineering*, p. 319) says to expect this when the signal only indirectly reflects the condition.
- **On IMS tuning helps, but it needs that rig's own failures,** and it only brings the model level with ignoring vibration.

## It doesn't carry over to IMS

| Model | Loss, calendar hours | 90% interval holds | Loss, running hours | 90% interval holds |
|---|---|---|---|---|
| No vibration, survival only | **0.43** | 82% | **0.40** | 89% |
| Bayesian, own rate | 0.62 | 48% | 0.69 | 46% |
| Brownian motion with drift | 1.00 | 5% | 0.83 | 19% |
| Gamma process | 0.97 | 5% | 0.80 | 16% |
| Gradient boosting | 1.04 | 7% | 0.86 | 20% |

Every model that uses vibration does worse than ignoring it. IMS bearings last 27 to 205 hours after the alarm, against 9 minutes to 19 hours on XJTU-SY, and fail at a
lower level (3 to 7 times the start). Models with one rate for all call failure far too early. The Bayesian model learns the slower rate, then waits
for a level these bearings never reach, and calls it too late. **An alarm limit transferred between rigs in Phase 2; a remaining-life model does not.**

Test 1 has 486 hours of gaps in 828. "Running hours" counts each gap over half an hour as one 10-minute step, which assumes the rig stood still. The conclusion is the
same either way.

## Making the intervals honest

Each model's intervals were stretched by how far they missed on bearings left out of its own training set, and never on the bearing being forecast.

| Model, XJTU-SY | Interval holds, before | after | Stretch (log scale) | Loss, before | after |
|---|---|---|---|---|---|
| Bayesian, own rate | 88% | 97% | 1.2× | **0.28** | 0.29 |
| Gradient boosting | 69% | 96% | 3.7× | 0.34 | 0.40 |
| Brownian motion with drift | 65% | 95% | 3.1× | 0.35 | 0.40 |
| No vibration, survival only | 82% | 99% | 1.7× | 0.47 | 0.48 |

The stretch overshoots 90%, because 13 bearings can't pin it down. **Once the others are honest, the Bayesian model is clearly best:** ahead of calibrated boosting by 0.12
(0.07 to 0.17) and of calibrated Brownian motion by 0.12 (0.06 to 0.18), on 12 of 14 bearings each. It needs no calibration step. Calibrating on XJTU-SY does not
rescue the forecasts on IMS.

## A second signal

The fault line (2–6 kHz) was added as a second witness to each bearing's rate of wear, with failure still judged on RMS. **On XJTU-SY it adds nothing:** 0.280 against 0.283 (gain 0.003,
−0.025 to 0.032). On IMS the loss falls from 0.62 to 0.45, but the interval still holds only 44% of the time and ignoring vibration still does better.

## How much local data helps on IMS

Each IMS test is held out whole, because its bearings share a shaft. That leaves 2 or 3 other IMS failures to learn from.

| Loss, calendar hours (running hours) | XJTU-SY only | XJTU-SY and other IMS | Other IMS only |
|---|---|---|---|
| No vibration, survival only | 0.43 (0.40) | 0.39 (**0.37**) | 0.47 (0.59) |
| Brownian motion with drift | 1.00 (0.83) | 0.47 (0.40) | **0.34** (0.40) |
| Bayesian, own rate | 0.62 (0.69) | 0.60 (0.69) | 0.45 (0.58) |
| Bayesian, two signals | 0.45 (0.56) | 0.43 (0.56) | 0.39 (0.53) |
| Gradient boosting | 1.04 (0.86) | 0.68 (0.54) | – |

Two or three failures from the same rig help more than 14 from another rig, for each of the three vibration models tried both ways. The best of them beats ignoring vibration in calendar hours but not in running
hours, and with four bearings neither difference means much. **A forecast needs failures from the machine it's used on.** An alarm didn't.

**Later, on a fourth rig, that did not repeat.** The same models were scored unchanged on the six Ferrara tests ([fourth-rig.md](fourth-rig.md)). Fitted on XJTU-SY they again did worse than ignoring vibration. But the other Ferrara tests alone helped only one model of four, so the sentence above holds for IMS and not in general.

## Checked

- The first-passage formula agrees with simulation, and the Bayesian interval covers when its own assumptions hold.
- Calibration repairs a deliberately overconfident model on simulated bearings.
- Overwriting the last three recordings changes no earlier input, and shortening a record changes no earlier forecast.
- **One change after seeing results.** The Bayesian model first counted growth in steps whose starting point moved, which made forecasts saw up and down. It now uses
  every overlapping step at one-fifth weight. Loss went from 0.285 to 0.283 on XJTU-SY and from 0.64 to 0.62 on IMS.

## Limits

- 14 bearings on one rig, in accelerated tests, set every parameter.
- The end of a test is the operator's decision, not a physical failure level.
- Growth comes in jumps and plateaus, which none of these models describe.

## What Phase 5 starts from

- Hours left are too uncertain to schedule a single repair. Base the decision on the alarm, the warning-time distribution and the inspection interval.
- If a forecast is used, use the Bayesian model's lower limit, on a rig that has its own failures.
- The warning-time (P-F) distribution is in [detection.md](detection.md).
