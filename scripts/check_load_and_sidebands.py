"""Load and speed: how features shift between settings, and whether scaling by healthy running fixes it. Then sidebands
and wavelets on both rigs. Writes reports/tables/load_check.csv and reports/tables/other_features.csv."""
import pandas as pd

from bvib import io
from validate_features import auc, load

d = load()
d["fault"] = d.fault.astype(str)
p = d[d.rig == "Paderborn"].copy()
base = "N15_M07_F10"

# 1. shift of each feature from the base setting, within bearing
rows = []
for f, how in (("rms", "ratio"), ("kurtosis", "ratio"), ("f_bpfo", "diff"), ("f_bpfi", "diff")):
    g = p[p.fault.isin({"rms": ["healthy", "inner", "outer"], "kurtosis": ["healthy", "inner", "outer"], "f_bpfo": ["outer"], "f_bpfi": ["inner"]}[f])]
    w = g.pivot_table(index="bearing", columns="setting", values=f, aggfunc="median")
    s = w.div(w[base], axis=0) if how == "ratio" else w.sub(w[base], axis=0)
    rows.append({"feature": f, "unit": how} | s.median().to_dict())
print("median shift from the 1500 rpm, 0.7 Nm, 1000 N setting:\n", pd.DataFrame(rows).round(2).to_string())

# 2. AUC with all settings pooled, raw and scaled by the other healthy bearings' median at the same setting; and by setting
healthy = p[p.fault == "healthy"]
def scaled(f):
    out = pd.Series(index=p.index, dtype=float)
    for (b, s), g in p.groupby(["bearing", "setting"]):
        out[g.index] = g[f] / healthy[(healthy.setting == s) & (healthy.bearing != b)][f].median()
    return out
p["rms_scaled"], p["kurtosis_scaled"] = scaled("rms"), scaled("kurtosis")
rows = []
for fault, line in (("inner", "f_bpfi"), ("outer", "f_bpfo")):
    g, h = p[p.fault == fault], p[p.fault == "healthy"]
    for f in ("rms", "rms_scaled", "kurtosis", "kurtosis_scaled", line):
        rows.append({"fault": fault, "feature": f, "pooled": auc(g, h, f)}
                    | {s: auc(g[g.setting == s], h[h.setting == s], f) for s in sorted(p.setting.unique())})
t = pd.DataFrame(rows)
t.to_csv(io.ROOT / "reports/tables/load_check.csv", index=False, float_format="%.3f")
print("\nAUC by setting:\n", t.round(2).to_string())
c = d[d.rig == "CWRU"]
print("\nCWRU line AUC by motor load (hp):", {(f, int(l)): round(auc(c[(c.fault == f) & (c.load == l)], c[(c.fault == "healthy") & (c.load == l)], v), 2)
      for f, v in (("inner", "f_bpfi"), ("outer", "f_bpfo")) for l in range(4)})

# 3. sidebands: does turning with the shaft separate inner from outer? wavelets: do they carry over?
d["inner_minus_outer"] = d.f_bpfi - d.f_bpfo
rows = []
for (rig, origin), g in d[d.fault.isin(["inner", "outer"])].groupby(["rig", "origin"]):
    i, o, h = g[g.fault == "inner"], g[g.fault == "outer"], d[(d.rig == rig) & (d.fault == "healthy")]
    for f in ("f_bpfi", "f_bpfi_side", "inner_minus_outer"):
        rows.append({"rig": rig, "origin": origin, "feature": f, "question": "inner against outer", "auc": auc(i, o, f)})
    for f in ("f_bpfi_side", "wav_kurtosis", "wav_share1", "wav_share2", "wav_share3", "wav_share4", "share_2500_6000", "shaft1"):
        rows.append({"rig": rig, "origin": origin, "feature": f, "question": "inner against healthy", "auc": auc(i, h, f)})
        rows.append({"rig": rig, "origin": origin, "feature": f, "question": "outer against healthy", "auc": auc(o, h, f)})
g, h = c[c.fault == "ball"], c[c.fault == "healthy"]
for f in ("f_bsf2", "f_bsf2_side", "f_bsf", "f_ftf"):
    rows.append({"rig": "CWRU", "origin": "machined", "feature": f, "question": "ball against healthy", "auc": auc(g, h, f)})
    for e in ("DE", "FE"):
        rows.append({"rig": f"CWRU {e}", "origin": "machined", "feature": f, "question": "ball against healthy", "auc": auc(g[g.end == e], h[h.end == e], f)})
t = pd.DataFrame(rows)
t.to_csv(io.ROOT / "reports/tables/other_features.csv", index=False, float_format="%.3f")
print("\n", t.pivot_table(index=["question", "feature"], columns=["rig", "origin"], values="auc").round(2).to_string())
