"""Which band to demodulate? Seven rules, chosen on machined faults and scored once on real damage.

Detection score of a recording: the stronger of BPFO and BPFI. AUC is against healthy, each bearing counting once.
Development set: Paderborn's machined faults with healthy K001, K003, K005 (and CWRU, for rules that need no reference).
Confirmation set: Paderborn's real single-race damage with healthy K002, K004, K006.
Rules marked "ref" use healthy recordings of the development bearings; a healthy bearing is never its own reference.
Writes reports/tables/band_rules.csv.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from bvib import io

DEV, CONFIRM = ["K001", "K003", "K005"], ["K002", "K004", "K006"]
P = io.ROOT / "data/processed"
LINES = ["bpfo", "bpfi"]


def wide(d):
    """Arrays by recording and band, and one row of facts per recording."""
    w = d.pivot_table(index="file", columns="lo", values=["sk", *LINES])
    facts = d.drop_duplicates("file").set_index("file").loc[w.index, ["bearing", "setting"]]
    return facts, {k: w[k] for k in ("sk", *LINES)}


def take(m, best):
    return pd.DataFrame({k: m[k].to_numpy()[np.arange(len(best)), best] for k in LINES}, index=m["sk"].index)


def free_rules(m):
    top = np.maximum(m["bpfo"], m["bpfi"]).to_numpy()
    low = [c for c in m["sk"].columns if 2000 <= c <= 4000]
    return {"2-6 kHz bands, averaged": pd.DataFrame({k: m[k][low].mean(axis=1) for k in LINES}),
            "all bands, averaged": pd.DataFrame({k: m[k].mean(axis=1) for k in LINES}),
            "most impulsive band (kurtosis)": take(m, m["sk"].to_numpy().argmax(1)),
            "band with the strongest line": take(m, top.argmax(1))}


def ref_rules(facts, m):
    out = {"kurtosis against healthy (ref)": [], "line against healthy, best band (ref)": [], "line against healthy, averaged (ref)": []}
    for b, idx in facts.groupby("bearing").groups.items():
        ref = facts.index[facts.bearing.isin([h for h in DEV if h != b])]
        me = {k: v.loc[idx] for k, v in m.items()}
        out["kurtosis against healthy (ref)"].append(take(me, (me["sk"] / m["sk"].loc[ref].median()).to_numpy().argmax(1)))
        z = {k: (me[k] - m[k].loc[ref].mean()) / m[k].loc[ref].std() for k in LINES}
        out["line against healthy, best band (ref)"].append(pd.DataFrame({k: z[k].max(axis=1) for k in LINES}))
        out["line against healthy, averaged (ref)"].append(pd.DataFrame({k: z[k].mean(axis=1) for k in LINES}))
    return {k: pd.concat(v).loc[facts.index] for k, v in out.items()}


def score(lines, bearing, fault, pos, neg, boot=0):
    s = lines.max(axis=1).to_numpy()
    groups = {b: s[bearing == b] for b in [*pos, *neg]}

    def auc(ps, ns):
        x = np.concatenate([groups[b] for b in [*ps, *ns]])
        y = np.concatenate([np.full(len(groups[b]), i < len(ps)) for i, b in enumerate([*ps, *ns])])
        w = np.concatenate([np.full(len(groups[b]), 1 / len(groups[b])) for b in [*ps, *ns]])
        return roc_auc_score(y, x, sample_weight=w)

    want = {b: "bpfo" if fault[b] == "outer" else "bpfi" for b in pos}
    named = np.mean([(lines[bearing == b].idxmax(axis=1) == want[b]).mean() for b in pos])
    out = {"auc": auc(pos, neg), "right_race": named}
    if boot:
        rng = np.random.default_rng(0)
        r = [auc(rng.choice(pos, len(pos)), rng.choice(neg, len(neg))) for _ in range(boot)]
        out |= dict(zip(("auc_lo", "auc_hi"), np.percentile(r, [5, 95])))
    return out


if __name__ == "__main__":
    man = pd.read_csv(io.ROOT / "data/paderborn_manifest.csv", keep_default_na=False)
    fault = man.set_index("bearing").fault
    single = man[man.fault.isin(["inner", "outer"])]
    facts, m = wide(pd.read_parquet(P / "bands_paderborn.parquet"))
    have = set(facts.bearing)
    machined = [b for b in single[single.origin == "machined"].bearing if b in have]
    real = list(single[single.origin == "real"].bearing)
    b = facts.bearing.to_numpy()

    c = pd.read_parquet(P / "bands_cwru.parquet")
    c["file"] = c.file + c.bearing.where(c.fault == "healthy", "")
    cf, cm = wide(c[(c.fault != "ball") & (c.lo <= 4000)])  # the 12 kHz files stop at 6 kHz
    cfault = c.drop_duplicates("bearing").set_index("bearing").fault
    cpos, cneg = [x for x in cfault.index if cfault[x] in ("inner", "outer")], [x for x in cfault.index if cfault[x] == "healthy"]
    crules = free_rules(cm)

    rows = []
    for rule, lines in (free_rules(m) | ref_rules(facts, m)).items():
        r = {"rule": rule} | {f"dev_{k}": v for k, v in score(lines, b, fault, machined, DEV).items()}
        if rule in crules:
            r |= {f"cwru_{k}": v for k, v in score(crules[rule], cf.bearing.to_numpy(), cfault, cpos, cneg).items()}
        rows.append(r | {f"real_{k}": v for k, v in score(lines, b, fault, real, CONFIRM, boot=300).items()})
    t = pd.DataFrame(rows)
    t.to_csv(io.ROOT / "reports/tables/band_rules.csv", index=False, float_format="%.3f")
    pick = t.loc[t.dev_auc.idxmax()]
    print(t.round(2).to_string())
    print("\nchosen on machined faults:", pick.rule)
