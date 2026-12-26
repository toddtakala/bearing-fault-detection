# Signal features (Phase 1)

Code: `src/bvib/features.py`. Checks: `tests/test_features.py` (a simulated bearing with a known fault) and
`scripts/validate_features.py` (known faults on all four rigs). `scripts/compare_bands.py` chooses the band, and `scripts/check_load_and_sidebands.py` covers load, sidebands and wavelets.
No model is trained and no alarm threshold is set here.

## Choices

- **Orders, not Hz.** Every line is measured in multiples of shaft speed.
- **Line strength.** The peak within 1.5% of a predicted line, over the median amplitude around it, in dB, averaged over three
  harmonics. It is a ratio, so sensor units cancel.
- **32-turn blocks on every rig,** averaged. IMS files hold only about 34 turns, and a longer record would raise the peak on the
  other rigs alone.
- **What 32 turns can't separate.** On a 6203 bearing, BPFO is 3.054 and 2× BSF is 3.99, beside 3× and 4× shaft speed.
- **Kurtosis** is the ordinary kind (3 for noise). **Crest factor** is peak over RMS.

## Do the features find known faults?

AUC against healthy recordings, with each bearing counting once. 0.5 is chance, and below 0.5 is backwards.

| Feature | CWRU inner | CWRU outer | Paderborn machined, inner | machined, outer | real, inner | real, outer |
|---|---|---|---|---|---|---|
| RMS | 1.00 | 1.00 | 0.52 | 0.48 | 0.48 | 0.55 |
| Kurtosis | 1.00 | 0.98 | 0.46 | 0.38 | **0.17** | **0.24** |
| Defect line, kurtogram band | 0.89 | 0.96 | 0.80 | 0.71 | 0.79 | 0.78 |
| Defect line, 2–6 kHz band | 0.99 | 0.96 | 0.93 | 0.97 | 0.95 | 0.80 |
| Defect line, strongest band | 0.84 | 0.89 | 0.88 | 1.00 | 0.99 | 0.84 |

![Features across rigs](../reports/figures/10_features_across_rigs.png)

- **RMS and kurtosis don't carry over.** They look perfect on CWRU, where there are only two healthy bearings to beat. On
  Paderborn, RMS is at chance and kurtosis is backwards.
- **The defect line does carry over,** within each rig. A shared threshold is another matter: healthy BPFI in the strongest band is
  12.5 dB on CWRU and 3.9 dB on Paderborn, while the 2–6 kHz band gives 3.2 and 3.7 dB. It is weakest on real outer race damage. There, KA22 (small pit) and the two
  indentation cases, KA15 and KA30, barely show.
- **The kurtogram makes it worse on Paderborn.** It picks the band around 10.7–21.3 kHz on nearly every bearing, healthy or not. The pulses there
  repeat at 52.5 and 100 Hz at both 900 and 1,500 rpm, so they come from neither shaft nor bearing. An electrical source is
  likely, but not confirmed. Limiting the kurtogram to 6 kHz doesn't fix it.
- **Ball faults on CWRU are not detected** by the 2× BSF line (AUC 0.38). At the fan end that line (3.99×) sits on a strong
  4× shaft line that healthy recordings also have.

## Which band to use

A bearing fault shows only in bands where its impacts excite a resonance, so the band has to be chosen. Seven rules were
compared, over 2 kHz bands. The choice was made on machined faults with half the healthy bearings, then scored on real
damage with the other half (`reports/tables/band_rules.csv`). The score is the stronger of BPFO and BPFI, so the rule isn't told
which race failed.

| Rule | Machined (choose) | Real (confirm) | 90% interval | CWRU | Right race, real |
|---|---|---|---|---|---|
| **Band with the strongest line** | **0.95** | **0.91** | 0.84–0.96 | 0.93 | 87% |
| Line against healthy, best band | 0.94 | 0.91 | 0.84–0.97 | – | 88% |
| 2–6 kHz bands, averaged | 0.94 | 0.86 | 0.74–0.96 | 0.99 | 84% |
| All bands, averaged | 0.90 | 0.86 | 0.77–0.93 | 0.99 | 85% |
| Line against healthy, averaged | 0.89 | 0.87 | 0.77–0.94 | – | 81% |
| Kurtosis against healthy | 0.81 | 0.78 | 0.69–0.85 | – | 69% |
| Most impulsive band (the kurtogram's idea) | 0.78 | 0.74 | 0.63–0.83 | 0.94 | 55% |

**Decision: use the band where BPFO or BPFI stands out most** (`b_` features). It needs no healthy reference. The margin over the
top four rules is within the noise. The clear result is that choosing by impulsiveness does worse. The fixed 2–6 kHz band
does better on CWRU, so Phases 2 and 3 carry both.

The confirmation is not fully blind: real-damage results for the fixed band had been seen before this comparison was designed.

## Load and speed

- **Line strength needs no load scaling.** Changing load or torque moves it by about 0.5 dB or less.
- **Speed matters more.** At 900 rpm the lines are 2–3 dB weaker, and inner race faults get harder to find (AUC 0.73 against
  0.98–1.00 at 1,500 rpm).
- **Scaling doesn't rescue RMS or kurtosis.** At 900 rpm RMS falls to 0.57× and kurtosis triples. Dividing by healthy bearings at the
  same setting leaves their AUC unchanged (RMS 0.50–0.53, kurtosis 0.30). In life tests, each bearing's own early running is
  the reference instead.

## Sidebands and wavelets

- **Sidebands add little.** Peaks one shaft turn either side of BPFI separate inner from outer race faults (AUC 0.86–0.90), but
  comparing BPFI with BPFO directly does as well or better (0.91–0.99).
- **Ball faults depend on the bearing.** 2× BSF reaches 0.81 at CWRU's drive end and 0.00 at the fan end, where the 4× shaft
  line hides it. Each end has one healthy bearing, so treat both as anecdotes.
- **Wavelet energy shares don't transfer.** Their frequency ranges change with the sampling rate, and the AUC flips between rigs.
- **Wavelet kurtosis looks good (0.79–0.97), but don't trust it.** See below.

## A trap for Phase 3

At 18–20 kHz on Paderborn, defect lines are at noise level, yet the *spikiness* of the interference separates damaged from healthy
bearings with AUC 0.83 (machined) and 0.82 (real). It probably reflects when or how each bearing was tested, not its
condition. A network trained on raw Paderborn signals can score well by learning this. Phase 3 should filter signals to below
6 kHz, which the cross-rig test needs anyway, and report how much the unfiltered version gains.

## Life tests

For each bearing, the line that rose most over its life (`reports/tables/life_test_lines.csv`):

| Failure on record | Bearings | Matching line rose most |
|---|---|---|
| Outer race only | 10 | 10 |
| Inner race only | 4 | 3 (XJTU 2_1 pointed to the outer race; XJTU 3_3 was close) |
| Cage, ball or several parts | 5 | not a fair test: small rises, or more than one right answer |

This looks back over whole lives, so it says the lines are informative, not when an alarm would fire.

**A lead for Phase 2.** XJTU 1_4, the cage failure whose RMS gave no warning, shows its cage line rising on both sensors
from about minute 60 of 122, in the full-spectrum kurtogram band. Rises almost that size also occur by chance in other bearings, so it needs a
proper false-alarm test. **Outcome:** a false lead. It alarmed only at the final recording ([detection.md](detection.md)).

## What Phase 2 starts from

- Health indicators: `b_` and `f_` line strengths, with RMS and kurtosis alongside, each against the bearing's own early life.
- Features for all recordings: `data/processed/features_<rig>.parquet`, from `scripts/extract_features.py`.
