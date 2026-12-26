"""Phase 0 tables: predicted against measured defect lines, and when each bearing's vibration first doubles.

The second is a description made with the whole record in hand, not a detector: Phase 2 sets alarm limits on training bearings.
Writes reports/tables/defect_lines.csv and reports/tables/rms_doubling.csv.
"""
import numpy as np
import pandas as pd

from bvib import geometry as geo
from bvib import io
from phase0_figures import envelope_orders, panels_spectra

TABLES = io.ROOT / "reports" / "tables"
RUN = 3  # files in a row at 2x or more; a rise that lasts to the final file also counts


def lines():
    rows = []
    for title, brg, key, band, recs, _ in panels_spectra():
        want = brg.orders[key]
        o, s = envelope_orders(*recs[1][:2], recs[1][2], band)
        near = np.abs(o / want - 1) < 0.03
        k = np.flatnonzero(near)[s[near].argmax()]
        rows.append({"recording": title, "line": key.upper(), "predicted": want, "measured": o[k],
                     "difference_pct": 100 * (o[k] / want - 1), "resolution": o[1] - o[0],
                     "times_median": s[k] / np.median(s[(o > 0.3) & (o < 20)])})
    return pd.DataFrame(rows)


def first_double(r):
    up = np.append(r >= 2, [True] * (RUN - 1))
    return next((i for i in range(len(r)) if up[i:i + RUN].all()), None)


def doubling():
    rows = []
    for b, g in pd.read_csv(io.ROOT / "reports/audit_xjtu.csv").groupby("bearing"):
        r = (g.rms_h / g.rms_h.iloc[:max(5, len(g) // 20)].median()).to_numpy()
        i = first_double(r)
        rows.append({"rig": "XJTU-SY", "bearing": b, "life_h": len(g) / 60, "warning_h": (len(g) - 1 - i) / 60, "final": r[-1]})
    ims = pd.read_csv(io.ROOT / "reports/audit_ims.csv")
    ims = ims[ims.rms > 0.01]
    for (t, brg), fault in io.IMS_FAULTS.items():
        g = ims[(ims.test == {1: "1st", 2: "2nd", 3: "3rd"}[t]) & (ims.ch == io.IMS_CHANNELS[t][brg][0] + 1)].sort_values("file")
        when = pd.to_datetime(g.file, format="%Y.%m.%d.%H.%M.%S").to_numpy()
        r = (g.rms / g.rms.iloc[:max(5, len(g) // 20)].median()).to_numpy()
        h = lambda a, b: (b - a) / np.timedelta64(1, "h")  # noqa: E731
        rows.append({"rig": "IMS", "bearing": f"test {t}, bearing {brg} ({fault})", "life_h": h(when[0], when[-1]),
                     "warning_h": h(when[first_double(r)], when[-1]), "final": r[-1]})
    d = pd.DataFrame(rows)
    d["share_pct"] = 100 * d.warning_h / d.life_h
    return d


if __name__ == "__main__":
    TABLES.mkdir(parents=True, exist_ok=True)
    for name, t in (("defect_lines", lines()), ("rms_doubling", doubling())):
        t.to_csv(TABLES / f"{name}.csv", index=False, float_format="%.4g")
        print(t.round(3).to_string())
