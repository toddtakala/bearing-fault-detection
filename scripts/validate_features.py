"""Phase 1 check: do the defect-line features find known faults? No model and no tuning, on CWRU and Paderborn.

For each way of measuring a line: how well the fault's own line separates that fault from healthy recordings (AUC), and
how often it is the strongest of the three lines. Recordings are weighted so every bearing counts once.
Writes reports/tables/feature_check.csv.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from bvib import io

LINE = {"outer": "bpfo", "inner": "bpfi", "ball": "bsf2"}
WAYS = {"b_": "band with the strongest line", "f_": "fixed 2-6 kHz", "k_": "kurtogram below 6 kHz", "ku_": "kurtogram, full spectrum", "fl_": "fixed 2-6 kHz, whole record"}


def load():
    c = pd.read_parquet(io.ROOT / "data/processed/features_cwru.parquet").assign(rig="CWRU", origin="machined", extent=lambda d: d.mils)
    man = pd.read_csv(io.ROOT / "data/paderborn_manifest.csv", keep_default_na=False)
    p = pd.read_parquet(io.ROOT / "data/processed/features_paderborn.parquet").merge(man, on="bearing").assign(rig="Paderborn")
    return pd.concat([c, p], ignore_index=True)


def auc(pos, neg, col):
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    w = np.r_[1 / pos.groupby("bearing")[col].transform("size"), 1 / neg.groupby("bearing")[col].transform("size")]
    return roc_auc_score(y, np.r_[pos[col], neg[col]], sample_weight=w)


def check(d):
    rows = []
    for (rig, origin, fault), g in d[d.fault.isin(LINE)].groupby(["rig", "origin", "fault"]):
        healthy = d[(d.rig == rig) & (d.fault == "healthy")]
        for pre, way in WAYS.items():
            col = pre + LINE[fault]
            top = g[[pre + v for v in LINE.values()]].idxmax(axis=1) == col
            rows.append({"rig": rig, "origin": origin, "fault": fault, "bearings": g.bearing.nunique(), "way": way,
                         "auc": auc(g, healthy, col), "line_db": g.groupby("bearing")[col].median().median(),
                         "healthy_db": healthy.groupby("bearing")[col].median().median(), "strongest": top.groupby(g.bearing).mean().mean()})
        rows += [{"rig": rig, "origin": origin, "fault": fault, "bearings": g.bearing.nunique(), "way": k, "auc": auc(g, healthy, k)}
                 for k in ("kurtosis", "crest", "rms", "ku_sk", "k_sk", "wav_kurtosis")]
    return pd.DataFrame(rows)


XJTU_FAULTS = {"Bearing1_1": "outer", "Bearing1_2": "outer", "Bearing1_3": "outer", "Bearing1_4": "cage", "Bearing1_5": "inner+outer",
               "Bearing2_1": "inner", "Bearing2_2": "outer", "Bearing2_3": "cage", "Bearing2_4": "outer", "Bearing2_5": "outer",
               "Bearing3_1": "outer", "Bearing3_2": "inner+ball+cage+outer", "Bearing3_3": "inner", "Bearing3_4": "inner",
               "Bearing3_5": "outer"}


def failures(pre="f_"):
    """Life tests: rise of each line from the first 5% of life to its highest level (median of 5 files) after that."""
    x = pd.read_parquet(io.ROOT / "data/processed/features_xjtu.parquet").query("sensor == 'h'")
    m = pd.read_parquet(io.ROOT / "data/processed/features_ims.parquet")
    groups = [(f"XJTU {b[7:]}", XJTU_FAULTS[b], g.sort_values("minute")) for b, g in x.groupby("bearing")]
    groups += [(f"IMS {t}, bearing {b}", io.IMS_FAULTS[t, b], g.sort_values("time")) for (t, b), g in m.groupby(["test", "bearing"])
               if (t, b) in io.IMS_FAULTS for g in [g[g.channel == g.channel.min()]]]
    rows = []
    for name, fault, g in groups:
        n0 = max(5, len(g) // 20)
        s = g[[pre + v for v in (*LINE.values(), "ftf")]]
        rise = (s.rolling(5, min_periods=1).median().iloc[n0:].max() - s.iloc[:n0].median()).rename(lambda c: c[len(pre):])
        rows.append({"bearing": name, "failed": fault} | rise.to_dict() | {"largest": rise.idxmax()})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = load()
    t = check(d)
    t.to_csv(io.ROOT / "reports/tables/feature_check.csv", index=False, float_format="%.3f")
    print(t.pivot_table(index="way", columns=["rig", "origin", "fault"], values="auc", sort=False).round(2).to_string())
    print(t.dropna().pivot_table(index="way", columns=["rig", "origin", "fault"], values="strongest", sort=False).round(2).to_string())
    print(t.dropna().pivot_table(index="way", columns=["rig", "origin", "fault"], values=["line_db", "healthy_db"], sort=False).round(1).to_string())
    life = failures()
    life.to_csv(io.ROOT / "reports/tables/life_test_lines.csv", index=False, float_format="%.3g")
    print(life.round(1).to_string())
