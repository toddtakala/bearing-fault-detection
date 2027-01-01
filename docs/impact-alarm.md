# An alarm on impacts: the rule, frozen before it was scored on the wind turbine

Written January 1, 2027, before the impact level of any wind turbine recording was computed. Results will be added below the line at the end
of this page, and nothing above it will be changed afterwards.

## Why

The alarm on overall vibration never sounded on the one bearing here that failed on a machine in service ([fourth-rig.md](fourth-rig.md)).
Randall's *Vibration-based Condition Monitoring* (2nd edition, section 9.2.2) gives a likely reason: a small spall makes sharp impacts that
raise the peaks of the signal long before they add enough energy to raise the overall level. This page asks whether an alarm on
impacts, set on the test rigs, would have sounded.

## This is not a blind test

- The bearing is known to have failed at the inner race, and the study has already scored its overall vibration.
- Published analyses of this record find the fault with measures aimed at impacts, from about the middle of the record. A textbook example
  using the same data builds its indicator partly on kurtosis.
- So a catch is the expected result. What the test adds is that the limit comes from other machines and was fixed first. A miss would say more.

## The indicator

`features.impact_level`, chosen on simulated signals before it was run on any real recording:

1. Bring recordings sampled faster than 25.6 kHz down to 25.6 kHz, the fastest of the four rigs.
2. Split a recording of two seconds or more into one-second blocks.
3. Take out steady gear and shaft tones with linear prediction (200 samples).
4. In each frequency band, from half of the range down to 1 kHz wide, take the fourth moment of the envelope over its squared second. Noise gives 2.
5. Take the median of each band over the blocks, then the sharpest band.

It uses no bearing geometry and no shaft speed. On simulated gear tones strong enough to hide impacts, the same measure without step 3
saw nothing; cepstral pre-whitening saw the impacts less clearly. Steps and settings were not changed after the rigs were measured.

## The limit, from the four rigs

Each bearing against its own first recordings, the median of five, the worse sensor, as for overall vibration. The limit was chosen by the
rule that gave the 75% limit: the cheapest at a failure cost of ten planned changes over all four rigs, each counting equally, from the same
12 candidates. It chose **a rise of 30% (×1.3)**, and chose it again with each of the 50 bearings left out in turn.

Code: `scripts/extract_impacts.py`, `detect_impacts.py`. Tables: `impact_summary.csv`, `impact_sweep.csv`, `impact_alarms.csv`.

| Cost, share of running to failure | XJTU-SY | IMS | FEMTO | Ferrara |
|---|---|---|---|---|
| Overall vibration, ×1.75 | 33% | 23% | 64% | 10% |
| Impacts, ×1.3 | 43% | 18% | 93% | 34% |
| Whichever sounds first | 44% | 33% | 98% | 14% |
| Failures caught by impacts | 13 of 15 | 4 of 4 | 17 of 17 | 5 of 6 |
| Healthy time in alarm, impacts | 13% | 2% | 36% | 10% |

**On the rigs the impact alarm is not an improvement.** Alone it costs more than overall vibration on three rigs of four, and adding it to
overall vibration costs more on all four, because it sounds more often on healthy bearings. Its cost also jumps between neighbouring limits, so the
choice of ×1.3 is less settled than the vote suggests. Any case for it rests on a machine where overall vibration doesn't rise.

## The test on the wind turbine

Baseline: the first 10 days. Alarm: the median of the last five days over ×1.3. Scored once, by `scripts/detect_windturbine_impacts.py`, committed
with this page.

**Prediction.** The alarm sounds by recording 45 of 50, so at least five days before the last, and from its first day on it is over the limit
on at least half of the remaining days.

**What would count as a failure.** It never sounds, sounds only in the last five days, or sounds and mostly goes quiet again.

**What can't be concluded either way.** With impacts in alarm for 2% to 36% of healthy time on the rigs, and no healthy bearing in service to
compare with, an alarm here can't be told from a false one with any stated confidence. One bearing gives no rate.

Reported beside it, for description only: the measure without step 3 at the limit cost chose for it (×2), and the shaft speed from the
tachometer, in case a change in running speed explains a rise.

---

*Results are added below this line.*

## Results: the wind turbine (January 1, 2027)

Scored once. The rule above was committed to the private working repository before the turbine was scored. This public copy was updated
afterwards, so its own history can't show that order. Table: `reports/tables/windturbine_impacts.csv`.

**The prediction held.** The impact alarm sounded on recording 35 of 50 (April 10), 15 recordings before the last, and stayed on for all 16
from there. Overall vibration never sounded at either of its limits.

| | Impacts, ×1.3 | Overall vibration, ×1.75 and ×1.29 |
|---|---|---|
| First alarm | recording 35 of 50 | never |
| Highest median of five | 1.91 times the baseline | 1.25 times |

The sharpest band was at 8.5 to 12.8 kHz on every day from the alarm on.

![Impact level and overall vibration on the wind turbine](../reports/figures/24_impact_alarm.png)

### Checks made after the result

Code: `scripts/check_impacts.py`. Table: `impact_lookalikes.csv`.

- **Healthy bearings pass the same test now and then.** Healthy running on the four rigs was cut into 50-recording records and judged as the
  turbine was. Counting each rig and bearing equally, 10% passed: 25% on XJTU-SY, 14% on FEMTO, 1% on IMS and none on Ferrara. The alarm
  on the turbine is more than that would usually give, and it isn't proof. No healthy bearing in service was there to compare with.
- **The day depends on the limit.** The alarm would have started at recording 30 at ×1.2, 36 at ×1.5 and 44 at ×1.75. At ×2 it never sounds.
  On the rigs, limits of ×2 to ×2.5 cost only about 9 points more than ×1.3 on average, so a small change in the rigs could have picked a limit that misses.
- **Taking out the tones made no difference here.** With them left in, the level is almost the same every day. That version missed because cost
  chose ×2 for it, not because gears hid the impacts. At ×1.3 it would also have sounded on recording 35.
- **Speed explains part of the rise and not all of it.** The level is higher on days when the shaft ran 1% to 4% faster. On days within 1% of the
  baseline speed it still went from 1.00 to 1.59, and every such day from recording 35 on was above the highest of the first ten.

- **Impact measures miss too.** Barszcz (*Vibration-Based Condition Monitoring of Wind Turbines*, 2019, section 5.4.3) describes an inner race fault on a slow
  shaft that two years of RMS and peak values didn't show, and the fast kurtogram didn't either.
- **The costs on the rigs are estimates only.** By the methods of [intervals.md](intervals.md), the interval for impacts on XJTU-SY runs from 22% to over 500%.

### What it says

An alarm on impacts, with a limit set on test rigs, sounded on the one machine in service where the alarm on overall vibration did not. That
supports the explanation that the earlier rule watched the wrong signal there. It costs something: on the rigs, adding impacts to overall
vibration raised the cost on all four, by 14 points on average. One bearing whose fault was already published can't show how often the
impact alarm would catch a failure in service, or how often it would sound for nothing.
