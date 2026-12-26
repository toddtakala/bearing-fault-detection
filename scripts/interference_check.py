"""Can Paderborn's electrical-like interference alone tell damaged bearings from healthy ones? It uses the 18-20 kHz band.
Writes reports/tables/interference_check.csv."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from bvib import io

BAND = 18000
d = pd.read_parquet(io.ROOT / "data/processed/bands_paderborn.parquet").query("lo == @BAND")
d = d.merge(pd.read_csv(io.ROOT / "data/paderborn_manifest.csv", keep_default_na=False), on="bearing")
d["line"] = np.maximum(d.bpfo, d.bpfi)
rows = []
for origin in ("machined", "real"):
    g = d[(d.origin == origin) | (d.fault == "healthy")]
    for f in ("sk", "line"):
        w = 1 / g.groupby("bearing")[f].transform("size")
        rows.append({"origin": origin, "feature": f, "auc": roc_auc_score(g.fault != "healthy", g[f], sample_weight=w),
                     "healthy_median": g[g.fault == "healthy"][f].median(), "damaged_median": g[g.fault != "healthy"][f].median()})
t = pd.DataFrame(rows)
t.to_csv(io.ROOT / "reports/tables/interference_check.csv", index=False, float_format="%.3f")
print(t.round(2).to_string())
