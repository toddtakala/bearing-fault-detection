"""Load one recording from each dataset, with the faults found in the Phase 0 audit handled here and nowhere else."""
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
FS = {"cwru_normal": 48000, "ims": 20480, "xjtu": 25600, "paderborn": 64000, "femto": 25600}

# --- CWRU -------------------------------------------------------------------------------------------------------------

@cache
def cwru_manifest():
    return pd.read_csv(ROOT / "data" / "cwru_manifest.csv", dtype={"clock": str}).set_index("file")


def load_cwru(file, channel="DE"):
    """Signal, sampling rate and shaft speed (rpm) of one file.

    Files 99, 175 and 217 also hold another recording's signals, so the key must match the file number. Files 174 and
    3001-3008 hold a single recording under a different number, which is accepted only because it's the only one there.
    """
    m = loadmat(RAW / "cwru" / f"{file}.mat")
    row = cwru_manifest().loc[file]
    prefixes = {k[:4] for k in m if k.endswith("_time")}
    prefix = f"X{file:03d}"
    if prefix not in prefixes:
        if len(prefixes) != 1:
            raise ValueError(f"{file}.mat: no {prefix} signal, and more than one other recording: {sorted(prefixes)}")
        prefix = prefixes.pop()
    x = m[f"{prefix}_{channel}_time"].squeeze().astype(float)
    nominal = {0: 1797, 1: 1772, 2: 1750, 3: 1730}[row.load_hp]  # ten files don't record their speed
    rpm = float(m[f"{prefix}RPM"].squeeze()) if f"{prefix}RPM" in m else float(nominal)
    fs = FS["cwru_normal"] if row.fault_end == "normal" else int(row.fs)
    return x, fs, rpm

# --- IMS --------------------------------------------------------------------------------------------------------------

_IMS_DIR = {1: "1st/1st_test", 2: "2nd/2nd_test", 3: "3rd/4th_test/txt"}
_IMS_DEAD = {2: 2, 3: 1}  # final files recorded after the rig stopped (rms near zero)
# Which channels sit on which bearing, and what the readme says failed.
IMS_CHANNELS = {1: {1: (0, 1), 2: (2, 3), 3: (4, 5), 4: (6, 7)}, 2: {b: (b - 1,) for b in range(1, 5)},
                3: {b: (b - 1,) for b in range(1, 5)}}
IMS_FAULTS = {(1, 3): "inner", (1, 4): "ball", (2, 1): "outer", (3, 3): "outer"}


def ims_files(test):
    files = sorted((RAW / "ims" / _IMS_DIR[test]).iterdir())
    return files[:len(files) - _IMS_DEAD.get(test, 0)]


def ims_time(path):
    return pd.to_datetime(path.name, format="%Y.%m.%d.%H.%M.%S")


def load_ims(path):
    """Array of shape (20480, channels). The true rate is 20,000 or 20,480 Hz: use shaft orders, not Hz (docs/data.md)."""
    return pd.read_csv(path, sep="\t", header=None, dtype=np.float32).to_numpy(float)

# --- XJTU-SY ----------------------------------------------------------------------------------------------------------

XJTU_SHAFT_HZ = {1: 35.0, 2: 37.5, 3: 40.0}


def xjtu_files(condition, index):
    d = next((RAW / "xjtu" / "XJTU-SY_Bearing_Datasets").glob(f"*/Bearing{condition}_{index}"))
    return sorted(d.glob("*.csv"), key=lambda p: int(p.stem))  # 1.csv, 2.csv, ... 10.csv: sort as numbers


def load_xjtu(path):
    """Array of shape (32768, 2): horizontal, vertical."""
    return pd.read_csv(path).to_numpy(float)

# --- FEMTO (PRONOSTIA) --------------------------------------------------------------------------------------------------

FEMTO_SHAFT_HZ = {1: 30.0, 2: 27.5, 3: 25.0}
FEMTO_SETS = {"Learning_set": ("1_1", "1_2", "2_1", "2_2", "3_1", "3_2"),
              "Full_Test_Set": ("1_3", "1_4", "1_5", "1_6", "1_7", "2_3", "2_4", "2_5", "2_6", "2_7", "3_3")}


def femto_files(name):
    """Vibration files of one of the 17 complete runs, in order. Test_set holds the same runs cut short and is not used."""
    top = next((RAW / "femto").glob("*/Learning_set")).parent
    folder = next(s for s, names in FEMTO_SETS.items() if name in names)
    return sorted((top / folder / f"Bearing{name}").glob("acc_*.csv"))


def load_femto(path):
    """Seconds since midnight, and an array of shape (2560, 2): horizontal, vertical, in g. Some runs use ';' between columns."""
    with open(path) as f:
        sep = ";" if ";" in f.readline() else ","
    a = pd.read_csv(path, header=None, sep=sep).to_numpy(float)
    return a[0, 0] * 3600 + a[0, 1] * 60 + a[0, 2] + a[0, 3] / 1e6, a[:, 4:6]

# --- Paderborn --------------------------------------------------------------------------------------------------------

PADERBORN_SKIP = {
    "N09_M07_F10_KA04_18", "N15_M07_F04_KA04_19", "N15_M07_F04_KA04_15", "N15_M07_F04_KA04_20",  # copies of 17, 5, 6, 6
    "N09_M07_F10_KA04_13",  # shaft speed swings during the recording
}

def paderborn_files():
    """Every file but the repeats and the one with an unsteady speed (scripts/audit_paderborn.py)."""
    files = sorted((RAW / "paderborn" / "unpacked").rglob("*.mat"))
    return [p for p in files if p.stem not in PADERBORN_SKIP]


def load_paderborn(path):
    """Vibration signal at 64 kHz, and the mean shaft speed in rpm."""
    top = loadmat(path, squeeze_me=True, struct_as_record=False)
    rec = next(v for k, v in top.items() if not k.startswith("__"))
    y = {c.Name: np.asarray(c.Data, float) for c in rec.Y}
    return y["vibration_1"], FS["paderborn"], float(y["speed"].mean())
