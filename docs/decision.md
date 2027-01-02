# What to do about an alarm (Phase 5)

> The 90% intervals on this page are the plain bootstrap, which is too narrow for so few bearings. [intervals.md](intervals.md) has the corrected ones.

Code: `src/bvib/decision.py`, `src/bvib/bayes.py`, `scripts/decide.py`, `scripts/finish_decision.py`, `scripts/phase5_figures.py`, `scripts/life_by_load.py`. Tests: `tests/test_decision.py`, `tests/test_bayes.py`.

## Rules, set before looking at results

- **Costs are relative.** A planned change costs 1 and a failure costs *r*, from 1.5 to 100. An inspection round costs 0.01. Results are cost per running hour, as a share of
  running every bearing to failure. The cost of monitoring is not included. A failure cost of 10 is an illustration, not an estimate, and a change made at 15 minutes' notice is priced as a planned one ([corrections.md](corrections.md) has what follows from that).
- **Every alarm means a change,** right or wrong. A false alarm costs a planned change and throws away the bearing's remaining life.
- **Reaction time** is 15 minutes from alarm to change (0 and 60 are also tried). If the bearing fails first, it counts as a failure.
- **Replay on the real records.** Misses and false alarms are the ones that happened, with alarm limits learned from the other bearings.
- **Tuned settings are held out:** the setting used on a bearing is the cheapest on the other 14.

One comparison was added after the first results: the alarm at its **Phase 2 setting**, one false alarm per 1,000 recordings, with nothing tuned. That setting was fixed before any
cost was calculated.

## Which policy costs least

XJTU-SY, 15-minute reaction time, cost against run to failure (100%):

| Failure costs | 2 | 3 | 5 | 10 | 20 | 50 | Failures left |
|---|---|---|---|---|---|---|---|
| **RMS and fault line, Phase 2 setting** | 87% | 70% | **57%** (36–86) | **47%** (24–76) | 42% | 39% (14–69) | 4 of 15 |
| RMS alarm, Phase 2 setting | 98% | 76% | 59% (33–132) | 46% (20–108) | 39% | 35% (10–89) | 3 of 15 |
| Change at a fixed age, tuned | 96% | 94% | 92% | 91% | 271% | 134% | |

![Policy cost](../reports/figures/50_policy_cost.png)

The bands in this figure are the corrected 90% intervals.

- **Acting on the alarm pays once a failure costs about twice a planned change.** At 10 times, it halves the cost.
- **The two alarms cost about the same.** From a cost of 5 upward the confirmed one's 90% interval stays below 100%, which does not show that it is the better alarm: with damage dated from the fault line its cost is 62% (31–123). The RMS alarm's reaches past
  100% until a failure costs 20 (and still does at 20 with the corrected intervals), because its false alarms on one long-lived bearing (3_2) throw away much of the running time.
- **Changing at a fixed age didn't pay dependably.** Tuning one on 14 bearings can cost far more than doing nothing. Setting the age load by load was no more dependable
  ([Do these bearings wear out?](#do-these-bearings-wear-out)).
- **Tuning the alarm to the cost backfires.** With settings chosen on the other 14 bearings, the RMS alarm costs 79%, 107% and 83% at ratios of 3, 5 and 10, and 9% at 50. The choice hangs on one or two
  bearings. With this little data, a setting fixed in advance is more dependable. It could be improved, but these records can't say how.
- **Reaction time matters as much as the alarm.** At a cost of 10, the confirmed alarm costs 31% with no delay, 47% with 15 minutes and 59% with an hour. Failures left go from 2 to 4 to 6.

## Do these bearings wear out?

**Corrected on January 1, 2027.** This page used to say that the lives fit a Weibull shape of 0.8, "so there is no clear wear-out age to change at". That was wrong. The fit put all 15 bearings on one
line, and they ran at three loads with very different lives. Mixing short and long lives stretches the spread, which pulls the shape down and hides wear-out.

![Weibull plots of the lives](../reports/figures/52_weibull_lives.png)

| Weibull shape (90% interval) | All on one line | A scale for each load | Corrected for running high in small samples |
|---|---|---|---|
| XJTU-SY, 15 lives | 0.8 (0.5–1.0) | **1.7** (0.9–2.0) | 1.4 |
| FEMTO, 17 lives | 1.8 (1.2–2.3) | **2.1** (1.2–2.5) | 1.8 |

A shape above 1 means that failure gets more likely with age.

- **XJTU-SY leans toward wear-out but doesn't settle it.** The interval still includes 1.
- **FEMTO shows it,** pooled or not. Its loads are closer together in life, about 2 times apart against 12. Four of its runs never reached the level at which tests were said to stop, so some of those lives
  may be cut short.
- **The loads do differ on XJTU-SY.** If all three had the same typical life, a gap this large would turn up about twice in 1,000 tries. Nothing says that they need different shapes (p = 0.17).
- **Pooling explains the 0.8.** Made-up bearings with a shape of 1.4 and these three typical lives read 0.8 when pooled.

### With Bayes, the rigs inform each other

Few lives are the problem here, so this fit brings in more: one shape for each rig, drawn around a shape common to all three, with a scale for every load. It starts from published shapes, about 1.1 for ball and
roller bearings and 1.6 for one large group of rollers (Moyer, *ASM Handbook*, volume 19). Ferrara adds only its three bearings at 4 kN, because its other three ran at loads of their own.

| XJTU-SY | Shape (90% range) | Chance that they wear out |
|---|---|---|
| Its own 15 lives, flat prior | 1.4 (0.9–2.0) | 88% |
| **All three rigs, published shapes** | **1.5** (1.0–1.9) | **97%** |
| The same, other reasonable priors | 1.5 | 95% and 99% |
| The same without FEMTO | 1.3 (0.9–1.9) | 91% |

On FEMTO the chance is above 99% every way. The priors were chosen after the lives had been seen, so this supports wear-out on XJTU-SY and doesn't prove it. In simulation at this shape, 5 bearings a load show wear-out
in 42% of studies, 10 in 74% and 20 in 99%.

### Wearing out made a change age worth setting on FEMTO, not on XJTU-SY

Each bearing's age comes from the other bearings, and cost is a share of running to failure. The first row is the table above.

| | XJTU-SY, failure costs 10 | 20 | FEMTO, failure costs 10 | 20 |
|---|---|---|---|---|
| Any load, cheapest age | 91% | 271% | 112% | 108% |
| Own load, cheapest age | 80% | 142% | 68% | 63% |
| Own load, best age for the fitted Weibull | 92% | 115% | 42% | 42% |
| Own load, Bayes on this rig's lives | 84% | 76% | 53% | 41% |
| Own load, Bayes on all three rigs | 107% | 98% | 64% | 42% |

- **On XJTU-SY no age comes near the alarms,** which cost 46% and 47% at 10. Having few lives is not the main reason. In simulation at a shape of 1.45 the *right* age costs 78%, and one fitted to five bearings a
  load averages 81%. Lives at one load vary too much.
- **On FEMTO a change age does as well as the alarm,** whose caution costs 76% with a limit learned there and 96% with the frozen one. Its lives are closer together and its damage leaves little time to act.
- **The scores are noisy.** At a shape of 1.45, a test on 15 bearings could put the cost at 10 anywhere from 42% to 117% by luck, so the order of the methods means little.

All of this was worked out after seeing the results. Code: `src/bvib/bayes.py`, `scripts/life_by_load.py`. Tables: `life_by_load.csv`, `life_by_load_bayes.csv`, `life_by_load_cost.csv`, `life_by_load_worth.csv`.

## On the other rig

The Phase 2 setting and limits, unchanged, on the 12 IMS bearings:

| Failure costs | 2 | 3 | 5 | 10 | 50 |
|---|---|---|---|---|---|
| RMS and fault line | 141% | 94% | 56% | 28% | 6% |
| RMS alarm | 199% | 133% | 80% | 40% | 8% |

All four failures are prevented. The price is 7 or 8 changes of bearings that had not failed when their test ended, so it pays only once a failure costs about 3 to 4 times a planned change.
All 7 of the confirmed alarm's came after a failing bearing on the same shaft had set off its own alarm, when a plant would have stopped the machine. So these costs are probably too high.

## How often to look

If someone checks on rounds and nothing is watched in between, how far apart should the rounds be? Here a failure costs 10, with no reaction time, as the theory assumes.

| | Best interval | Cost |
|---|---|---|
| Delay-time theory, perfect inspection | 10 min | 29% |
| Theory with the RMS alarm's measured errors | 30 min | 58% |
| **Replay on the real records, RMS alarm** | 10 min (10 to 20 cost about the same) | 36% |
| Replay, fault line agreeing as well | 20 min (5 to 30) | 50% |

- **Adding errors the usual way is too pessimistic here.** It treats every look as a fresh draw: 78% chance of finding a fault, 3.6% of a false call. In the records, false calls gather on a few bearings and
  a found fault usually stays found. The theory then says to look less often than the records do.
- **The hours are only for this rig.** What may carry over is the scale: the best interval is roughly a tenth of the median warning (1.6 h).

## A check before changing

So far every alarm meant a change. Here someone checks the bearing first. Rules set before looking: a check costs 0.1 of a planned change and is repeated hourly while the alarm is on (daily on IMS).
A perfect check always knows whether damage has begun. An imperfect one finds 80% of real damage and condemns 10% of healthy bearings. Failure costs 10, reaction time 15 minutes, 90% intervals in brackets:

| | XJTU-SY | IMS |
|---|---|---|
| RMS alarm, change at once | 46% (20–108) | 40% (23–141) |
| RMS alarm, imperfect check | 47% (28–75) | 24% (18–42) |
| RMS alarm, perfect check | 39% (20–64) | 16% (14–26) |
| RMS and fault line, change at once | 47% (24–76) | 28% (17–92) |
| RMS and fault line, imperfect check | 50% (30–74) | 25% (19–39) |
| RMS and fault line, perfect check | 45% (25–70) | 13% (12–20) |

![Checks and alarm levels](../reports/figures/51_check_before_change.png)

The bars are plain bootstrap intervals, which are too narrow for so few bearings.

- **On IMS a check is clearly worth it.** A perfect one cuts changes from 12 (RMS) or 11 (both) to the 4 bearings that failed, and all four are still caught.
- **On XJTU-SY an imperfect check saves nothing on average.** The damage it misses costs as much as the false alarms it stops. It does remove the risk of the RMS alarm costing more than running to failure.
- **What a check is worth:** for the RMS alarm at this failure cost, up to 0.41 of a planned change on XJTU-SY if perfect, but only 0.05 if imperfect.
- "Real damage" is the onset judged afterwards from the whole RMS record, so the perfect check is a best case.

## Two alarm levels

Suppose getting ready takes 60 minutes and the change itself 15. RMS alone starts the preparation (0.05 each time), and RMS with the fault line makes the call. At a failure cost of 10 on XJTU-SY:

| | Cost | Failures left |
|---|---|---|
| Both alarms, nothing prepared | 59% (36–90) | 6 of 15 |
| **Caution on RMS, change on both** | 53% (31–82) | 5 of 15 |
| Both alarms, always ready in 15 minutes | 47% (24–76) | 4 of 15 |

The caution level recovers about half of what slow repair costs. On IMS it only adds cost (28% to 31%): warnings there last most of a day or longer, so there is nothing to speed up.

## Repair threshold and interval together

Change when RMS passes *L* times its baseline, checked every *T*, with no reaction time and a failure cost of 10:

- **On these records, the interval matters and the threshold hardly does.** Any level from 1.5 to 4 times baseline costs 27–29% at 10-minute rounds. Going from 10 minutes to 2 hours at 3 times baseline takes the cost from 27% to 58%.
  Above 5 times, cost climbs steeply, because bearings fail before reaching the level.
- **Theory agrees.** With damage growing in a straight line after a healthy period, the best interval is also 10 minutes (32%), and cost is nearly flat from 1.35 to 4 times (35–37%).
  Its lowest cost is at 1.2 times only because it has no false alarms, and because bearing 1_4 barely rises before it fails.
- **Those are best cases, picked on the same 15 bearings.** With the pair chosen on the other 14, costs are 61%, 44% and 18% at failure costs of 3, 10 and 50, against 57%, 27% and 12%.

## Acting on the risk of failing soon

Phase 4 can say how likely a bearing is to fail within a set time ([life.md](life.md)). Rule set before looking: from the first RMS alarm of any kind, change the bearing when its chance of failing within
30 minutes passes 1/*r*, where *r* is the cost of a failure. Reaction time is 15 minutes.

| Failure costs | 2 | 3 | 5 or more |
|---|---|---|---|
| XJTU-SY, RMS alarm | 98% | 76% | 59% at 5, 46% at 10 |
| XJTU-SY, both alarms | 87% | 70% | 57% at 5, 47% at 10 |
| **XJTU-SY, risk within 30 min** | 74% | 59% (46–74) | same as the RMS alarm |
| IMS, risk within 30 min | 100% | 100% | same as the RMS alarm |

- **It doesn't change the advice.** Once a failure costs 5 or more, the risk is already past the line when the alarm sounds, so waiting for the forecast adds nothing.
- **For cheap failures it may help, but that isn't shown.** At 3 it costs 0.78 times the RMS alarm, with a 90% interval of 0.40 to 1.08.
- **On IMS it doesn't help.** At 2 and 3 it never acts in time, and above that both alarms together cost less.
- Results for 15 and 60 minutes are in `reports/tables/risk_policy.csv`. The 15-minute line looks better on XJTU-SY at 5 and 10 (44% and 39%), but that is one of three horizons and wasn't the one chosen.

## If failures must stay under a limit

The longest time between rounds that keeps failures in service under a limit, with no reaction time:

| Share of bearings allowed to fail | 10% | 20% | 30% |
|---|---|---|---|
| Theory, perfect inspection | 16 min | 42 min | 74 min |
| Replay, RMS alarm | 16 min | 42 min | 92 min |
| Replay, both alarms | never | 6 min | 30 min |

- **RMS alone is the better alarm when a failure is unacceptable.** Waiting for the fault line to agree costs too much warning.
- **These records can't prove a 10% limit.** One failure in 15 fits a true rate anywhere up to 28%. Showing "under 10%" with 90% confidence takes 22 bearings in a row without one.

## How soon the saving shows

Drawing bearings at random from the 15, the chance that acting on the alarm has cost less than running to failure:

| Bearings used | 10 | 30 | 100 |
|---|---|---|---|
| Failure costs 3, RMS and fault line | 91% | 99% | 100% |
| Failure costs 3, RMS | 75% | 84% | 97% |
| Failure costs 10, RMS and fault line | 99% | 100% | 100% |
| Failure costs 10, RMS | 90% | 99% | 100% |

This treats the 15 as the whole truth, so it shows luck only, not doubt about the 15 themselves.

## What I would do

- **Failure costs 3 to 10 planned changes:** act when RMS and the fault line agree.
- **A failure must not happen, or costs far more:** act on RMS, watched continuously or every 10 to 15 minutes on this rig, and check before changing if the check is good.
- **Repair is slow:** start preparing at the RMS alarm.
- **Don't count on a change age** unless lives at one load sit close together, as on FEMTO. And don't tune the alarm to cost on a handful of failures.

## Checked

- **Against the book.** The delay-time model follows Aven and Jensen, *Stochastic Models in Reliability*, 5.5.1. All five of their printed costs that I tried are matched to about 0.3%, along with both best intervals and the
  failure-chance limit. That needs one change: their printed numbers leave out the cost of the inspection that finds the fault, though their formula (5.39) includes it. An independent simulation agrees with
  the formula. Here every inspection is charged.
- **One book example not reproduced.** *Statistical Reliability Engineering* (section 7.4, example 7.4, after Li and Pham) optimizes the interval and threshold together and prints a cost of 440.7. Direct
  simulation of the model as printed gives about 1,970 at the same settings, and none of the 32 ways I tried of reading its parameters matches both the cost and the optimum. The printed formula (7.43) also multiplies
  the chances for two successive inspections as if they were independent, which they aren't. So the threshold model here is simulated directly, and is checked against the delay-time theory, which it equals at a threshold of zero.
- **Against simulation.** Theory and simulation agree within 2% when inspections are perfect.
- **By hand.** The replay is tested on small records worked out by hand.

## Limits

- 15 bearings on one rig, run under heavy load to fail within hours. The shape of the chart is the result, not the hours.
- A changed bearing is assumed to be as good as another draw from the same 15.
- The check's quality and all costs except the failure ratio are assumed, not measured.
- An IMS bearing that hadn't failed when its test stopped counts as healthy, though some may have been damaged.
- The theory assumes that the time to a fault and the time from fault to failure are unrelated. Their rank correlation is 0.23 (p = 0.41), which 15 bearings can't settle.
  It also fits all three loads as one.
