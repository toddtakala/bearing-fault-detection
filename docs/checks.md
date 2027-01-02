# Checks and experiments made after the study

> The 90% intervals on this page are the plain bootstrap, which is too narrow for so few bearings. [intervals.md](intervals.md) says by how much, and corrects the main ones.

Code: `scripts/check_measurement.py`, `detect_memory.py`, `uncertainty.py`, `detect_drift.py`, `extract_windows_conditioned.py` and
`compare_conditioning.py`, and those named in sections 6 to 14. Tests: `tests/test_detect.py`, `tests/test_features.py`.
Tables in `reports/tables/`: `measurement_chain.csv`, `cwru_folding.csv`, `aliasing_experiment.csv`, `memory_charts*.csv`, `uncertainty.csv`,
`speed_sensitivity.csv`, `drift_baseline*.csv`, `conditioning.csv`.

The alarm in [detection.md](detection.md) compares each bearing's vibration (log RMS) and its fault line in the 2–6 kHz band with the bearing's own
first recordings. Three checks ask what the phases left open. Can the sensors and recorders be trusted in that band? Would a control chart
with memory beat the median of five? How large is the alarm limit against the uncertainty of what it measures? Two experiments then try to
improve on the published methods: a baseline that follows drift, and conditioning the signal before the fault is named. Three more ask how far
the alarm reaches: on a third rig, with less measurement, and with the shaft speed in doubt. The last three follow the third rig up:
where a limit should come from, low-frequency vibration, temperature, and a limit chosen by cost. Two more were made
later: the start of damage judged without overall vibration (section 13), and the network trained three times (section 14).
A fourth rig and a machine in service, scored by a rule frozen first, have [their own page](fourth-rig.md). So does [an alarm on impacts](impact-alarm.md), tried
because the alarm on overall vibration missed that machine.

None of them changes the alarm. Neither experiment gave a clear improvement. **The third rig narrows the main claim:** the limits that carried
to IMS unchanged did not carry to FEMTO (section 6), and a looser limit than the published one is cheaper on all three rigs (sections 9 and 12).

## 1. The measurement chain

Sampling at rate *f* shows only frequencies below *f*/2. Anything above that, if no filter removes it before sampling, folds back and appears as
a false lower frequency. An accelerometer also has a resonance, and is flat only well below it.

| Rig | Sampling | Sensor | Flat within ±5% to | Resonance | Recorder | Filter before sampling |
|---|---|---|---|---|---|---|
| XJTU-SY | 25.6 kHz | PCB 352C33 | 10 kHz | ≥ 50 kHz | DT9837 | Yes, built in |
| IMS | 20.48 kHz | PCB 353B33 | 4 kHz (±10% to 6.5 kHz) | ≥ 22 kHz | NI DAQCard-6062E | **None on the card** |
| Paderborn | 64 kHz | not verified | | | not verified | not verified |
| CWRU | 48 kHz | not stated | | | 16-channel DAT recorder | not stated |

Sensor figures are the manufacturer's. The IMS card is from a family whose maker says an anti-aliasing filter must be added by the user, and the
IMS documentation mentions none.

![Spectra of each rig up to half the sampling rate](../reports/figures/03_spectra_to_nyquist.png)

**What the spectra show.** A filter shows as a fall just below half the sampling rate.

- **CWRU** falls 32 dB from 95% of the way up. A filter is there.
- **XJTU-SY** falls 5 dB in the top few percent, which fits a recorder with a sharp built-in filter.
- **IMS** falls 1.6 dB. No filter is visible, which fits the card's documentation. The sensor's resonance, at 22 kHz or above, would fold to about
  1.5 kHz, just below the alarm band.
- **Paderborn** shows a flat floor from about 11 kHz to 32 kHz and no fall. At 64 kHz this matters less: the band in use is far below the top.

The alarm band holds 27% of the signal power at XJTU-SY, 53% at IMS, 44% at Paderborn and 95% at CWRU.

**Does folding hurt the indicators?** IMS can't be recorded again, so the test was made on Paderborn. One file from each of 31 bearings was cut
from 64 kHz to 21.3 kHz twice: once with a filter, and once by keeping every third sample, which folds everything above 10.7 kHz into the result.

| | Healthy (6) | Damaged (25) |
|---|---|---|
| Share of the power that was folded in, median | 44% | 11% |
| RMS, unfiltered against filtered, median (largest) | ×1.36 (×1.56) | ×1.08 (×1.22) |
| Change in the fault line, median (range) | −0.1 dB (−0.3 to +2.4) | −0.6 dB (−4.3 to +1.4) |

Telling damaged from healthy by the fault line: AUC 0.93 filtered, 0.92 folded.

- **The fault line survives.** Folding adds broadband content, and the line is a narrow peak in the envelope spectrum.
- **RMS doesn't.** Folding raised it by a third on healthy bearings and by less on damaged ones, so it narrows the gap between them.
- **Comparing a bearing with itself hides a steady error.** A sensor reading 10% high in part of the band, or a constant folded share, cancels in
  the ratio to the baseline. It doesn't cancel if the folded part changes with wear, and impacts from damage do excite a sensor's resonance.

A second test, on CWRU's 52 conditions recorded at both 12 kHz and 48 kHz, could not settle whether the 12 kHz files were filtered. It doesn't
matter there: a median of 0.2% of the power (at most 6.4%) lies above 6 kHz.

**What it means.** IMS vibration levels aren't true levels, and shouldn't be compared with another rig's. The IMS results stand as reported,
because every one is a change against the bearing's own baseline, and the alarm that mattered needs the fault line as well. This is one more reason
the limit carried from XJTU-SY to IMS is a result about ratios, not about levels. A new installation should have a filter before sampling and a
sensor whose flat range covers the band.

## 2. A chart with memory against the median of five

The Phase 2 alarm takes the median of the last five recordings, so it forgets everything older. Quality control has two standard charts that
remember. A CUSUM adds up how far each reading is above an allowance *k* and alarms when the sum passes a limit. An EWMA is a weighted average
that favors recent readings. Both are meant to find small, lasting shifts sooner.

**Rules.** Same indicators, same baselines, same held-out limits, same target of 1 false alarm per 1,000 healthy recordings. The noise level
that scales each chart comes from the training bearings' healthy data. Four CUSUM allowances (0.5 to 4 standard deviations) and four EWMA
weights (0.05 to 0.4) were tried, and judged two ways: by warning time, as in Phase 2, and by the Phase 5 cost replay, where a false alarm means a
wasted bearing.

**By warning time, the CUSUM looks better.** At the alarm level on XJTU-SY, the best CUSUM (*k* = 1) caught 14 of 15 against 13, and gave 3.7
points more of life as warning (90% interval 1.7 to 6.0). On IMS it gave 9 points more on all four failures. The EWMA charts were equal or worse.

**That score flatters it.** Phase 2 counts false alarms as episodes. A CUSUM that goes off early and never comes back is one episode.

| XJTU-SY, alarm level | Median of five | CUSUM, *k* = 1 |
|---|---|---|
| Failures caught | 13 of 15 | 14 of 15 |
| False alarms per 1,000 healthy recordings | 0.94 | 0.31 |
| Healthy time spent in alarm | 0.7% | **21%** |
| Bearings already in alarm when damage began | 0 | 2 |

On bearing 3_2, the CUSUM went off once, at the start, and was in alarm for 1,271 of 1,320 healthy recordings. Its sum had climbed on healthy drift and had no way down.

**By cost, nothing beats the median of five.** With a failure costing ten planned changes, as a share of the cost of running to failure:

| | XJTU-SY caution | XJTU-SY alarm | IMS caution | IMS alarm |
|---|---|---|---|---|
| Median of five | 46% | 47% | 40% | 28% |
| CUSUM, *k* = 1 | 48% | 46% | 52% | 35% |
| Change, with 90% interval | +2.6 (+0.5 to +9.0) | −0.6 (−19 to +40) | +12.5 (+2.8 to +43) | +6.5 (+0.7 to +20) |
| EWMA, weight 0.2 | 36% | 47% | 36% | 28% |
| Change, with 90% interval | −9.7 (−33 to +0.4) | 0.0 (−0.4 to +0.7) | −3.7 (−19 to +0.1) | 0.0 (0.0 to 0.0) |

The EWMA's ten points on the XJTU-SY caution come from one bearing: it leaves two failures where the median leaves three. When the chart for each
bearing is chosen on the other 14, as every other tuned setting in this study is, that gain is gone (46% against 46%), and for the alarm level the
chosen chart costs 65% against 47%.

**With the other rule for when damage began** (a lasting 1.25× rise), the pattern is the same. The CUSUM adds 4.6 points of warning at the alarm
level, spends 24% of healthy time in alarm, and costs more on IMS. No chart is established as cheaper. Tables: `memory_charts*_alt_onset.csv`.

**Conclusion.** The median of five stays. A chart with memory assumes a healthy process holds still, and these bearings drift. That makes
its extra sensitivity a liability, and it points at the third check.

## 3. An uncertainty budget for the two indicators

How big is the limit against the error in what it is compared with? Three parts were measured on healthy running, with medians over bearings:

- **Random:** scatter from one recording to the next, and of a median of five.
- **Baseline:** the error in the median of the first recordings that each bearing is compared with.
- **Drift:** how far normal running had moved from the baseline at 80% of the way through healthy running, on the worse sensor.

| | Vibration, XJTU-SY | Vibration, IMS | Fault line, XJTU-SY | Fault line, IMS |
|---|---|---|---|---|
| The limit | ×1.29 | ×1.29 | 5.3 dB | 5.3 dB |
| One recording, standard deviation | ±1.8% | ±1.1% | 0.9 dB | 0.9 dB |
| Median of five | ±1.2% | ±0.7% | 0.5 dB | 0.5 dB |
| Baseline error | ±0.7% | ±0.1% | 0.4 dB | 0.1 dB |
| Drift, median (90th percentile) | ×1.19 (×1.23) | ×1.04 (×1.19) | 1.3 dB (4.3) | 0.2 dB (0.3) |
| Limit in random standard deviations | 22 | 36 | 10 | 11 |
| Limit in combined standard deviations | 1.5 | 6.4 | 3.6 | 10.5 |
| Limit the same rule sets with drift removed | ×1.10 | | 2.5 dB | |

Bearings with enough healthy running: 10 at XJTU-SY and 12 at IMS, of which 8 and 12 ran long enough to measure drift.

- **The measurement is not what limits the alarm.** A median of five scatters by about 1.2%, which holds real minute-to-minute change as well as instrument noise. The limit sits 22 to 36 random standard deviations out.
- **Drift is.** A typical healthy XJTU-SY bearing wandered 19% from its baseline, which is most of the way to a 29% limit. The rule that keeps false
  alarms to 1 in 1,000 had to put the limit there.
- **With drift taken out of the healthy data, the same rule sets the limit at ×1.10** and 2.5 dB, about a third and a half of what it is. That
  version is a what-if: it removes drift using recordings from both sides of each moment, which a live detector can't do.
- **A sustained rise is seen 95% of the time** once it reaches ×1.32 for vibration or 6.2 dB for the fault line.

**Shaft speed.** The fault line is read at a multiple of shaft speed, within ±1.5% to allow for slip. Giving the analysis a wrong speed:

| Speed error | Largest drop in the line | Damaged recordings losing 3 dB or more |
|---|---|---|
| ±0.2% | 1.4 dB | none |
| ±0.5% | 5.6 dB | up to 7% |
| ±1% | 13 dB | 10–17% |
| ±2% | 18 dB | 27% |

Speed has to be known to about ±0.2%. The 2.4% doubt over the IMS sampling rate, found in the audit, would have cost the line on at least a quarter
of damaged recordings had the analysis not worked from the measured shaft speed.

**What it means.** A better sensor would not give earlier warning here. Following the baseline as it drifts might: the drift-free limits are less
than half the size. But a baseline that follows the data can also follow slow damage. The next section tests that. The live service already
reports drift as a reason to review the baseline ([edge.md](edge.md)).

## 4. A baseline that follows drift

The third check suggested it, so it was tried. The baseline becomes the median of the last 20, 50 or 100 accepted recordings, none newer than
ten recordings ago, and starts as the Phase 2 baseline. Each window was tried two ways: always following, and held, where recordings taken while a
sensor is over its limit stay out of its baseline. The windows and the lag were fixed first. Limits, target and scoring are as in the second check.

| | Fixed baseline (Phase 2) | Following, 50 recordings | Following and held, 100 |
|---|---|---|---|
| Vibration limit | ×1.29 | | ×1.17 |
| **XJTU-SY caution:** caught | 14 of 15 | 14 | 14 |
| Share of life as warning (change, 90% interval) | 38% | 35% (−3.3, −7.6 to +0.4) | 37% (−1.7, −5.6 to +1.3) |
| False alarms per 1,000 | 2.35 | 0.78 | 0.94 |
| Healthy time in alarm | 3.6% | 1.1% | 2.4% |
| Cost at a failure price of 10 (change, 90% interval) | 46% | 36% (−10, −34 to +1) | 36% (−9, −33 to +1) |
| **XJTU-SY alarm:** caught | 13 of 15 | 13 | 13 |
| Share of life as warning | 33% | 31% (−1.9, −8.0 to +3.0) | 33% (+0.5, −4.5 to +4.8) |
| False alarms per 1,000 | 0.94 | 0 | 0.31 |
| Cost at a failure price of 10 | 47% | 38% (−8, −26 to +1) | 46% (−0.5, −4 to +3) |
| **IMS caution:** median warning | 42 h | 36 h | 36 h |
| **IMS alarm:** median warning | 21 h | 19 h | 35 h |

- **It does not give earlier warning.** The limit fell from a 29% rise to about 17%, and on 10 of 15 bearings the warning changed by less than
  five minutes. When damage comes on these bearings it rises fast, and passes either limit almost at once.
- **It gives fewer false alarms.** At the caution level they fall by half or more in every version, with the same failures caught.
- **It follows slow damage, as feared.** On IMS, where damage grows over days, the caution came later on all four failures. On bearing 3_2, which
  degraded for 19 hours, the unheld alarm came 20 minutes before the end. Holding the baseline during an alarm helps only once there is an alarm.
- **It is probably cheaper, and that is not established.** With the version chosen on the other 14 bearings, the cost is 38% against 46–47% at
  both levels, and lower in 70% and 85% of resamples. The intervals (−33 to +5, and −26 to +1) include no change. At the alarm level the saving
  comes from two bearings whose false alarms disappear. At the caution level, part of it is luck: a false alarm 17 minutes before bearing 1_4
  failed without warning counts as a planned change.

**With the other rule for when damage began,** the findings hold: no earlier warning, false alarms cut by half or more, and the caution later
on all four IMS failures. The unheld version also misses one IMS failure at the alarm level. The saving in cost survives at the alarm level
(38% against 54%, interval including no change) and disappears at the caution level (48% against 44%). Tables: `drift_baseline*_alt_onset.csv`.

**Conclusion.** The fixed baseline stays as the published rule. A following baseline is a fair choice where false alarms cost more than a few
hours of warning, and a poor one where damage grows slowly.

## 5. Conditioning the signal before naming the fault

Phase 3 read the fault lines from the envelope of a band, with nothing done to the signal first. Two standard steps were tried on the same
33-turn windows, with every split and model as before ([diagnosis.md](diagnosis.md)):

- **Whitening** (cepstral pre-whitening): every frequency is set to the same amplitude and keeps its phase. Shaft harmonics and resonances
  stop dominating.
- **Shaft lines removed:** everything within 0.06 orders of a multiple of shaft speed is deleted.

Balanced accuracy on bearings the model has not seen, with the change from whitening and its 90% interval in points:

| Test | Method | Plain | Whitened | Shaft lines removed |
|---|---|---|---|---|
| CWRU, new bearings | Rule, strongest band | 0.61 | 0.67 (+1 to +11) | 0.62 |
| CWRU, new bearings | Logistic regression on lines | 0.54 | 0.68 (+9 to +19) | 0.56 |
| Paderborn, new bearings | Rule, strongest band | 0.80 | 0.73 (−12 to −2) | 0.78 |
| Paderborn, machined to real damage | Rule, strongest band | 0.77 | 0.69 (−16 to −2) | 0.74 |
| CWRU to Paderborn, real damage, no reference | Rule, strongest band | 0.60 | 0.67 (+3 to +12) | 0.62 |
| CWRU to Paderborn, real damage, healthy reference | Rule, strongest band | **0.76** | 0.66 (−17 to −3) | 0.71 |
| Paderborn to CWRU | Rule, strongest band | 0.74 | 0.85 (+4 to +14) | 0.69 |
| Paderborn to CWRU | Rule, 2–5.5 kHz | **0.86** | 0.86 (−3 to +2) | 0.84 |

- **Neither step beats the best plain result** on any test. The best cross-rig results are still the plain rule: with a healthy reference going to
  Paderborn, and in the fixed band going to CWRU.
- **Whitening helps on CWRU and hurts on Paderborn.** On CWRU the gain is mostly healthy bearings no longer called faulty (the fixed-band rule
  goes from half of them right to 91%). On Paderborn, real inner race faults named correctly fall from 84% to 57% with a reference.
- **Whitening does part of a healthy reference's job.** With no healthy bearing to compare with, it lifts the strongest-band rule from 0.60 to 0.67
  on real damage. Three healthy bearings give 0.76, and adding whitening to those takes it back down.
- **Removing shaft lines changes little,** and slightly for the worse.
- **The known misses stay missed.** Ball faults at CWRU go from 3% found to 8%. Small outer race pits at Paderborn are no easier.

One thing a test showed: whitening removes anything that repeats exactly, and that includes a perfectly regular train of impacts. Bearing impacts
survive only because the rolling elements slip a little. That may be part of why it hurts on some bearings, and it was not investigated.

**Conclusion.** Nothing changes in the published diagnosis. Whitening is worth having when there is no healthy reference on the machine.

## 6. A third rig, with nothing retuned

The study's main claim is that limits learned on XJTU-SY worked on IMS unchanged. FEMTO (PRONOSTIA) is a third rig: 17 bearings run until the test
was stopped, at three speeds and loads, with two accelerometers. It records 0.1 s every 10 s, which is about three shaft turns. Audit and sources
are in [data.md](data.md). Code: `scripts/audit_femto.py`, `extract_femto.py`, `detect_femto.py`. Tables: `femto_alarms.csv`, `femto_summary.csv`.

Four versions were written down before any FEMTO result was seen. Every run counts as a failure, and the start of damage is judged as on the
other rigs. Cost is the Phase 5 replay with a failure at ten planned changes, as a share of running to failure.

| | Caution: stops before the end | With 15 minutes' warning | Median warning | False alarms per 1,000 | Failures left | Cost (90% interval) |
|---|---|---|---|---|---|---|
| **Frozen:** the published rule and limits (×1.29, 5.3 dB) | 17 of 17 | 6 | 8 min | 3.4 | 3 | 96% (49–161) |
| Limits from XJTU-SY recordings cut to a sixteenth (×1.34, 3.1 dB) | 17 | 6 | 8 min | 2.8 | 3 | 68% (35–118) |
| Six recordings made into one value a minute, frozen limits | 11 | 6 | 5 min | 2.2 | 6 | 63% (40–85) |
| Limits learned on FEMTO, one bearing left out (×2.25, 4.4 dB) | 17 | 6 | 4 min | 1.3 | 8 | 76% (57–94) |

- **The frozen alarm does not pay on this rig.** Acting on it costs about as much as running to failure. It gave 3.4 false alarms per 1,000
  healthy recordings against a target of 1, on 11 of the 17 bearings, and 11 bearings would have been changed before any damage.
- **The limit does not carry over.** FEMTO's own healthy running asks for a limit of ×2.25, where XJTU-SY's asks for ×1.29. Healthy vibration
  wanders much more here. One bearing (2_5) sat over the frozen limit for 2,242 of its 2,288 healthy recordings.
- **It does see the damage.** The caution came before the end of every run, and within the first half of the time between the start of damage
  and the end on 15 of 17.
- **There was little time to give.** On 11 of the 17 bearings, less than 15 minutes passed between the start of damage and the end of the test,
  and the median was 9 minutes. No limit turns that into a useful warning. Even limits learned on FEMTO itself leave 8 failures and cost 76%.
- **The confirmed alarm fails.** Requiring the fault line caught 5 of 17, none with 15 minutes to spare. Three shaft turns are too few to
  resolve a fault line (the next section shows the same on XJTU-SY), and nothing says these bearings failed at one race.

Things that weaken the comparison: four runs never reach the 20 g at which the documentation says tests were stopped, so their "failure" is an
operator's decision. Four others hit the sensor's 48 g ceiling. Recordings are a thirteenth as long as XJTU-SY's.

**What it means.** The published claim has to be narrower. The limits carried to one new rig of two. On IMS, damage grew over days and healthy
running was steady. On FEMTO, healthy running was not steady and damage ran its course in minutes. A limit from another rig is a starting point
that the machine's own healthy data must confirm, which is what the live service's drift report is for. Counting all three rigs, the caution
came before the end on 35 of 36 runs, but a count like that says little without the false alarms and the time left.

## 7. One sensor, shorter recordings, lower sampling rates

How much of the measurement does the alarm need? Each version relearns its limits on XJTU-SY with the scored bearing left out, as a new
installation would, and is scored against the same start of damage. Code: `scripts/extract_variants.py`, `detect_variants.py`.
Table: `alarm_variants.csv`.

| XJTU-SY (15 failures) | Caution: caught | False per 1,000 | Alarm: caught | False per 1,000 | IMS alarm: caught (of 4) |
|---|---|---|---|---|---|
| Both sensors, full recording (published) | 14 | 2.35 | 13 | 0.94 | 4 |
| Horizontal sensor only | 14 | 2.35 | 14 | 0.78 | 4 |
| Vertical sensor only | 14 | 0.63 | **9** | 0.16 | 4 |
| Half the recording (0.64 s) | 14 | 2.66 | 12 | 0.94 | 4 |
| A quarter (0.32 s) | 14 | 1.88 | 12 | 0.47 | 4 |
| An eighth (0.16 s) | 14 | 2.03 | 13 | 0.16 | 3 |
| A sixteenth (0.08 s) | 14 | 2.35 | 11 | 0.78 | 2 |
| Half the sampling rate (12.8 kHz) | 14 | 0.78 | 13 | 0.31 | 4 |
| A quarter (6.4 kHz) | 14 | 0.78 | 12 | 0.00 | 3 |

- **One sensor is enough if it is the right one.** The horizontal sensor alone does as well as both. The vertical one alone loses four of
  the confirmed alarms. The load on this rig is horizontal. On IMS only test 1 has two sensors per bearing, so it says little.
- **Overall vibration needs almost nothing.** The caution catches the same 14 with a sixteenth of the recording or a quarter of the rate.
- **The fault line needs turns of the shaft.** The confirmed alarm holds down to about a quarter of a recording (11 turns on XJTU-SY) and
  then loses failures on both rigs. One healthy recording's scatter in the line grows from 0.9 dB to 1.3–1.4 dB.
- **Half the sampling rate costs nothing,** as long as the 2–6 kHz band still fits. At a quarter the band is cut to 2–3.2 kHz and failures are lost.
- **A possible lead, not a result.** Vibration below 6.4 kHz or 3.2 kHz drifted less on XJTU-SY (limits of ×1.13 and ×1.09 against ×1.29),
  and the caution then cost far less (21% and 12% against 46%). On IMS the same versions spent 13% of healthy time in alarm and cost more.
  It helped on one rig and hurt on the other. Section 10 tries it on the third rig.

## 8. Is the shaft speed right?

The fault line needs the speed to about ±0.2% (section 3), and the XJTU-SY features use the nominal speed of each test. Code:
`scripts/check_speed.py`. Tables: `speed_estimate.csv`, `speed_scan.csv`.

- **The speed can't be read from these recordings.** An estimate from the shaft's harmonics was tried on Paderborn, where an encoder gives the
  truth. It was within 0.2% on 27% of 4 s recordings and 8% of 1.28 s ones. The shaft lines are too weak and the recordings too short.
- **The encoder shows what a controlled drive does:** Paderborn's speed stayed within 0.12% of nominal.
- **No other speed shows the faults better.** On each XJTU-SY bearing's last 20 recordings, the line was measured at assumed speeds from 2%
  under to 2% over nominal. The best speed gained a median of 0.1 dB. Averaged over bearings the line peaks 0.6% under nominal, 0.5 dB up,
  which is ordinary slip and well inside the ±1.5% the search allows.
- **Two bearings gain about 5 dB** at 1.6% and 2% under nominal: 2_1 and 3_3, both inner race failures, and 3_3 is the one the confirmed
  alarm misses. The same search on healthy recordings finds gains that large on 2 of 15 bearings by chance, so this is not evidence of a
  speed error. It is the one place a measured speed might matter.

**Conclusion.** Nominal speed stands. A real installation should have a tachometer, because the signal can't replace one.

## 9. Where should the limit come from?

The third rig showed that a borrowed limit can fail. Three sources were compared on all three rigs, with the alarm itself unchanged: limits
learned on other rigs, limits from the machine's own first recordings, and one fixed limit for everything. Code: `scripts/detect_transfer.py`.
Tables: `transfer.csv`, `transfer_by_bearing.csv`, `transfer_fixed_limits.csv`.

Cost of acting on the vibration caution, as a share of running to failure, with a failure at ten planned changes. Brackets give the change
from the published limits and its 90% interval, where it is of interest.

| Limits from | Vibration limit | XJTU-SY | IMS | FEMTO |
|---|---|---|---|---|
| XJTU-SY (published) | ×1.29 | 46% | 40% | 96% |
| IMS | ×1.06 | 41% | 52% | 197% |
| FEMTO | ×2.23 | 32% (−14, −68 to −1) | 18% (−22, −73 to −9) | 76% |
| The other two rigs | | 33% (−12, −64 to −1) | 18% (−22, −72 to −9) | 98% |
| All three, scored bearing left out | ×1.70 | 33% | 23% | 65% (−31, −90 to +6) |
| Own first 50 recordings: median plus *c* standard deviations | | 28% (−17, −74 to +2) | 32% (−8, −31 to +1) | 88% (−8, −62 to +31) |
| Own first 50 recordings: highest value plus a margin | | 36% | 34% | 74% (−22, −65 to 0) |

On a rig's own row the limit comes from its other bearings. The own-recordings versions use the borrowed XJTU-SY limit for the first 50
recordings after the baseline, and carry one number between machines (*c*, or the margin), learned on XJTU-SY.

**One fixed limit for every bearing:**

| Vibration limit | ×1.2 | ×1.3 | ×1.4 | ×1.5 | ×1.75 | ×2 | ×2.25 | ×2.5 | ×3 |
|---|---|---|---|---|---|---|---|---|---|
| XJTU-SY cost | 47% | 45% | 37% | 35% | 33% | 33% | 32% | 32% | 31% |
| IMS cost | 46% | 40% | 34% | 29% | 23% | 21% | 18% | 18% | 58% |
| FEMTO cost | 100% | 96% | 60% | 66% | 64% | 69% | 75% | 75% | 85% |
| Bearings changed before any damage (of 44) | 19 | 16 | 10 | 7 | 5 | 4 | 3 | 3 | 1 |
| Failures left (of 36) | 6 | 6 | 8 | 9 | 9 | 10 | 11 | 11 | 16 |

- **The published limit was too tight.** A limit of a 75% to 125% rise is cheaper than ×1.29 on all three rigs. The sweep is hindsight, but two
  rows of the first table are not: limits learned on FEMTO alone, or on the two other rigs, cut the cost on XJTU-SY from 46% to about a third
  and on IMS from 40% to 18%, and both intervals exclude no change.
- **Why.** The target of 1 false alarm per 1,000 healthy recordings was fixed before any result. In the replay a false alarm throws a bearing
  away, and damage rises fast enough that a looser limit loses minutes. At ×1.3, 16 of 44 bearings are changed with nothing wrong.
- **FEMTO still doesn't pay well.** Its best is about 60–65%, with a third of failures left. Fast damage, and not the limit, is the cap there.
- **A machine's own first recordings fix the false alarms, and not the economics.** On FEMTO the own-spread limit cut time spent in false
  alarm from 17% to 1.3% and false alarms from 3.4 to 1.5 per 1,000, but it left six failures and the cost is not clearly lower. With 100 or 200
  recordings of commissioning there is no gain on any rig: on short lives the window runs into the damage.
- **A limit learned on IMS is useless elsewhere,** and that exposed a flaw in the rule that picks limits. It counts separate alarms, so a
  limit that a bearing sits above for days counts once. IMS's long healthy runs allow a limit of a 6% rise, passed 14% of the time.
  `detect.choose_limit` now has a `lasting` option that closes the worst of it. The published XJTU-SY limits are the same either way.

**What it means.** The published results stand as what the pre-set rule did. For a new machine the better starting point is a plain rise of
about 75% to 100% in the median of five, which is close to the doubling rule the study began with, followed by the machine's own data.
Counting false alarms per recording is a poor target on its own: time spent in alarm, or the cost, should set the limit.

## 10. Low-frequency vibration, on the third rig

Section 7 left a lead: vibration below 6.4 or 3.2 kHz drifted less on XJTU-SY and made a far cheaper caution there, but a dearer one on IMS.
FEMTO is the third vote. With the XJTU-SY limits for each rate, the caution on FEMTO cost 206% and 91% of running to failure, against 96%
for the full band. **The lead is closed:** it helped on one rig of three.

## 11. Temperature and drift on FEMTO

FEMTO is the only rig here that recorded temperature: one reading a minute on 13 of 17 runs, in a unit the documentation doesn't give. Two
runs have readings that can't be temperatures (up to 867) and were left out. Code: `scripts/check_temperature.py`. Tables: `temperature.csv`,
`temperature_alarm.csv`.

- **Temperature rises through every run,** by a median of 46 units, so it can't be told apart from running time. In healthy running it
  accounts for a median of 33% of the movement in vibration. Running time alone accounts for 46%, and the two together 60%.
- **The relation isn't the same from run to run or sensor to sensor.** Per 10 units, vibration changes by −7% to +1% across runs. Pooled, the
  horizontal sensor falls 7% and the vertical rises 3%.
- **Correcting for it doesn't help.** With a slope fitted on the other runs, time in false alarm under the published limit went from 21% to
  43% on these 11 runs, and the limit their own healthy data asks for went from ×1.78 to ×1.88. Cost was not clearly different (−9 points,
  interval −29 to +9, with limits from the other runs).

**Conclusion.** A single temperature reading does not explain the wandering in healthy vibration on this rig. The cause of drift stays open.

## 12. The limit chosen by cost, held out

Section 9's sweep was read after the fact. Here the limit used on each bearing is the cheapest one, at a given failure price, on bearings
that don't include it: the rest of its rig, the two other rigs, or all three rigs with that bearing left out (each rig counted equally).
Candidates are rises of 10% to 300%, fixed in advance. Code: `scripts/detect_cost_limits.py`. Tables: `cost_limits.csv`,
`cost_limits_by_bearing.csv`.

Cost of acting on the vibration caution with a failure at ten planned changes, and the change from the published limit with its 90% interval:

| Limit chosen on | Limit | XJTU-SY | IMS | FEMTO |
|---|---|---|---|---|
| Published (false-alarm target) | ×1.29 | 46% | 40% | 96% |
| The two other rigs | ×1.75, ×1.4, ×2.5 | 33% (−12, −58 to −1) | 34% (−6, −23 to −0.4) | 75% (−21, −90 to +20) |
| All three rigs, bearing left out | ×1.75 | 33% (−12, −64 to −1) | 23% (−17, −58 to −6) | 76% (−20, −87 to +21) |
| The rest of the same rig | ×1.1 to ×4, ×2.5, ×1.4 | 71% (+25, −13 to +114) | 18% (−22, −81 to −9) | 68% (−29, −88 to +8) |

The limit that all three rigs choose, by what a failure costs:

| A failure costs (planned changes) | 2 | 5 | 10 | 20 | 50 |
|---|---|---|---|---|---|
| Limit chosen | ×4 | ×2.5 | ×1.75 | ×1.75 | ×1.4 |
| XJTU-SY cost, chosen against published | 65% / 98% | 41% / 59% | 33% / 46% | 29% / 39% | 28% / 35% |
| IMS | 113% / 199% | 46% / 80% | 23% / 40% | 12% / 20% | 7% / 8% |
| FEMTO | 100% / 219% | 83% / 127% | 76% / 96% | 65% / 81% | 66% / 72% |

- **It holds up.** Chosen on other rigs or on all three, the limit is cheaper than the published one on XJTU-SY and IMS at every failure
  price, with intervals that exclude no change. On FEMTO it is cheaper in about three resamples of four at a price of ten, which is not
  established.
- **The dearer a failure, the tighter the limit.** At two planned changes the choice is ×4, which is close to not acting. At 50 it is ×1.4.
  The published ×1.29 is tighter than any price here asks for.
- **One rig's own bearings are too few to choose from.** On XJTU-SY the choice from the other 14 swings between ×1.1 and ×4 and does worse than
  the published limit. Pooling rigs steadies it.
- **A looser caution replaces the confirmation.** On XJTU-SY the caution at ×1.75 costs 33%, against 47% for the published confirmed alarm.
  The fault line was earning its keep by removing false alarms that a looser limit doesn't raise.
- **For the confirmed alarm there is no consistent gain.** The choice is ×2.5 at most prices. It helps XJTU-SY (38% against 47%), and limits
  chosen with FEMTO in the mix are distorted, because the confirmed alarm does not work there at all.

**What it means.** The limit should be set from what a failure costs, on as many machines as there are records for. For a failure at ten
to twenty planned changes that is a rise of about 75% in the median of five. The published 47% is what the pre-set rule did. About 33% is
what the same data supports for a limit chosen without the scored bearing.

## 13. When did damage begin, judged without overall vibration?

Every false-alarm rate depends on when damage is said to begin, and both rules for that in Phase 2 read log RMS, the same number the
caution reads. That favors RMS. Three more rules were written down before any result. Code: `scripts/detect_onset.py`. Tables:
`onset_rules.csv`, `onset_summary.csv`, `onset_cost.csv`.

- **Fault line:** where a flat line fitted to the 2–6 kHz fault line best turns upward.
- **Kurtosis:** the same, fitted to log kurtosis.
- **Latest:** the latest of the RMS, fault-line and kurtosis starts, which is the hardest on any detector.

For each rule every limit was learned again, with the scored bearing left out, on the healthy running that rule defines. Cost is the
Phase 5 replay with a failure at ten planned changes. The start of damage enters it only through the limits.

| Start of damage judged from | RMS (published) | RMS, lasting rise | Fault line | Kurtosis | Latest of three |
|---|---|---|---|---|---|
| Start, median share of life | 55% | 65% | 47% | 99% | 99% |
| Vibration limit learned | ×1.29 | ×1.43 | ×1.30 | ×7.4 | ×6.8 |
| **XJTU-SY caution:** caught | 14 of 15 | 14 | 14 | 7 | 7 |
| Median warning, share of life | 46% | 35% | 29% | 0.6% | 0.6% |
| False alarms per 1,000 | 2.35 | 1.89 | 1.47 | 1.11 | 1.07 |
| Healthy time in alarm | 3.6% | 6.5% | 2.7% | 2.2% | 4.9% |
| Cost (90% interval) | 46% (20–109) | 44% (19–100) | 45% (20–105) | 60% (41–79) | 49% (30–68) |
| **XJTU-SY alarm:** caught | 13 of 15 | 11 | 12 | 1 | 2 |
| False alarms per 1,000 | 0.94 | 1.31 | 0.55 | 0.62 | 0.95 |
| Cost | 47% (24–77) | 54% (29–83) | 62% (32–122) | 83% (66–95) | 72% (55–89) |
| **IMS caution:** caught | 4 of 4 | 4 | 4 | 0 | 0 |
| False alarms per 1,000 | 0.20 | 0 | 0.28 | 0 | 0 |
| Cost | 40% (23–102) | 29% (17–62) | 40% (23–102) | 100% | 100% |
| **IMS alarm:** caught | 4 of 4 | 4 | 4 | 0 | 0 |

The intervals here are recomputed with 5,000 resamples, so they differ by a point from those in [decision.md](decision.md).

- **The caution's result does not rest on RMS judging itself.** With the start of damage read from the fault line, which never looks
  at RMS, the caution catches the same 14 of 15 and 4 of 4, the limit learned is the same to a point (×1.30), and the cost is 45%
  against 46%. False alarms fall from 2.35 to 1.47 per 1,000. The fault line puts the start a little earlier on most bearings, so some
  alarms that were false become early.
- **The warning is shorter by that measure:** a median of 29% of life against 46%, and 1.4 hours against 1.6. Two bearings move a long
  way. On 3_5 the fault line turns at 90% of life where RMS turns at 9%, and on 1_4, the cage failure, at 10% where RMS turns at 99%.
- **The confirmed alarm is less sure than Phase 5 made it look.** With the fault-line start it catches 12 of 15, and its cost is 62%
  with an interval that passes 100% (32–122), against 47% (24–77). Its limit on the fault line moves from 5.3 to 6.2 dB, because more of
  the fault line's own rise now counts as healthy. The advice in [decision.md](decision.md) to prefer the confirmed alarm rests on
  the RMS start.
- **Kurtosis does not find a start of damage.** It turns in the last 1% of life on 9 of the 15 XJTU-SY bearings, so nearly all of the
  damage counts as healthy running. The limit learned from that is a sevenfold rise, and the alarm then catches 7 of 15 on XJTU-SY and
  none on IMS. That is what any alarm does when its limit is learned from damaged running. It agrees with Phase 2, where kurtosis
  alone missed 5 of 15, and it was one of the rules set in advance, so it is reported as it came out.

**Conclusion.** The published caution stands with a start of damage that does not use RMS. The confirmed alarm's advantage does not. No rule can stand in for a record of when damage really began, which none of these datasets has.

## 14. The network, trained three times

Phase 3 trained the network once for most splits. Here every split was trained three times, with seeds 0, 1 and 2 fixed in advance,
and each seed scored by itself. Seed 0 repeats the published runs and gives the published numbers. Code: `scripts/network_seeds.py`.
Tables: `network_seeds.csv`, `network_seeds_summary.csv`.

| Balanced accuracy | Published (seed 0) | Three runs: lowest to highest | Rule, strongest band |
|---|---|---|---|
| CWRU, shuffled windows | 100% | 100% | 61% |
| CWRU, new load, same bearings | 97% | 95–97% | 60% |
| CWRU, new bearings | 45% | **35–45%** | 61% |
| Paderborn, shuffled windows | 98% | 98% | 81% |
| Paderborn, new setting, same bearings | 88% | 87–88% | 81% |
| Paderborn, new bearings | 61% | 61–64% | 80% |
| Paderborn, machined to real damage | 58% | 56–58% | 77% |
| Trained on CWRU, Paderborn real damage | 18% | 17–19% | 60% |
| Trained on Paderborn, tested on CWRU | 56% | 47–64% | 74% |

The cross-rig rows were already averages of three runs in Phase 3, so their published figure is the mean.

- **No conclusion changes.** On bearings it has not seen, and across rigs, the network stays below the rule in every run.
- **Where the network has met the bearing, the runs agree** to within a point or two.
- **On new CWRU bearings the published 45% was the best of three.** The mean is 40%. With 30 bearings and four classes, one run moves
  by ten points.
- **Across rigs one run means little:** from Paderborn to CWRU the three runs span 17 points.


## Limits of these checks

- The two experiments made many comparisons: six baseline versions at two levels, and two conditioning steps on six methods and ten tests.
  A single gain or loss among them could be chance. The patterns reported are the ones that repeat.
- The start of damage was judged from vibration against a fixed baseline, which favors the fixed baseline in the fourth check. A second
  rule for it gave the same findings.
- The fixed-limit sweep in section 9 was read after the fact on all three rigs. The held-out rows beside it, and section 12, rest on 15, 4
  and 17 failures. The idea of choosing by cost came from that sweep, so section 12 tests the rule and not the idea.
- FEMTO came from a mirror of the 2012 challenge files, because NASA's link is closed. Its failures are not described, so nothing could be
  said about naming the fault there.
- The folding test used Paderborn, where the folded part is mostly a flat noise floor. On IMS it would include the sensor's resonance.
- The Paderborn sensor and filter, and the CWRU sensor, were not confirmed from their documents.
- The chart comparison is on 15 and 4 failures. The intervals are wide, and eight chart settings were tried.
- Drift was measured on 8 XJTU-SY bearings. Budget terms are medians, combined by root sum of squares as if independent.

## Sources

Dataset documentation for the four rigs; manufacturer data for the PCB 352C33 and 353B33 and for the NI E Series cards. Method: Wheeler and Ganji,
*Introduction to Engineering Experimentation* (aliasing and filters, accelerometer range, uncertainty analysis); *The Certified Quality Engineer
Handbook* (CUSUM charts). Cepstral pre-whitening is the method of Borghesani and others (2013).
