"""Settings for every simulated machine: edge/machines.json. Each XJTU-SY bearing gets limits learned from the other 14, and IMS gets limits from all 15 (the Phase 2 setting)."""
import json

import finish_detection as N
from bvib import detect as D
from bvib import geometry as geo
from bvib import io
from extract_features import IMS_SHAFT_HZ

if __name__ == "__main__":
    xj, ims = N.setup()
    out = {}
    for r in xj + ims:
        g = geo.XJTU if r.rig == "XJTU" else geo.IMS
        out[f"{r.rig.lower()}-{r.name}"] = {
            "fs": io.FS[r.rig.lower()], "samples": 32768 if r.rig == "XJTU" else 20480, "shaft_hz": io.XJTU_SHAFT_HZ[int(r.name[0])] if r.rig == "XJTU" else IMS_SHAFT_HZ, "baseline": D.N0[r.rig],
            "limits": {"rms": N.limits("RMS", xj, r)[1], "line": N.limits(N.LINE, xj, r)[1]}, "bearing": {"n": g.n, "d": g.d, "D": g.D, "angle": g.angle}}
    (io.ROOT / "edge/machines.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(out), "machines;", out["xjtu-3_1"])
