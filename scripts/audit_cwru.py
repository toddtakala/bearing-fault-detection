"""Check every CWRU file: channels, length, speed, dead or clipped signals, and repeated data. Writes reports/audit_cwru.csv."""
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat

ROOT = Path(__file__).resolve().parents[1]


def audit(number):
    path = ROOT / "data/raw/cwru" / f"{number}.mat"
    if not path.exists():
        return [{"file": number, "channel": "MISSING"}]
    m = loadmat(path)
    keys = [k for k in m if not k.startswith("__")]
    rpm = [float(m[k].squeeze()) for k in keys if k.upper().endswith("RPM")]
    out = []
    for k in keys:
        if not k.endswith("_time"):
            continue
        x = m[k].squeeze().astype(float)
        peak = np.abs(x).max()
        out.append({"file": number, "key": k, "channel": k.split("_")[-2], "n": x.size, "rpm": rpm[0] if rpm else None,
                    "mean": x.mean(), "rms": x.std(), "kurtosis": ((x - x.mean())**4).mean() / x.var()**2,
                    "peak": peak, "at_peak": int((np.abs(x) >= peak * 0.9999).sum()), "nan": int(np.isnan(x).sum()),
                    "md5": hashlib.md5(x.tobytes()).hexdigest()})
    return out


if __name__ == "__main__":
    man = pd.read_csv(ROOT / "data/cwru_manifest.csv")
    with ProcessPoolExecutor(8) as ex:
        a = pd.DataFrame([r for rs in ex.map(audit, man.file) for r in rs])
    a = a.merge(man, on="file")
    (ROOT / "reports").mkdir(exist_ok=True)
    a.to_csv(ROOT / "reports/audit_cwru.csv", index=False, float_format="%.5g")
    ok = a[a.channel != "MISSING"]
    print("missing files:", sorted(a[a.channel == "MISSING"].file))
    print("key number differs from file:", ok[ok.key.str.extract(r"X(\d+)")[0].astype(float) != ok.file][["file", "key"]].values.tolist())
    print("no rpm:", sorted(ok[ok.rpm.isna()].file.unique()))
    print("files by channels:", ok.groupby("file").channel.agg(lambda s: "+".join(sorted(s))).value_counts().to_dict())
    print("clipped (50+ samples at peak):\n", ok[ok.at_peak >= 50][["file", "label", "channel", "n", "peak", "at_peak"]].to_string())
    print("repeated signals:\n", ok[ok.duplicated("md5", keep=False)].sort_values("md5")[["file", "label", "fs", "channel"]].to_string())
    print("samples:\n", ok.groupby(["fault_end", "fs"], dropna=False).n.describe()[["count", "min", "50%", "max"]])
    print("rpm by load:\n", ok.groupby("load_hp").rpm.describe()[["min", "50%", "max"]])
