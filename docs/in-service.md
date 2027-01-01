# Machines in service: the rules, frozen before the data

Written January 1, 2027, before any file of either dataset was downloaded or opened. Results will be added below the line at the end of this
page, and nothing above it will be changed afterwards. This page goes on the study's public repository (github.com/toddtakala/bearing-fault-detection)
before the download, so that the order can be checked.

## Why

The study has four test rigs and one bearing from a machine in service. So it can't say how often its alarms catch a failure outside a
laboratory, or how often they sound for nothing. Two public datasets can say something about both.

## The data

| | Wind turbines, Luleå | Pulp mill, SCA |
|---|---|---|
| What | Six turbines of one type in one wind farm, one accelerometer each, on the housing of the gearbox's output shaft bearing | 11 cases from pumps, engines, wire rollers and a strainer, each with up to four months before a repair and four months after it |
| Recordings | 1.28 s at 12.8 kHz, about every 12 hours for 46 months, with shaft speed | 512 Hz to 12.8 kHz, one or more a day, with shaft speed |
| Faults | One turbine: an inner race failure of the output shaft bearing, then one of a planet bearing. None reported on the other five | 10 bearing faults: 5 inner race, 4 outer race, 1 ball. Case 11 is a misaligned shaft |
| Source | Martin del Campo Barraza, Sandin and Strömbergsson, doi:10.5878/bcmv-wq08. Paper: arXiv:1902.01426 | Lundström and O'Nils, *Data* 8 (2023) 115. Data: doi:10.17632/tdn96mkkpt, version 2 |
| Terms | Open access. No reuse license found, so only results computed from it will be published | CC BY 4.0 |
| Size | 4.84 GiB | 0.8 GB |

## This is not a blind test

- Which machines had faults, and when they were repaired, is published. The turbine paper sees its faulty turbine drift away from the others
  about eight months before the fault was reported. The mill paper says that most of its faults developed slowly.
- The rules below were shaped by both papers, including the turbine paper's plot of vibration against speed (its Figure 4).
- What is tested is whether limits learned on test rigs hold on these machines. Neither the limits nor the pass marks came from this data.

## What is kept from the study

- **Overall vibration:** log RMS, limit ×1.75. The ×1.29 limit is reported beside it.
- **Impacts:** `features.impact_level`, limit ×1.3.
- **An alarm** is on while the median of the last five scored recordings is over the limit. The five must lie within 30 days.

## What is changed, and why

The study compares a bearing with its own first recordings at one speed. That can't work here. On these turbines RMS runs from about 0.1 to 2.9 G
with speed and load, and more than triples between about 1,130 and 1,200 rpm. So each recording is compared like with like:

- **Baseline level:** the median of the 10 baseline recordings nearest in shaft speed. All 10 must be within 1% of the recording's speed on the
  turbines and 5% at the mill, where there are fewer recordings. If there aren't 10, the recording isn't scored. The share not scored is reported.
- **Turbines, slow running left out:** below 1,000 rpm the same speed occurs with and without load, at levels several times apart. Only recordings at 1,000 rpm or more are used.
- **Turbines, baseline period:** the first 90 days. It starts again after each repair, because the machine is no longer the same one.
- **Mill, baseline period:** the first half of the recordings made after the repair. This needs the new bearing to judge the old one, so it isn't how a live
  alarm would work. It shows whether a damaged bearing stands out from a healthy one in the same place.

The study's rule without these changes (the first 10 recordings, every speed) is reported beside them on the turbines, with no prediction. It is expected to fail.

## The turbines: what is scored when

Time is in years from the start of the record. The paper gives the repairs as about 1.2 and 2 years. Finer dates were read off its Figure 8.

| Turbine | Baseline from | Scored | Not used |
|---|---|---|---|
| 1, 3, 4, 6 | 0 | To the end, as healthy | |
| 2 | 0.15 | To the end, as healthy | Before 0.15: a possible electrical fault in its recorder |
| 5, first bearing | 0 | To 1.15, when the fault was reported | 1.15 to 1.25 |
| 5, planet bearing | 1.25 | To 1.98 | 1.98 to 2.10 |
| 5, new gearbox | 2.10 | To the end, as healthy, reported apart from the other five | |

The files are named DATASET02 to DATASET07 and don't say which turbine is which. They are taken as turbines 1 to 6 in order, because the paper's Table 1
gives each turbine's number of recordings (2982, 3005, 2670, 2667, 2976 and 2953) and, in that order, every file's size per recording agrees to within 1.5%.
That alone can't tell turbine 1 from turbine 5, the faulty one: their counts differ by only 6. So the exact counts are checked before
anything else. If they don't match, nothing is scored until the mapping is settled without using vibration.

## Pass marks

| | Catches the fault | Stays quiet when healthy |
|---|---|---|
| **Turbines** | On for at least half of the scored recordings in the 30 days before the first bearing's fault was reported | On for at most 10% of scored recordings, averaged over the five healthy turbines |
| **Mill** | On at the last scored recording before the repair, in more than half of the bearing faults that can be scored | On for at most 10% of scored recordings in the second half after the repair, averaged over the cases |

An alarm that is on for more than a tenth of healthy running would soon be ignored, which is where the 10% comes from.

**Four predictions:** each of the two alarms passes both marks on each of the two datasets. Meeting one mark and not the other is a failed prediction.

**What would count against the study.** On the rigs, overall vibration at ×1.75 was on for 0% to 3% of healthy time, and impacts for 2% to 36%. If overall vibration
misses the faults here, as it did on the first turbine, that alarm shouldn't be recommended for machines in service. If impacts are on for more than 10%
of healthy time, the earlier catch on that turbine says little.

## Rules for the awkward cases

- **The planet bearing** is reported with no prediction. It turns slowly and sits two gear stages from the sensor.
- **Chance.** The turbine test is repeated on every healthy 30-day stretch of the five turbines, and the share that would pass is reported beside the catch. At the mill, the same is done with the
  last scored recording after the repair.
- **Impacts at the mill** need bands 1 kHz wide, so recordings at 4 kHz or more. Cases 1 and 3 (640 and 512 Hz) can't be scored for impacts.
- **Mixed sampling rates in one case:** all its recordings are brought down to the lowest rate.
- **Recordings marked as machine off or speed missing** are dropped. The authors' fault labels are used for nothing else.
- **A mill case is scored** if both parts of it, before the repair and the healthy half after it, have five scored recordings within 30 days. Cases that can't be scored are listed, and don't count as caught or missed.
- **On the turbines, nothing to judge counts as a miss:** if no recording can be scored in the 30 days before the fault report, the prediction failed.
- **Case 11** is reported with no prediction.
- **Some mill cases may share a machine** (2 and 9 have the same bearing type and speed), so 10 cases may be fewer than 10 independent ones.
- **Cost isn't scored.** Bearings here were replaced, so nobody knows how long they would have run.
- **Intervals:** exact 90% limits for the share of mill faults caught. Five turbines are listed one by one.

Code: `src/bvib/service.py` and `scripts/score_service.py`, committed with this page and tested on made-up machines in `tests/test_service.py`. Only the code that reads the files is written after the download. If a file
differs from its description, the change is written below the line, with its reason, before any vibration level is computed.

---

*Results are added below this line.*

## Before scoring: what the turbine files showed (January 1, 2027)

Written after the download and before any vibration level was computed. Only the number of recordings, their times and the shaft speeds had been read.

- **Which turbine is which:** all six counts match the paper's Table 1 exactly, in order. DATASET06 is turbine 5, the faulty one.
- **Turbine 5's clock.** Its file starts with 35 recordings over 5 days, then nothing for 116 days. The paper's Figure 8 starts its clock after that gap, 0.3327 years
  into the file: with that shift every point drawn for turbine 5 falls on a recording, and with no shift they don't. The dates in the table above were read off that figure, so they are
  on the paper's clock. Turbine 5's times are therefore counted from the first recording after the gap, and the 35 before it aren't used. The rules, dates and pass marks are unchanged.
- **The other five** need no change. Their points match the files directly, turbine 1 after a shift of one day, which is ignored.
- **How much can be scored,** worked out from speeds alone: 59% to 81% of the recordings at 1,000 rpm or more on the five healthy turbines, and 71% on turbine 5's first bearing.
  The 30 days before its fault report hold 74 recordings, but only 13 at 1,000 rpm or more, so that prediction rests on 13 at most.

## Before scoring: what the pulp mill files showed (January 1, 2027)

Again written before any vibration level was computed, from dates, shaft speeds, sampling rates and the files' own descriptions.

- **Two bearings to a case.** In eight cases the files hold the bearings at both ends of the machine, which the rules above didn't foresee. The one scored is the one each file names
  as the fault's origin, because that is the bearing that was changed. The one at the other end is reported beside it, with no prediction.
- **Case 9 has two sampling rates,** 2,560 and 5,120 Hz. By the rule above all of it is brought down to 2,560 Hz, which is too low for impacts. So impacts can be scored in 7 of the 10 bearing faults, not 8.
- **Case 11's normal data comes first,** a year before its fault, and not after a repair. It is scored the same way, still with no prediction.
- **"After the repair" isn't always right after.** It starts within 15 days in seven of the ten cases, but 2 months later in case 3, 4 months in case 7 and 9 months in case 5.
- **How much can be scored,** worked out from dates and speeds alone: all 10 bearing faults for overall vibration and 7 for impacts. To pass, an alarm has to catch at least 6 of 10, or 4 of 7.

## Results (January 1, 2027)

Scored once, after the two notes above were published. **One prediction of four held.** A separate script, working from the raw files, gave the same catches and the same passes.

| | Catches the fault | Quiet when healthy | Prediction |
|---|---|---|---|
| Turbines, overall vibration ×1.75 | No: on for 0% of the last 30 days | Yes: 0% | Failed |
| Turbines, impacts ×1.3 | No: on for 0% of the last 30 days | Yes: 0% | Failed |
| Mill, overall vibration ×1.75 | Yes: 6 of 10 (90% limits 30% to 85%) | Yes: 1.4% | **Held** |
| Mill, impacts ×1.3 | No: 1 of 7 (1% to 52%) | Yes: 0% | Failed |

![Overall vibration on the wind turbines and at the pulp mill against the limit](../reports/figures/25_in_service.png)

**The turbines.** Compared at the same speed, neither alarm gave a false alarm worth the name in about 3.5 years on each of five healthy turbines. Neither saw the fault. In the 30 days before the report, overall
vibration was within 5% of its baseline, and it never rose more than 11%. Impacts never rose more than 25%. The planet bearing wasn't seen either.

**The mill.** Overall vibration was on at the repair in cases 2, 3, 5, 7, 8 and 9, and had been for 85, 40, 113, 5, 2 and 75 days. Three things weaken that pass:

- It passes by one case. Six is the fewest that could.
- In cases 2 and 5 the alarm was on from the first recording it could judge. In case 5 the authors label those recordings normal until 9 days before the repair, and the healthy data comes from 9 months later. So that alarm may not be about the
  bearing. Counted as a miss, it leaves 5 of 10, and the prediction fails.
- In five of the seven bearing cases with a second bearing, the alarm was also on for that one, which had no reported fault. It points to a machine, not to a bearing.

It missed cases 1, 4, 6 and 10. Case 10's vibration was lower before the repair than after it. Impacts caught only case 4, which overall vibration missed. On the misaligned shaft of case 11, impacts sounded throughout and overall vibration didn't.

**Reported beside them, with no prediction:**

- **The lower limit, ×1.29,** caught 8 of 10 at the mill and was on for 8% of healthy time, nearly all of it in cases 3 and 9. On the turbines it caught nothing.
- **The study's rule unchanged** was expected to fail on the turbines. For overall vibration it did: on for 20% of healthy time, and never for the fault. For impacts it didn't. They were on for
  51% of the last 30 days and 7% of healthy time, which would have met both marks. But that healthy time is nearly all on turbine 4, where they were on for 35% of it. It had no prediction, so it counts as an idea to test on other machines and not as a pass.

**What this says about the study.** An alarm on overall vibration can work on machines in service, but on these it missed four mill faults of ten and both faults on the turbine. Together with the first turbine, that is none of three
faults on wind turbines. The alarm on impacts, which did catch the first turbine, did not repeat it. Matching speeds removed the false alarms, and the cost is that it scores only recordings at 1,000 rpm or more.

Tables: `reports/tables/service_turbines.csv`, `service_mill.csv`, `service_mill_other.csv`, and `service_levels.csv` for the figure. After the notes were published, the reading code had one fix, for times written without fractions of a second.
