# Bearing fault detection and warning time from vibration data

[![tests](https://github.com/toddtakala/bearing-fault-detection/actions/workflows/tests.yml/badge.svg)](https://github.com/toddtakala/bearing-fault-detection/actions/workflows/tests.yml)

How early can vibration show that a bearing is failing, and does the answer hold on a machine the model has never seen? Six public test-rig datasets and one record
from a machine in service, scored on bearings and rigs held out from training.

![The live dashboard with four bearings](reports/figures/60_live_dashboard.png)

## Results

| Question | Answer | Details |
|---|---|---|
| Does the alarm catch failures? | 18 of 19: 14 of 15 on held-out bearings, and 4 of 4 on a second rig with nothing retuned | [Alarms](docs/detection.md) |
| Does it carry to a third rig? | **Not cleanly.** On FEMTO, added afterwards, the same limits gave 3.4 false alarms per 1,000 and acting on them cost as much as running to failure. Damage there ran its course in a median of 9 minutes | [Later checks](docs/checks.md) |
| Does a limit chosen by cost hold on new data? | **On a fourth rig, yes; on a machine in service, no.** The rule was frozen first. On six Ferrara tests a 75% limit caught 6 of 6 with no false alarms and cost 10% of running to failure, against 37% for the 29% limit, and about 20% for an alarm at random. On one wind turbine bearing the alarm never sounded | [Fourth rig](docs/fourth-rig.md) |
| Would an alarm on impacts have caught the turbine? | **Yes, 15 recordings before the last, at a price.** The limit came from the test rigs and was frozen first, though the fault was already published. On the rigs, adding it to overall vibration costs 14 points more on average, and 10% of healthy records pass the same test. | [impact-alarm.md](docs/impact-alarm.md) |
| Do the alarms hold on machines in service? | **Mostly not.** Of four predictions published before the data was downloaded, one held. Overall vibration caught 6 of 10 bearing faults at a pulp mill, but was on as often for a neighboring bearing with no reported fault. Neither alarm saw the fault on a wind turbine. Both were quiet on healthy machines, once recordings were compared at the same speed | [in-service.md](docs/in-service.md) |
| How much warning does it give? | Median 1.6 hours in accelerated tests. 13 of 15 bearings gave at least 15 minutes, and only 5 gave two hours | [Alarms](docs/detection.md) |
| How often is it wrong? | 2.35 false alarms per 1,000 healthy recordings, or 0.94 if the fault line must agree, which misses one more failure | [Alarms](docs/detection.md) |
| Can it name the damaged part? | A classifier that scores 97% on shuffled windows scores 44% on new bearings, where guessing gets 33%. A simple rule on fault lines holds at about 80%, and so does logistic regression on them | [Diagnosis](docs/diagnosis.md) |
| Can it forecast the hours left? | **No.** Typically off by a factor of 2.2, and worse on the other rig. It can judge the risk of failing within the hour (AUC 0.81, 90% interval 0.68–0.90), on the rig it learned from | [Remaining life](docs/life.md) |
| Is acting on the alarm worth it? | From about twice the cost of a planned change. If a failure costs ten, it cuts the cost to 47% of running to failure (90% interval 23–82%). With the limit chosen by cost on the other rigs, a rise of 75%, the looser alarm costs 33%. The cost of monitoring is left out | [Decision](docs/decision.md) |
| Does it run live? | Yes, in a container held to 1 CPU and 1 GB, with no recording lost when connections were cut. Tested on a laptop and not on a real gateway | [Live service](docs/edge.md) |

These are accelerated tests, two of them with bearings loaded near or above their rating, and 19 failures is a small number (36 with the third rig, 42 with the fourth). The times don't carry over to machines in service.

**Two rules were frozen before they were scored,** the limit chosen by cost and the alarm on impacts. They were committed to a private working repository first,
and this public copy was updated afterwards. So its history can't prove the order.
The rules for [machines in service](docs/in-service.md) were published here before that data was downloaded.

## Where to start

- **The story, for any reader:** [the illustrated case study](https://toddtakala.derkooh.com/projects/bearing-vibration-study/).
- **The main results, recomputed in a few seconds without the raw data:** [warning time and false alarms](notebooks/01_warning_and_false_alarms.ipynb), then [honest testing and cost](notebooks/02_honest_testing_and_cost.ipynb).
- **The data and its problems:** [data inventory and split plan](docs/data.md), and [the features and how they were checked](docs/features.md).
- **How sure the numbers are:** [intervals for few bearings](docs/intervals.md). The first version of this study gave 90% intervals that were too narrow, and they are corrected here.
- **What was corrected and added on January 1, 2027:** [conclusions that were too strong, how hard the rigs load their bearings, detection by failed part, and what the saving is worth](docs/corrections.md).
- **Checks and experiments made afterwards:** [the sensors and sampling, control charts with memory, an uncertainty budget, a baseline that follows drift, and signal conditioning before diagnosis](docs/checks.md). None changed a result. The alarm limit is set by how much healthy bearings drift, and not by measurement noise. Following the drift cut false alarms but gave no earlier warning. One horizontal sensor and half the sampling rate were enough. A looser limit than the published one, a rise of 75–100%, had a lower estimated cost on all three rigs.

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
python scripts/life_risk.py; python scripts/risk_auc.py; python scripts/risk_figure.py; python scripts/tune_life.py
python scripts/decide.py; python scripts/finish_decision.py; python scripts/phase5_figures.py; python scripts/life_by_load.py; python scripts/failure_modes.py; python scripts/economics.py
python scripts/detect_onset.py; python scripts/network_seeds.py          # the second takes about an hour on 22 cores
python scripts/extract_ferrara.py; python scripts/detect_ferrara.py; python scripts/detect_windturbine.py; python scripts/fourth_rig_figure.py   # docs/fourth-rig.md says where the data comes from
python scripts/extract_impacts.py xjtu ims femto ferrara windturbine; python scripts/detect_impacts.py; python scripts/detect_windturbine_impacts.py; python scripts/check_impacts.py; python scripts/impact_figure.py   # docs/impact-alarm.md
python scripts/extract_service.py turbines; python scripts/extract_service.py mill; python scripts/score_service.py turbines; python scripts/score_service.py mill; python scripts/service_levels.py; python scripts/in_service_figure.py   # docs/in-service.md
python scripts/check_intervals.py; python scripts/paper_intervals.py      # docs/intervals.md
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
- **Ferrara** (Arpa and others, *Data in Brief* 55, 2024) is licensed CC BY 4.0.
- **The wind turbine record** (Bechhoefer and others, PHM Society conference, 2013) is licensed CC BY-NC-SA 4.0. `windturbine.csv`, `windturbine_impacts.csv` and the
  figures drawn from them carry the same terms, not the MIT License.
- **The six wind turbines** (Martin del Campo Barraza and others, Luleå University of Technology) are open access, but I found no reuse license. Only results computed from them are here.
- **The pulp mill data** (Lundström and O'Nils, *Data* 8, 2023) is licensed CC BY 4.0.
- **IMS** comes from NASA's data repository, and **CWRU** from the Case Western Reserve University Bearing Data Center.

This is an independent study and isn't affiliated with any of them. [docs/data.md](docs/data.md) has each source and its terms.
