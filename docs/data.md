# Data inventory and split plan (Phase 0)

Audited December 24, 2026. Numbers come from `scripts/audit_*.py`; the fixes live in `src/bvib/io.py`.

## Inventory

| Dataset | Contents | Rate | Speed and load | Bearing | Terms |
|---|---|---|---|---|---|
| CWRU | 161 files: 4 healthy, 157 with machined faults | 12 and 48 kHz; healthy files 48 kHz | about 1,720–1,798 rpm, 0–3 hp | SKF 6205 (drive end), 6203 (fan end); NTN equivalents for 0.028 in faults | None stated on the pages read |
| IMS / NASA | 3 tests of 4 bearings, 9,464 files; 4 bearings with a named fault | 20,480 samples per file; true rate unclear (below) | nominal 2,000 rpm, 6,000 lb | Rexnord ZA-2115 | NASA catalog lists it as a U.S. government work |
| XJTU-SY | 15 run-to-failure tests, 9,216 files, one per minute | 25.6 kHz, 1.28 s per file | 2,100 / 2,250 / 2,400 rpm at 12 / 11 / 10 kN | LDK UER204 | "Publicly available", with citation requested; no formal license found |
| Paderborn | 32 bearings: 6 healthy, 12 machined damage, 14 real damage; 80 files each | 64 kHz, 4 s per file | 900 or 1,500 rpm, 4 settings | 6203 | CC BY-NC 4.0 |
| FEMTO (PRONOSTIA), added after the study | 17 run-to-failure tests, 24,889 files, one every 10 s | 25.6 kHz, 0.1 s per file | 1,800 / 1,650 / 1,500 rpm at 4,000 / 4,200 / 5,000 N | 13 balls of 3.5 mm on a 25.6 mm pitch circle | None stated; citation requested |
| Ferrara, added for the frozen test | 6 run-to-failure tests, 12,187 files, one every 5 minutes (the first 453 of E4 hourly) | 25.6 kHz, 5 s per file | 2,400 rpm at 3 to 5 kN | SKF 1205 ETN9, self-aligning, two rows of 12 balls | CC BY 4.0 |
| Wind turbine, added for the frozen test | 1 bearing on a 2 MW turbine in service, 50 daily files | 97,656 Hz, 6 s per file | not used | not given | CC BY-NC-SA 4.0 |
| Six wind turbines, Luleå, added for the in-service test | 17,253 recordings over 3.5 to 4.2 years, about one every 12 hours | 12.8 kHz, 1.28 s per file | 700 to 1,220 rpm | not given | Open access; no reuse license found |
| Pulp mill, SCA, added for the in-service test | 11 cases, 10 with a bearing fault, each before and after a repair | 512 Hz to 12.8 kHz, 1.3 to 26 s per file | 11 to 2,799 rpm | given for each case | CC BY 4.0 |

Nothing raw is committed or republished.

**FEMTO source.** It was left out of the phases because NASA's download link returned 403, and it still does. It was added afterwards as a
third rig for the frozen alarm ([checks.md](checks.md), section 6), from a GitHub mirror of the IEEE PHM 2012 challenge files
(`Lucky-Loek/ieee-phm-2012-data-challenge-dataset`), which includes the challenge's own description. The 17 complete runs are the six in
`Learning_set` and the eleven in `Full_Test_Set`. Cite Nectoux and others, *PRONOSTIA: an experimental platform for bearings accelerated
life test*, IEEE PHM 2012. What `scripts/audit_femto.py` found:

- Every file has 2,560 samples on two sensors, none missing, numbered without gaps. Run 1_4 uses `;` between columns where the others use `,`, and the loader accepts both.
- Each recording is about three shaft turns. That is too short to resolve a fault line.
- Two files of run 1_1 carry a timestamp six hours early. Time is counted in recordings.
- One file of run 2_1 (the 13th) is near zero on both sensors: the rig was not running.
- The documentation says tests were stopped at 20 g. Runs 1_5, 2_4, 2_6 and 3_3 never reach it. Runs 1_1, 1_3, 1_4 and 2_3 reach the
  sensor's ceiling of 48 g.
- The kind of failure is not recorded for any run.

**Ferrara and wind turbine sources.** Both were downloaded only after the rule in [fourth-rig.md](fourth-rig.md) was committed. Ferrara
is on Mendeley Data in two parts (DOI 10.17632/htk59pp5wx and 10.17632/zz8hpyx939); cite Arpa, Gabrielli, Battarra and Mucchi, *Data in
Brief* 55 (2024) 110620. Mendeley Data refuses scripted downloads, so the six archives were fetched in a browser and checked against its
SHA-256 values. The wind turbine record is at github.com/mathworks/WindTurbineHighSpeedBearingPrognosis-Data; cite Bechhoefer, Van Hecke
and He, PHM Society conference, 2013. Its terms are non-commercial and share-alike, so `reports/tables/windturbine.csv` carries them too.

**In-service sources.** Both were downloaded only after the rules in [in-service.md](in-service.md) were published. The turbine data is by Martin del Campo Barraza, Sandin and Strömbergsson,
doi:10.5878/bcmv-wq08 (files `DATASET02.csv` to `DATASET07.csv`, turbines 1 to 6). The mill data is by Lundström and O'Nils, doi:10.17632/tdn96mkkpt, version 2, which has to be downloaded in a browser. All 28 files matched their
published SHA-256 values. They go in `data/raw/lulea` and `data/raw/sca/<case>`.

**Paderborn source.** The university's server is offline to the public until about January 4, 2027. The files come from a
Zenodo copy (record 15845309), checked against Zenodo's checksums. It lacks **KA08** (drilled outer race). Zenodo labels
the copy CC BY 4.0; this project follows the original's non-commercial license.

## Geometry

Defect frequencies as multiples of shaft speed, from `src/bvib/geometry.py`:

| Bearing | BPFO | BPFI | FTF | BSF | 2× BSF | Geometry source |
|---|---|---|---|---|---|---|
| CWRU drive end | 3.585 | 5.415 | 0.398 | 2.357 | 4.713 | CWRU page |
| CWRU fan end | 3.053 | 4.947 | 0.382 | 1.994 | 3.988 | CWRU page |
| Paderborn | 3.054 | 4.946 | 0.382 | 1.997 | 3.993 | Lessmeier et al. 2016 |
| XJTU-SY | 3.083 | 4.917 | 0.385 | 2.067 | 4.133 | Authors' page |
| IMS | 7.092 | 8.908 | 0.443 | 4.197 | 8.395 | **Secondary**; consistent with the data |

- CWRU's published "Rolling Element" multiple (4.7135) is already **2× BSF**. Doubling it again looks at the wrong line.
- The IMS readme gives no geometry. The quoted values predict BPFO at 7.09× shaft speed; test 2 shows 7.01×. The
  1.2% difference is plausible slip, but a primary source is still wanted.

![Envelope spectra](../reports/figures/00_envelope_spectra.png)

## Problems found, and what the loaders do

| Dataset | Problem | Handling |
|---|---|---|
| CWRU | Files 99, 175 and 217 also contain another recording's signals | Take only the signal whose name matches the file |
| CWRU | Files 174 and 3001–3008 store their one recording under another number | Accept it, since there is no other |
| CWRU | Ten files don't record shaft speed | Use the page's nominal speed for that load |
| CWRU | File 174 is 1.3 s long; the other 48 kHz files are 2.6–10 s | Kept; weight by bearing, not by window |
| CWRU | File 229 has 77 samples at its peak value, so it is probably clipped | Kept, and flagged for peak and crest factor |
| IMS | The readme says 20 kHz, but also 20,480 points in 1 second | Work in multiples of the measured shaft speed |
| IMS | The readme says test 3 has 4,448 files ending April 4. The archive has 6,324, ending April 18, and vibration rises only near the end | Use the archive. Lifetimes based on the readme are wrong |
| IMS | The last 2 files of test 2 and the last file of test 3 are dead | Dropped |
| IMS | Test 1 stops 21 times for over an hour, once for 6 days | Count running time as well as calendar time |
| Paderborn | KA04 has three recordings saved more than once under different names (4 surplus files) | Copies skipped |
| Paderborn | The shaft speed swings during `N09_M07_F10_KA04_13` | Skipped |
| Paderborn | KB24 and KI07 ran at about 525 N, not 400 N, in the low-load setting | Kept; use the measured force |
| Paderborn | Measured torque is 0.52–0.56 Nm above the nominal value at every setting | Kept; use nominal torque only as a label |
| Paderborn | Pulses above about 10 kHz repeat at 52.5 and 100 Hz whatever the shaft speed, on healthy bearings too | Avoid that band; see [features.md](features.md) |
| Paderborn | Four of six healthy bearings have a median kurtosis of 15–17, above nearly all the damaged ones | Never alarm on kurtosis alone |
| XJTU-SY | None: counts match the authors' table, with no gaps or dead files | Sort files as numbers, not text |

**IMS sampling rate.** The shaft line sits at 33.67 cycles per file in all three tests: 2,020 rpm if the rate is
20,480 Hz, or 1,973 rpm if it is 20,000 Hz. Both are close to the nominal 2,000, so the data can't decide. Orders of shaft
speed don't depend on the answer.

![Vibration over each run-to-failure test](../reports/figures/01_run_to_failure_rms.png)

**Warning time varies widely.** XJTU-SY Bearing1_4 changes little until its last one-minute file. Bearing3_5 begins to
change within about 10 minutes, so a "first 20% is healthy" rule would put damage in its baseline.

## Split plan

The unit is always the physical bearing. No bearing is ever on both sides, and thresholds are chosen on training
bearings only.

1. **Leaky (for contrast only).** Random windows from the same recordings.
2. **By bearing.**
   - CWRU: each end, fault type, size and outer race position counts as one bearing: 28 faulty ones. This is an
     assumption, because CWRU publishes no serial numbers. A bearing's loads and both sampling rates stay together.
   - CWRU has only **two healthy bearings**, one per end. It can support fault *type* results, but not a
     false-alarm rate.
   - Paderborn: split by bearing code, keeping all 80 files together.
3. **Machined to real damage, same rig.** Train on Paderborn's machined faults, test on its real damage. This separates
   the effect of damage type from the effect of the rig. The healthy bearings are divided between the two sides.
4. **Cross-rig.** Train on CWRU, test on Paderborn's real damage, on classes both have: healthy, inner, outer.
   Paderborn has no rolling element faults. Its mixed-damage bearings (KB23, KB24, KB27) are reported separately.
5. **Run-to-failure.** XJTU-SY: leave one bearing out, and also leave one operating condition out. IMS: tested as a
   separate rig. Its four bearings per test share a shaft, so a test is split as a whole.

## Decisions

- **Cross-rig question: go,** for healthy, inner and outer race only. The defect lines appear where geometry predicts
  on all four rigs, including real damage.
- **Lead dataset for remaining life: XJTU-SY** (15 failures, regular sampling). IMS (4 named faults) is the outside check. These
  are accelerated tests lasting 42 minutes to 42 hours, so report warning time as a share of life as well as in minutes.
- **Prior work changes the pitch.** Vieira et al. (*Mechanical Systems and Signal Processing* 258, 2026, 114640;
  [arXiv 2509.22267](https://arxiv.org/abs/2509.22267)) already compare leaky and by-bearing splits on CWRU, Paderborn
  and Ottawa. Their network scores 100% macro AUROC on CWRU with leaked segments and about 63–64% without. They do not
  test across rigs, or cover warning time, remaining life or maintenance cost. Cite them for the leakage result, and
  lead with those four.

## Still open

- KA08, once Paderborn's server returns. The other 31 bearings are all here: 80 files each, 2,480 in all, none unreadable.
- A primary source for the IMS geometry (Qiu et al. 2006 is the likely one).
