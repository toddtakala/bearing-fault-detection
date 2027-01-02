# Naming the fault (Phase 3)

> The 90% intervals on this page are the plain bootstrap, which is too narrow for so few bearings. [intervals.md](intervals.md) has the corrected ones.

Code: `src/bvib/windows.py`, `src/bvib/diagnose.py`, `scripts/extract_windows.py`, `scripts/diagnose_faults.py`, `scripts/diagnose_reference.py`,
`scripts/diagnose_network.py`. Tests: `tests/test_diagnose.py`, `tests/test_network.py`.

## Rules, set before looking at results

- **One signal format.** Every rig is resampled to 12 kHz, cut at 5.5 kHz and divided into windows of 33 shaft turns. On CWRU every healthy file
  was recorded at 48 kHz and most faulty ones at 12 kHz, so a model could otherwise learn the recorder. On Paderborn this removes the interference
  above about 10 kHz.
- **Two kinds of feature, all ratios.** *Lines:* strength at BPFO, BPFI, 2× BSF and the cage frequency, with sidebands. *Shape:* kurtosis, crest factor, energy
  shares and shaft harmonics. RMS is left out, because sensors and mounting differ between rigs.
- **Rule.** Healthy unless a fault line passes a limit; then the strongest line names the fault. Only the limit is learned. The strongest-band version is the one
  Phase 1 chose.
- **Classifiers.** Logistic regression and gradient boosting, with settings fixed in advance and no tuning.
- **Score.** Balanced accuracy, with every bearing counting once within its class. Intervals are 90%, from resampling bearings.

## Same models, stricter splits

| | Shape only, boosting | Lines + shape, boosting | Lines, logistic | Rule, strongest band |
|---|---|---|---|---|
| **CWRU, 4 classes (guessing: 25%)** | | | | |
| Shuffled windows | 97% | 98% | 77% | 61% |
| New load, same bearings | 78% | 87% | 72% | 60% |
| New bearings | 46% (38–55) | 59% (46–73) | 54% (47–62) | 61% (53–69) |
| **Paderborn, 3 classes (guessing: 33%)** | | | | |
| Shuffled windows | 97% | 98% | 87% | 81% |
| New setting, same bearings | 82% | 90% | 86% | 81% |
| New bearings | 44% (31–56) | 67% (55–79) | 82% (73–90) | 80% (72–88) |
| Machined to real damage | 40% (26–54) | 58% (43–73) | 74% (63–86) | 77% (67–87) |
| Trained on CWRU, real damage | 24% (12–36) | 31% (19–42) | 67% (54–80) | 60% (45–76) |

![Diagnosis by split](../reports/figures/30_diagnosis_by_split.png)

- **The usual test rewards recognizing the bearing.** Signal shape alone, which says nothing about which part is damaged, scores 97% on shuffled windows. On
  Paderborn bearings it hasn't seen, it can't be told from guessing. The drop is 54 points (41–66) there and 51 (43–59) on CWRU.
- **Holding out a load isn't enough.** The same bearings are on both sides, and scores stay well above those for new bearings.
- **The rule scores the same whether or not it has seen the bearings,** within about a point, because it learns only one number.
- **Extra features hurt.** Adding shape to the lines helps on shuffled windows and costs 13 points on new Paderborn bearings.
- **Among the line-based methods there is no clear winner.** On new bearings and across rigs, logistic regression and the rule are within each other's intervals.

## Where it fails

- **Across rigs, finding the fault is harder than naming it.** Trained on CWRU, the rule keeps all six healthy Paderborn bearings quiet but calls 7 of the 11
  damaged ones healthy, because the limit learned on CWRU is too high. When asked only "inner or outer?", it is right for 90% of windows. This is the case for
  giving each machine its own healthy reference, as in Phase 2, for the rule at least. It did not help the classifiers (below).
- **Small real outer race damage.** Even with training on the same rig, KA22 (small pit) is named right in at most 17% of windows by the rule and logistic regression, and KA15 and
  KA30 (indentations) in 14–60%. Phase 1 found their lines barely show.
- **Ball faults.** The rule finds 3% of them on CWRU and logistic regression 60%, on 7 bearings. Neither has been tested on another rig, because Paderborn has none.
- **CWRU's healthy score means little.** There are two healthy bearings, one at each end of the motor.

## Inner or outer race, at the alarm

Trained on CWRU and Paderborn, then asked at the Phase 2 alarm on the 14 life-test bearings with a single-race failure. Neither life-test rig was used in
training. Each answer uses the last five recordings up to that moment.

| | At the RMS alarm | At the confirmed alarm | At the end |
|---|---|---|---|
| Always answer "outer" | 10 of 14 | 10 of 13 | 10 of 14 |
| Rise above own baseline (Phase 2) | 12 of 14 | 12 of 13 | 13 of 14 |
| Boosting, lines | 13 of 14 | 12 of 13 | 14 of 14 |
| Logistic regression, lines | **14 of 14** | 13 of 13 | 14 of 14 |
| Rule, strongest band | **14 of 14** | 13 of 13 | 14 of 14 |
| Rule, 2–5.5 kHz | 10 of 14 | 12 of 13 | 14 of 14 |

XJTU 3_3 never reaches the confirmed alarm, so that column has 13. **This closes the gap Phase 2 left on inner race faults,** but only 4 of the 14 are inner race
failures, and six methods were compared. With 14 of 14 right, the true rate could still be as low as 81% (one-sided 95% limit). It answers only inner or outer:
cage, ball and mixed failures are not covered.

## A healthy reference fixes most of the missed faults across rigs

Trained on CWRU, tested on Paderborn. The limit now applies to the rise above the healthy level of the same rig and setting. On Paderborn, three healthy bearings
set that level and are never scored, in all 20 ways. The strongest line itself still names the fault. "Without" is scored on the same bearings.

| Balanced accuracy | Real damage, without | with | Gain | Machined damage, without | with | Gain |
|---|---|---|---|---|---|---|
| **Rule, strongest band** | 60% | **76%** | +15 (7 to 23) | 58% | 81% | +23 (12 to 34) |
| Rule, 2–5.5 kHz | 60% | 69% | +8 (2 to 14) | 77% | 83% | +7 (2 to 11) |
| Logistic regression, lines | 67% | 67% | 0 (−12 to 13) | 81% | 77% | −4 (−7 to −1) |
| Boosting, lines | 56% | 58% | +2 (−11 to 17) | 68% | 65% | −4 (−10 to 3) |

- With a reference, the CWRU-trained rule does about as well on real damage as one trained on Paderborn's own machined faults (77%).
- It costs some false calls: healthy windows called healthy fall from 100% to 92%.
- It doesn't help the classifiers.
- KA15, KA22 and KA30, the small outer race damage, are still mostly missed (4–37% of windows).

## A small neural network

One 1D convolutional network on the raw windows, each scaled to unit variance, with one training setting and no tuning. Same splits, same weighting. "Scrambled" is the same trained
network tested on windows whose phases were randomized. That keeps the spectrum and destroys the timing of impacts.

| Balanced accuracy | Network | Scrambled | Rule, strongest band | Network less rule |
|---|---|---|---|---|
| **CWRU (guessing: 25%)** | | | | |
| Shuffled windows | 100% | 70% | 61% | +38 (31 to 46) |
| New load, same bearings | 97% | 68% | 60% | +37 (29 to 45) |
| New bearings | 45% (33–56) | 27% | 61% | −16 (−31 to −2) |
| **Paderborn (guessing: 33%)** | | | | |
| Shuffled windows | 98% | 85% | 81% | +18 (10 to 26) |
| New setting, same bearings | 88% | 78% | 81% | +7 (0 to 15) |
| New bearings | 61% (46–74) | 43% | 80% | −19 (−32 to −6) |
| Machined to real damage | 58% (44–71) | 48% | 77% | −19 (−31 to −8) |
| Trained on CWRU, real damage | 18% (8–29) | 21% | 60% | −42 (−66 to −19) |

- **It wins only where it has already met the bearing.** On new bearings and across rigs it loses to a rule that learns one number.
- **Much of its score is the bearing's spectrum.** On shuffled windows it still names 70% (CWRU) and 85% (Paderborn) correctly with the impacts scrambled away. That skill mostly
  disappears on new bearings.
- **On new bearings the timing does count.** Scrambling costs 18 points there on both rigs, so it learned something about impacts, but not enough.
- **Across rigs it fails completely.** It calls none of the healthy Paderborn windows healthy.
- **Which race, in the life tests: no use.** Trained on CWRU and Paderborn, it calls nearly everything "outer". At the RMS alarm it named 0 of 4 inner race failures in all three training runs. The rule named 4 of 4.
- **The interference trap didn't show.** Given Paderborn at 64 kHz with nothing filtered out, the network did no better on new bearings than the filtered one (+4, −5 to 13). Phase 1 warned it could learn the interference.
  Here there is no clear sign that this raised its score.

This is one small network with little data. A larger one, or one trained on many rigs, could do better.

## Mixed damage

Three bearings with damage on both races, named by models trained on every other Paderborn bearing. The models can give only one answer.

| Bearing | Recorded damage | Rule, strongest band | Logistic regression | Boosting, lines |
|---|---|---|---|---|
| KB23 | both, mainly inner | outer, 100% | inner, 100% | inner, 95% |
| KB24 | both, mainly inner | inner, 98% | inner, 100% | inner, 100% |
| KB27 | both, light indentations | healthy, 56% | inner, 52% | inner, 55% |

The two heavily damaged bearings are never called healthy. Both lines stand above the healthy level in 78–88% of their windows, but so they do on two bearings with
heavy inner race damage only (KI16, KI18). Two strong lines therefore mean heavy damage, not proof of damage on both races.

## Limits

- Each CWRU fault size and position is assumed to be a separate bearing. CWRU publishes no serial numbers.
- Earlier phases had already looked at line strength on these rigs, so the choice of features is not blind, although the models are.
- One classifier setting was tried. Tuning could help, but it would need its own held-out bearings.
- Most network results come from one training run per split. The cross-rig and life-test results average or repeat three. Section 14 of [checks.md](checks.md) trains every split three times: no conclusion changes, and the 45% on new CWRU bearings was the best of three runs (mean 40%).
