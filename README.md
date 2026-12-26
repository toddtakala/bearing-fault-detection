# Bearing fault detection and warning time from vibration data

[![tests](https://github.com/toddtakala/bearing-fault-detection/actions/workflows/tests.yml/badge.svg)](https://github.com/toddtakala/bearing-fault-detection/actions/workflows/tests.yml)

How early can vibration show that a bearing is failing, and does the answer hold on a machine the model has never seen? Five public test-rig datasets, scored on bearings and rigs held out
from training.

![The live dashboard with four bearings](reports/figures/60_live_dashboard.png)

## Results

| Question | Answer | Details |
|---|---|---|
| Does the alarm catch failures? | 18 of 19: 14 of 15 on held-out bearings, and 4 of 4 on a second rig with nothing retuned | [Alarms](docs/detection.md) |
| Does it carry to a third rig? | **Not cleanly.** On FEMTO, added afterwards, the same limits gave 3.4 false alarms per 1,000 and acting on them cost as much as running to failure. Damage there ran its course in a median of 9 minutes | [Later checks](docs/checks.md) |
| How much warning does it give? | Median 1.6 hours in accelerated tests. 13 of 15 bearings gave at least 15 minutes, and only 5 gave two hours | [Alarms](docs/detection.md) |
| How often is it wrong? | 2.35 false alarms per 1,000 healthy recordings, or 0.94 if the fault line must agree, which misses one more failure | [Alarms](docs/detection.md) |
| Can it name the damaged part? | A classifier that scores 97% on shuffled windows scores 44% on new bearings, where guessing gets 33%. A simple fault-line rule holds at about 80% | [Diagnosis](docs/diagnosis.md) |
| Can it forecast the hours left? | **No.** Typically off by a factor of 2.2, and worse on the other rig. It can judge the risk of failing within the hour (AUC 0.81), on the rig it learned from | [Remaining life](docs/life.md) |
| Is acting on the alarm worth it? | From about twice the cost of a planned change. If a failure costs ten, it cuts the cost to 47% of running to failure (90% interval 24–76%). With the limit chosen by cost on other bearings, a rise of about 75%, it is 33% | [Decision](docs/decision.md) |
| Does it run live? | Yes, in a container held to 1 CPU and 1 GB, with no recording lost when connections were cut. Tested on a laptop and not on a real gateway | [Live service](docs/edge.md) |

These are test rigs with accelerated wear, and 19 failures is a small number (36 with the third rig). The times don't carry over to machines in service.

## Where to start

- **The story, for any reader:** [the illustrated case study](https://toddtakala.derkooh.com/projects/bearing-vibration-study/).
- **The main results, recomputed in a few seconds without the raw data:** [warning time and false alarms](notebooks/01_warning_and_false_alarms.ipynb), then [honest testing and cost](notebooks/02_honest_testing_and_cost.ipynb).
- **The data and its problems:** [data inventory and split plan](docs/data.md), and [the features and how they were checked](docs/features.md).
- **Checks and experiments made afterwards:** [the sensors and sampling, control charts with memory, an uncertainty budget, a baseline that follows drift, and signal conditioning before diagnosis](docs/checks.md). None changed a result. The alarm limit is set by how much healthy bearings drift, and not by measurement noise. Following the drift cut false alarms but gave no earlier warning. One horizontal sensor and half the sampling rate were enough. A looser limit than the published one, a rise of 75–100%, is cheaper on all three rigs.

| Folder | Contents |
|---|---|
| `src/bvib/` | Loaders, features, alarms, diagnosis, life models, cost models and the streaming detector |
| `scripts/` | One script per analysis step, in the order below |
| `edge/` | The live service: detector, sender, recorder, dashboard and Dockerfile |
| `reports/` | Result tables and figures |
| `.github/workflows/` | Tests on every change. `scripts/gate.py` refuses a detector that catches fewer failures or raises more false alarms |

The documents refer to phases: 0 data audit, 1 features, 2 alarms, 3 diagnosis, 4 remaining life, 5 cost of acting, 6 live service.

**Not done:** a notification through a real service.

**Left out:** a run on a real ARM processor. The ARM image has only been tested under emulation.

## Set up

**Run the tests** (Python 3.12, no data download needed; tests that need raw data skip themselves):

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e ".[test]"
PYTHONPATH=src:scripts .venv/bin/python -m pytest
PYTHONPATH=src:scripts .venv/bin/python scripts/gate.py      # the release gate
```

The notebooks need only the environment below. Everything else needs the raw data, about 50 GB with its archives.

```bash
conda env create -f environment.yml && conda activate bvib
export PYTHONPATH=src:scripts

python scripts/download_data.py cwru
python scripts/download_data.py paderborn          # 5.2 GB, from Zenodo
scripts/download_xjtu.sh                           # 4.4 GB, 12 GB unpacked
(cd data/raw/xjtu && 7z x XJTU-SY_Bearing_Datasets.part01.rar)
mkdir -p data/raw/ims && curl -fL -o data/raw/ims/IMS.zip https://data.nasa.gov/docs/legacy/IMS.zip
scripts/unpack_ims.sh
scripts/unpack_paderborn.sh                        # 20 GB unpacked
python scripts/download_data.py femto              # optional third rig: 750 MB, 3 GB unpacked

python scripts/build_cwru_manifest.py
python scripts/audit_cwru.py; python scripts/audit_ims.py; python scripts/audit_xjtu.py; python scripts/audit_paderborn.py
python scripts/phase0_tables.py; python scripts/phase0_figures.py
python scripts/extract_features.py                 # about 100 s on 20 cores
python scripts/extract_bands.py
python scripts/validate_features.py; python scripts/compare_bands.py
python scripts/check_load_and_sidebands.py; python scripts/interference_check.py; python scripts/phase1_figures.py
python scripts/extract_velocity.py
python scripts/detect_faults.py; python scripts/detect_faults.py --alt-onset
python scripts/detect_sensitivity.py; python scripts/finish_detection.py; python scripts/phase2_figures.py
python scripts/extract_windows.py; python scripts/diagnose_faults.py; python scripts/phase3_figures.py
python scripts/diagnose_reference.py
python scripts/extract_waves.py; python scripts/diagnose_network.py        # PyTorch on the CPU, up to an hour on 20 cores
python scripts/predict_life.py; python scripts/predict_life.py --running-time; python scripts/finish_life.py; python scripts/phase4_figures.py
python scripts/life_risk.py; python scripts/risk_figure.py; python scripts/tune_life.py
python scripts/decide.py; python scripts/finish_decision.py; python scripts/phase5_figures.py
python scripts/export_machines.py; python scripts/check_stream.py; python scripts/gate.py
python scripts/check_container.py; python scripts/check_first_start.py   # these need Docker and edge/make_secrets.sh (docs/edge.md)
jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
pytest
```

Raw data stays out of git. Sources and terms are in [docs/data.md](docs/data.md).

## License and data

The code is under the [MIT License](LICENSE). The recordings belong to their publishers and aren't included. The tables, figures and the
gate's indicator file are results computed from them.

- **Paderborn** (Lessmeier and others, PHM Society European Conference, 2016) is licensed CC BY-NC 4.0, so results drawn from it are for
  non-commercial use.
- **XJTU-SY** (Wang and others, *IEEE Transactions on Reliability* 69(1), 2020) and **FEMTO** (Nectoux and others, IEEE PHM 2012) ask to be cited.
- **IMS** comes from NASA's data repository, and **CWRU** from the Case Western Reserve University Bearing Data Center.

This is an independent study and isn't affiliated with any of them. [docs/data.md](docs/data.md) has each source and its terms.
