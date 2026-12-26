"""Check every Paderborn file: length, speed, load and torque against the nominal setting, dead or clipped or repeated
signals. Damage labels are in data/paderborn_manifest.csv (Lessmeier et al. 2016, tables 4, 5 and 7).
Writes reports/audit_paderborn.csv.
"""
import hashlib
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.io import loadmat

from bvib import io

DIR = io.RAW / "paderborn" / "unpacked"


def audit(path):
    rpm, torque, force, bearing, rep = re.fullmatch(r"N(\d+)_M(\d+)_F(\d+)_(K[AIB]?\d+)_(\d+)", path.stem).groups()
    row = {"file": path.name, "folder": path.parent.name, "bearing": bearing, "rep": int(rep),
           "setting": path.stem.split("_K")[0], "rpm_nom": int(rpm) * 100, "torque_nom": int(torque) / 10, "force_nom": int(force) * 100}
    try:
        top = loadmat(path, squeeze_me=True, struct_as_record=False)
    except Exception as e:  # noqa: BLE001  a file that won't load is a finding, not a crash
        return row | {"error": f"{type(e).__name__}: {e}"}
    name = next(k for k in top if not k.startswith("__"))
    y = {c.Name: np.asarray(c.Data, float) for c in top[name].Y}
    x = y["vibration_1"]
    c, peak = x - x.mean(), np.abs(x).max()
    return row | {"name_ok": name == path.stem, "n": x.size, "nan": int(np.isnan(x).sum()), "rpm": y["speed"].mean(),
                  "rpm_sd": y["speed"].std(), "force": y["force"].mean(), "torque": y["torque"].mean(),
                  "temp": y["temp_2_bearing_module"].mean(), "mean": x.mean(), "rms": c.std(), "kurtosis": (c**4).mean() / c.var()**2,
                  "peak": peak, "at_peak": int((np.abs(x) >= .9999 * peak).sum()), "md5": hashlib.md5(x.tobytes()).hexdigest()}


if __name__ == "__main__":
    with ProcessPoolExecutor(16) as ex:
        a = pd.DataFrame(ex.map(audit, sorted(DIR.rglob("*.mat")), chunksize=8))
    a.to_csv(io.ROOT / "reports/audit_paderborn.csv", index=False, float_format="%.5g")
    if "error" in a:
        print("won't load:\n", a[a.error.notna()][["file", "error"]].to_string())
        a = a[a.error.isna()]
    man = pd.read_csv(io.ROOT / "data/paderborn_manifest.csv")
    print(len(a), "files,", a.bearing.nunique(), "bearings; missing:", sorted(set(man.bearing) - set(a.bearing)))
    print("files per bearing and setting:", a.groupby(["bearing", "setting"]).size().value_counts().to_dict())
    print("wrong folder", (a.folder != a.bearing).sum(), "| wrong inner name:", a[~a.name_ok.astype(bool)].file.tolist(), "| NaN", a.nan.sum())
    print("samples:", a.n.describe()[["min", "50%", "max"]].to_dict(), "| short (<250k):", a[a.n < 250000][["file", "n"]].values.tolist())
    print("repeated signals:", a[a.duplicated("md5", keep=False)].file.tolist())
    print("20+ samples at peak:", a[a.at_peak >= 20][["file", "at_peak", "peak"]].values.tolist())
    print("speed off by >1%:", a[(a.rpm / a.rpm_nom - 1).abs() > .01][["file", "rpm"]].values.tolist()[:20])
    print(a.groupby("setting")[["rpm", "rpm_sd", "force", "torque", "temp"]].agg(["min", "median", "max"]).round(2).T.to_string())
    med = a.groupby(["bearing", "setting"])[["rms", "force"]].transform("median")
    print("rms over 2x or under half its group:", a[(a.rms > 2 * med.rms) | (a.rms < med.rms / 2)][["file", "rms"]].values.tolist())
    print("force off by >25%:", a[(a.force / a.force_nom - 1).abs() > .25].groupby(["bearing", "setting"]).size().to_dict())
    t = a[a.setting == "N15_M07_F10"].groupby("bearing")[["rms", "kurtosis", "temp"]].median().round(2)
    print(man.set_index("bearing")[["fault", "origin", "extent"]].join(t).to_string())
