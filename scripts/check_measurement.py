"""Can the recordings be trusted in the band the alarm uses? A check of sensors, sampling and aliasing on each rig.

Content above half the sampling rate folds back into the recording unless a filter removed it first. No dataset here documents such a filter, so this looks for
the mark one leaves: a drop in the spectrum just below half the sampling rate. CWRU recorded the same faults at 12 and 48 kHz, which allows a direct test: does the
12 kHz spectrum look like the 48 kHz one below 6 kHz, or like the 48 kHz one with everything above 6 kHz folded in?

Last, an experiment on what aliasing would do: Paderborn's 64 kHz recordings are cut to 21.3 kHz, close to the IMS rate, once properly (filtered first) and once by
keeping every third sample, which folds everything above 10.7 kHz into the recording. The alarm's two indicators are then compared.

Writes reports/tables/measurement_chain.csv, cwru_folding.csv and aliasing_experiment.csv, and figure 03_spectra_to_nyquist.png (BVIB_THEME and BVIB_FIG_DIR as in phase0_figures.py).
"""
import numpy as np
import pandas as pd
from scipy.signal import resample_poly, welch

from bvib import geometry as geo
from bvib import io, stream
from phase0_figures import BLUE, GRID, INK, MUTED, ORANGE, OUT, plt

BAND = (2000, 6000)  # the alarm's fault-line band, Hz
# Sensor ratings from the makers' pages (pcb.com, Dec 2026); recorders from the datasets' own documents. None is stated for CWRU or, on the pages found, Paderborn.
CHAIN = {"XJTU-SY": ("PCB 352C33", 10000, 50000, "DT9837, a delta-sigma recorder with built-in filters"),
         "IMS": ("PCB 353B33", 4000, 22000, "NI DAQCard-6062E, which has no anti-aliasing filter"),
         "Paderborn": ("not verified", None, None, "not verified"), "CWRU": ("not stated", None, None, "16-channel DAT recorder")}


def psd(x, fs, n, share=True):
    """Welch spectrum; as shares of the recording's power unless `share` is False."""
    f, p = welch(x - x.mean(), fs, nperseg=n)
    return f, p / p.sum() if share else p


def recordings():
    """(rig, state, signal, sampling rate) for a spread of recordings: early and late in each life test, one per Paderborn bearing, all CWRU 48 kHz drive-end files."""
    for c in (1, 2, 3):
        for b in range(1, 6):
            files = io.xjtu_files(c, b)
            for state, i in (("early", 4), ("late", len(files) - 3)):
                yield "XJTU-SY", state, io.load_xjtu(files[i])[:, 0], io.FS["xjtu"]
    for t in (1, 2, 3):
        files = io.ims_files(t)
        for state, i in (("early", 20), ("early", 60), ("late", len(files) - 20), ("late", len(files) - 5)):
            x = io.load_ims(files[i])
            for ch in range(x.shape[1]):
                yield "IMS", state, x[:, ch], io.FS["ims"]
    seen = set()
    for p in io.paderborn_files():
        bearing = p.parent.name
        if bearing not in seen and "N15_M07_F10" in p.name:
            seen.add(bearing)
            x, fs, _ = io.load_paderborn(p)
            yield "Paderborn", "early" if bearing.startswith("K0") else "late", x, fs
    m = io.cwru_manifest()
    for f, row in m[(m.fault_end != "FE") & (m.fs != 12000)].iterrows():
        x, fs, _ = io.load_cwru(f)
        yield "CWRU", "early" if row.fault == "healthy" else "late", x, fs


def cwru_folding():
    """For each fault and load recorded at both rates: is the 12 kHz spectrum closer to the 48 kHz one as it is, or with 6-24 kHz folded in?"""
    m = io.cwru_manifest()
    m = m[m.fault_end == "DE"]
    rows = []
    for label, g in m.groupby("label"):
        if set(g.fs) != {12000, 48000}:
            continue
        slow, fast = (io.load_cwru(g[g.fs == r].index[0])[0] for r in (12000, 48000))
        _, a = psd(slow, 12000, 1024)                      # 513 bins to 6 kHz
        _, b = psd(fast, 48000, 4096)                      # the same bin width, to 24 kHz
        k = np.arange(513)
        plain, folded = b[k], b[k] + b[1024 - k] + b[1024 + k] + b[2048 - k]
        bands = lambda v: np.log10(np.add.reduceat(v[1:], np.arange(0, 512, 16)) / v[1:].sum())  # noqa: E731  shares of power in 32 bands of 190 Hz
        err = [float(np.sqrt(np.mean((bands(a) - bands(v))**2)) * 10) for v in (plain, folded)]
        rows.append({"recording": label, "above_6k_share_at_48k": b[513:].sum() / b.sum(), "error_db_if_filtered": err[0], "error_db_if_folded": err[1]})
    return pd.DataFrame(rows)


def aliasing_experiment():
    """Vibration level and fault line of one recording per Paderborn bearing at 21.3 kHz, filtered first or not."""
    rows, seen = [], set()
    for p in io.paderborn_files():
        bearing = p.parent.name
        if bearing in seen or "N15_M07_F10" not in p.name:
            continue
        seen.add(bearing)
        x, fs, rpm = io.load_paderborn(p)
        clean, folded = (stream.indicators(v[:, None], fs / 3, rpm / 60, geo.PADERBORN)[0] for v in (resample_poly(x, 1, 3), x[::3]))
        _, pw = psd(x, fs, 4096)
        rows.append({"bearing": bearing, "damaged": not bearing.startswith("K0"), "power_above_new_nyquist": pw[len(pw) // 3:].sum() / pw.sum(),
                     "rms_ratio": float(np.exp(folded[0] - clean[0])), "line_db_filtered": clean[1], "line_db_folded": folded[1], "line_change_db": folded[1] - clean[1]})
    return pd.DataFrame(rows)


def main():
    spectra, rows = {}, []
    for rig, state, x, fs in recordings():
        f, p = psd(x, fs, 4096, share=False)
        spectra.setdefault((rig, state), []).append(p)
        spectra[rig, "f"] = f
    fig, axes = plt.subplots(2, 2, figsize=(8.5, 5.6))
    for ax, rig in zip(axes.flat, ("XJTU-SY", "IMS", "Paderborn", "CWRU")):
        f = spectra[rig, "f"]
        nyq, both = f[-1], np.median(spectra[rig, "early"] + spectra[rig, "late"], axis=0)
        ref = np.median(both[(f > 0.6 * nyq) & (f < 0.85 * nyq)])
        quiet = np.median(np.median(spectra[rig, "early"], axis=0)[(f > 0.6 * nyq) & (f < 0.85 * nyq)])
        top = np.median(both[f > 0.97 * nyq])
        below = np.flatnonzero(both < ref / 100)                      # 20 dB under the level of the upper middle of the spectrum
        edge = f[below[below > len(f) // 2][0]] / nyq if (below > len(f) // 2).any() else np.nan
        sensor, flat, resonance, recorder = CHAIN[rig]
        rows.append({"rig": rig, "sampling_khz": 2 * nyq / 1000, "sensor": sensor, "sensor_5pct_limit_hz": flat, "sensor_resonance_hz": resonance, "recorder": recorder,
                     "drop_at_top_db": 10 * np.log10(top / ref), "falls_20db_from_share_of_nyquist": edge,
                     "power_in_alarm_band": both[(f >= BAND[0]) & (f <= BAND[1])].sum() / both.sum(),
                     "resonance_would_fold_to_hz": abs(resonance - 2 * nyq * round(resonance / (2 * nyq))) if rig == "IMS" else np.nan})
        ax.axvspan(BAND[0] / 1000, BAND[1] / 1000, color=GRID, alpha=0.6, lw=0)
        for state, color, label in (("early", BLUE, "healthy or early in life"), ("late", ORANGE, "damaged or late in life")):
            ax.plot(f[1:] / 1000, 10 * np.log10(np.median(spectra[rig, state], axis=0)[1:] / quiet), color=color, lw=1, label=label)
        ax.set_title(f"{rig}, sampled at {2 * nyq / 1000:g} kHz")
        ax.set_xlim(0, nyq / 1000)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.tick_params(length=0)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), frameon=False, fontsize=8.5, ncols=2, loc="upper center")
    axes[0, 0].text(4, axes[0, 0].get_ylim()[0], "alarm band", ha="center", va="bottom", fontsize=8, color=INK)
    for ax in axes[1]:
        ax.set_xlabel("frequency, kHz (the axis ends at half the sampling rate)")
    for ax in axes[:, 0]:
        ax.set_ylabel("power density, dB", color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "03_spectra_to_nyquist.png", dpi=150)
    t, c = pd.DataFrame(rows), cwru_folding()
    t.to_csv(io.ROOT / "reports/tables/measurement_chain.csv", index=False, float_format="%.4g")
    c.to_csv(io.ROOT / "reports/tables/cwru_folding.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(t.drop(columns=["recorder"]).round(3).to_string())
    print(f"\nCWRU, {len(c)} fault and load combinations recorded at both rates:")
    print(c.describe().loc[["50%", "min", "max"]].round(3).to_string())
    print("closer to 'filtered':", int((c.error_db_if_filtered < c.error_db_if_folded).sum()), "of", len(c))
    e = aliasing_experiment()
    e.to_csv(io.ROOT / "reports/tables/aliasing_experiment.csv", index=False, float_format="%.4g")
    print("\nPaderborn cut to 21.3 kHz without a filter, against with one:")
    print(e.groupby("damaged").agg(bearings=("bearing", "size"), power_folded_in=("power_above_new_nyquist", "median"), rms_ratio=("rms_ratio", "median"), rms_ratio_max=("rms_ratio", "max"),
                                   line_filtered=("line_db_filtered", "median"), line_folded=("line_db_folded", "median"), change_median=("line_change_db", "median"),
                                   change_min=("line_change_db", "min"), change_max=("line_change_db", "max")).round(2).to_string())
    from scipy.stats import mannwhitneyu
    for k in ("line_db_filtered", "line_db_folded"):
        u = mannwhitneyu(e[k][e.damaged], e[k][~e.damaged]).statistic / (e.damaged.sum() * (~e.damaged).sum())
        print(f"damaged against healthy, AUC from {k}: {u:.2f}")


if __name__ == "__main__":
    main()
