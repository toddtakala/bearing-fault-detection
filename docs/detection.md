# Detection and alarm limits (Phase 2)

> The 90% intervals on this page are the plain bootstrap, which is too narrow for so few bearings. [intervals.md](intervals.md) has the corrected ones.

Code: `src/bvib/detect.py`, `scripts/detect_faults.py`, `scripts/detect_sensitivity.py`, `scripts/finish_detection.py`. Tests: `tests/test_detect.py`.

## Rules, set before looking at results

- **Reference:** each bearing's own first recordings, 10 on XJTU-SY (10 minutes) and 144 on IMS (about a day). Not a share of its life,
  which no detector would know.
- **Alarm:** the median of the last 5 recordings passes the limit, which means 3 of the last 5. The worst sensor counts.
- **Limit:** the lowest that gives at most 1 false alarm per 1,000 healthy recordings on the *other* 14 XJTU-SY bearings.
- **IMS:** scored with the XJTU-SY limits, unchanged.
- **When damage began,** judged afterwards: where a flat line fitted to log RMS best turns upward. A second rule (RMS 1.25× its baseline
  for good) checks the result. IMS bearings with no named fault count as healthy until the first failure on their shaft begins.
- **Caught** means at least 2 recordings of warning.

## Results

| Detector | XJTU-SY caught | Median warning | Share of life | False alarms per 1,000 | Healthy time in alarm | IMS caught | IMS median warning | IMS false per 1,000 |
|---|---|---|---|---|---|---|---|---|
| **RMS** | 14 of 15 | 1.6 h | 46% | 2.3 | 4% | 4 of 4 | 42 h | 0.20 |
| T² chart | 14 of 15 | 1.7 h | 41% | 3.9 | 30% | 4 of 4 | 55 h | 0.20 |
| Isolation forest | 14 of 15 | 1.7 h | 46% | 1.6 | 21% | 4 of 4 | 49 h | 0.07 |
| Defect line, 2–6 kHz | 13 of 15 | 1.6 h | 36% | 1.6 | 2% | 4 of 4 | 25 h | 0.07 |
| Defect line, strongest band | 13 of 15 | 1.4 h | 36% | 1.9 | 14% | 3 of 4 | 25 h | 0.07 |
| Kurtosis | 10 of 15 | 0.6 h | 7% | 0.8 | 2% | 4 of 4 | 37 h | 0.63 |
| ISO-style, 4.5 mm/s | 14 of 15 | 1.4 h | 40% | 1.4 | **65%** | 0 of 4 | – | 0 |
| ISO-style, 1.8 mm/s | – | – | – | – | **99.7%** | 1 of 4 (last minutes) | – | 0 |

Share of life and hours are medians over all failures, with a miss counted as zero. IMS hours are calendar time. Test 1 stood still, or wasn't recorded, for 486 of its 828 hours. Counting
each gap as one 10-minute step cuts RMS warning on bearing 1-3 from 27 to 10 h and on 1-4 from 205 to 143 h. The IMS median stays at 42 h for RMS, and falls from
21 to 17 h for the confirmed alarm.

![First alarms](../reports/figures/20_first_alarms.png)

## What it says

- **Overall vibration, trended against the bearing's own start, did as well as anything tried.** This does not rank the methods: the T² chart and the isolation forest each had one untuned setting, and no limit chosen by cost. No detector gave more warning than RMS beyond the
  noise. The T² chart is level (−0.6 points of life, 90% interval −2.6 to +1.1). The defect line is a little later (−3.9, −6.8 to −1.0).
- **This doesn't contradict Phase 1.** RMS failed there at comparing *different* bearings. Here each bearing is its own reference, which
  removes what made RMS useless across bearings.
- **The limits carried over to another rig.** On IMS, with nothing retuned, RMS caught all four failures with 0.2 false alarms per 1,000
  recordings, or about one per 5,000.
- **A catch means little without the healthy time in alarm.** An alarm that is always on catches every failure. The 4.5 mm/s limit "caught" 14 of 15 while on for 65% of healthy time.
- **Fixed severity limits failed in both directions.** One rig runs above them when healthy, and the other fails below them. The ISO classes are for
  whole machines, not small test rigs, so this argues for trending, not against the standard. The IMS files state no unit, so the
  velocity values assume g.
- **Kurtosis alone is a poor alarm,** as expected: 5 of 15 failures missed.
- **Bearing 1_4 is still a miss.** The rising cage line noted in Phase 1 was a false lead. As a detector it caught 2 of 15 failures, and it alarmed
  on 1_4 only at the final recording.

## False alarms

The target was missed on held-out XJTU-SY bearings: RMS gave 2.3 per 1,000, not 1. Twelve of its 15 false alarms are on one bearing, 3_2, whose vibration
climbs slowly for half its life. Without it the rate is 0.6. Whether those are false or early depends on when damage is said to begin.

The cause is partly the learning of the limit. Bearing 3_2 is also the one that holds the limit up: learned without it, the limit was ×1.20 and not ×1.29. At ×1.29 it would have given 3
false alarms, and the rig 0.94 per 1,000.

T² and the isolation forest have few separate false alarms, but some last for hours: they are in alarm for 21–30% of healthy time, against 4% for RMS.
Most of that is on one bearing, 3_4. Without it the shares are 13% for T², 3.7% for the forest and 4.7% for RMS, and on IMS both were in alarm slightly less than RMS.

## Do the fixed choices matter?

Little, for RMS (`reports/tables/detection_sensitivity.csv`). Across baselines of 5 to 20 recordings and targets of 0.5 to 10 per 1,000, it catches 14 of 15,
with 41–47% of life as median warning. The second rule for when damage began gives 14 of 15 and 35%.

## Limits

- 15 failures on one rig and 4 on another, all accelerated.
- Both rules for when damage began use RMS, which favors RMS as a detector. Section 13 of [checks.md](checks.md) repeats the results with rules that don't: the caution stands, and the confirmed alarm is less sure.
- Short-lived bearings have few healthy recordings after their baseline, and 1_2 and 3_5 have none, so they say nothing about false alarms.

## How much warning to plan on (the P-F interval)

From the RMS alarm to failure, over the 15 XJTU-SY bearings, counting a miss as zero. Bootstrap 90% intervals over bearings:

| | 10th percentile | 25th | Median | 75th | 90th |
|---|---|---|---|---|---|
| Hours | 0.2 (0–0.7) | 0.5 (0.2–1.5) | 1.6 (0.6–2.1) | 2.3 (1.7–4.0) | 4.2 (2.1–19) |
| Share of life | 6% (0–13) | 7% (6–38) | 46% (7–55) | 55% (49–73) | 74% (55–90) |

| At least | 15 min | 30 min | 1 h | 2 h |
|---|---|---|---|---|
| Bearings | 13 of 15 | 11 of 15 | 10 of 15 | 5 of 15 |
| 90% interval | 64–98% | 49–90% | 42–86% | 14–58% |

An inspection interval has to suit the short end, not the median. The usual rule of half the P-F interval, taken at the 25th percentile, would mean
checking about every 15 minutes in these tests, and would still not catch 1_4. The hours are specific to an accelerated rig; the shape, a wide
spread with a few near zero, is the finding.

![Trade-off and warning](../reports/figures/21_warning_tradeoff.png)

## Warning against false alarms

Loosening the RMS limit buys little. From a target of 0.5 per 1,000 up to 40, average warning rises from 38% to 42% of life, while healthy time in alarm
goes from 0.9% to 45%. **A tight limit is the better choice here:** at a target of 0.5, RMS still catches 14 of 15, with 0.6 false alarms per 1,000.
That comparison was made after seeing the results, so Phase 5 should treat the target as something to optimize, not as settled.
Per-bearing results at every target are in `reports/tables/tradeoff_by_bearing.csv`.

## RMS to alarm, defect line to confirm

The combined alarm needs RMS and the 2–6 kHz defect line over their own limits at the same time.

| | RMS alone | RMS and defect line |
|---|---|---|
| XJTU-SY caught | 14 of 15 | 13 of 15 (loses 3_3) |
| XJTU-SY false alarms per 1,000 | 2.35 | **0.94** (meets the target) |
| IMS caught | 4 of 4 | 4 of 4 |
| IMS false alarms | 6 | **0** in 30,392 healthy recordings |
| IMS median warning | 42 h | 21 h |

On 1_5 and 2_4, the shortest-lived bearings, confirmation halves an already short warning. That suggests two levels: RMS alone as a caution, both
together as the call to act.

**Naming the fault is not solved.** At the confirmed alarm, the race whose line had risen more was right for 12 of 14 single-race failures. But
always answering "outer race" would get 10 of 14. The split is 10 of 10 outer and 2 of 4 inner. Phase 3 has to do better.

## What the next phases inherit

- **Phase 3:** inner race faults, which the simple rule names badly.
- **Phase 4:** the RMS alarm as the point from which remaining life is predicted, on 14 bearings.
- **Phase 5:** the warning distribution, the misses, the false alarms and the trade-off table.
