"""Phase 0 figures: healthy against faulty envelope spectra for each rig, vibration over every run-to-failure test, and
the time from doubled vibration to failure (needs scripts/phase0_tables.py first).

BVIB_THEME=dark draws for a dark page, and BVIB_FIG_DIR changes the output folder:
    BVIB_THEME=dark BVIB_FIG_DIR=figures_dark python scripts/phase0_figures.py
"""
import os
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.signal import butter, hilbert, sosfiltfilt

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from bvib import geometry as geo  # noqa: E402
from bvib import io  # noqa: E402

DARK = os.environ.get("BVIB_THEME") == "dark"
BLUE, ORANGE, INK, MUTED, GRID, SURFACE = (
    ("#338ced", "#e76624", "#eef3fa", "#b3c3d9", "#2c3a56", "#1b253a") if DARK else
    ("#257de0", "#f47230", "#191919", "#666666", "#e6e6e6", "#ffffff"))
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "axes.labelcolor": MUTED,
                     "axes.titlesize": 9.5, "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                     "savefig.facecolor": SURFACE})
OUT = Path(os.environ.get("BVIB_FIG_DIR", io.ROOT / "reports" / "figures"))
IMS_SHAFT = 33.67  # shaft line, cycles per 20,480-sample file (docs/data.md)


def envelope_orders(x, fs, shaft_hz, band):
    y = sosfiltfilt(butter(4, band, "bandpass", fs=fs, output="sos"), x - x.mean())
    e = np.abs(hilbert(y))
    w = np.hanning(e.size)
    amp = 2 * np.abs(np.fft.rfft((e - e.mean()) * w)) / w.sum()
    return np.fft.rfftfreq(e.size, 1 / fs) / shaft_hz, amp / e.mean()


def panels_spectra():
    """Title, bearing, defect line, envelope band, (healthy, faulty) recordings and their names, one row per rig."""
    pu = io.RAW / "paderborn" / "unpacked"
    a, b = (io.load_cwru(n) for n in (97, 109))
    p, q = (io.load_paderborn(next(pu.rglob(f"N15_M07_F10_{k}_1.mat"))) for k in ("K001", "KI04"))
    f2, x1 = io.ims_files(2), io.xjtu_files(1, 1)
    h = IMS_SHAFT * io.FS["ims"] / 20480
    return [
        ("CWRU, machined inner race fault (0.007 in)", geo.CWRU_DE, "bpfi", (2000, 6000),
         [(a[0], a[1], a[2] / 60), (b[0], b[1], b[2] / 60)], ("healthy (file 97)", "faulty (file 109)")),
        ("Paderborn, real inner race damage from a life test", geo.PADERBORN, "bpfi", (2000, 6000),
         [(p[0], p[1], p[2] / 60), (q[0], q[1], q[2] / 60)], ("healthy (K001)", "damaged (KI04)")),
        ("IMS test 2, bearing 1: outer race failure", geo.IMS, "bpfo", (2000, 5000),
         [(io.load_ims(f2[i])[:, 0], io.FS["ims"], h) for i in (200, 700)], ("file 201 of 982", "file 701 of 982")),
        ("XJTU-SY Bearing1_1: outer race failure", geo.XJTU, "bpfo", (2000, 6000),
         [(io.load_xjtu(x1[i])[:, 0], io.FS["xjtu"], io.XJTU_SHAFT_HZ[1]) for i in (20, 100)], ("minute 21 of 123", "minute 101 of 123")),
    ]


def spectra():
    panels = panels_spectra()
    fig, axes = plt.subplots(4, 1, figsize=(8.5, 9.5), sharex=True)
    for ax, (title, brg, key, band, recs, names) in zip(axes, panels):
        top = 0
        for (x, fs, shaft), color, name in zip(recs, (BLUE, ORANGE), names):
            o, s = envelope_orders(x, fs, shaft, band)
            m = (o > 0.3) & (o < 20)
            ax.plot(o[m], s[m], color=color, lw=1.2, label=name)
            top = max(top, s[m].max())
        for k in range(1, 5):
            v = k * brg.orders[key]
            if v < 19:  # a label further right would leave the panel
                ax.axvline(v, color=MUTED, lw=0.8, ls=(0, (2, 3)), zorder=0)
                ax.text(v + 0.1, top * 1.04, f"{k}× {key.upper()}" if k > 1 else key.upper(), color=MUTED, fontsize=7.5)
        ax.set_ylim(0, top * 1.15)
        ax.set_title(title, pad=8)
        ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1, 1.22), ncols=2, fontsize=8)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
    axes[-1].set_xlim(0, 20)
    axes[-1].set_xlabel("frequency, multiples of shaft speed")
    fig.supylabel("envelope amplitude / mean envelope", color=MUTED, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "00_envelope_spectra.png", dpi=150)


def lives():
    ims = pd.read_csv(io.ROOT / "reports/audit_ims.csv")
    ims = ims[ims.rms > 0.01]
    xj = pd.read_csv(io.ROOT / "reports/audit_xjtu.csv")
    names = {1: "1st", 2: "2nd", 3: "3rd"}
    panels = []
    for (t, brg), fault in io.IMS_FAULTS.items():
        g = ims[(ims.test == names[t]) & (ims.ch == io.IMS_CHANNELS[t][brg][0] + 1)].sort_values("file")
        when = pd.to_datetime(g.file, format="%Y.%m.%d.%H.%M.%S")
        panels.append((f"IMS {t}, bearing {brg} ({fault})", (when - when.iloc[0]).dt.total_seconds() / 86400, g.rms, "days"))
    for b, g in xj.groupby("bearing"):
        panels.append((f"XJTU {b[7:]}", g.minute / 60, g.rms_h, "hours"))
    fig, axes = plt.subplots(5, 4, figsize=(10, 10))
    for ax, (title, t, r, unit) in zip(axes.flat, panels):
        base = r.iloc[:max(5, len(r) // 20)].median()
        t, r = t.to_numpy(float), (r / base).to_numpy(float, copy=True)
        r[1:][np.diff(t) > 20 * np.median(np.diff(t))] = np.nan  # don't join points across a shutdown
        ax.plot(t, r, color=BLUE, lw=1.1)
        ax.axhline(1, color=MUTED, lw=0.7, ls=(0, (2, 3)))
        ax.set_yscale("log")
        ax.set_ylim(0.6, 25)
        ax.set_yticks([1, 3, 10], ["1×", "3×", "10×"])
        ax.minorticks_off()
        ax.set_title(title)
        ax.set_xlabel(unit, fontsize=8, labelpad=1)
        ax.grid(axis="y", color=GRID, lw=0.6)
    for ax in axes.flat[len(panels):]:
        ax.axis("off")
    fig.supylabel("RMS vibration, multiple of the first 5% of life (log scale)", color=MUTED, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "01_run_to_failure_rms.png", dpi=150)


def warning():
    d = pd.read_csv(io.ROOT / "reports/tables/rms_doubling.csv")
    xj = d[d.rig == "XJTU-SY"].sort_values("life_h")
    ims = d[d.rig == "IMS"].sort_values("life_h")
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 7.2), sharex=True, height_ratios=[len(xj), len(ims) + 0.6])
    for ax, g, title in ((axes[0], xj, "XJTU-SY, shortest life at the top"), (axes[1], ims, "IMS, calendar time")):
        y = np.arange(len(g))[::-1]
        ax.barh(y, g.share_pct, height=0.62, color=BLUE)
        for yi, (_, r) in zip(y, g.iterrows()):
            say = lambda h: f"{h * 60:.0f} min" if h < 2 else f"{h:.1f} h" if h < 48 else f"{h / 24:.1f} days"  # noqa: E731
            ax.text(r.share_pct + 1, yi, f"{say(r.warning_h)} of {say(r.life_h)}", va="center", color=MUTED, fontsize=8)
        ax.set_yticks(y, [b.replace("Bearing", "Bearing ") if b[0] == "B" else b for b in g.bearing])
        ax.set_title(title)
        ax.set_xlim(0, 110)
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
    axes[1].set_xticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    axes[1].set_xlabel("share of life left when vibration first doubled for three files in a row")
    fig.tight_layout()
    fig.savefig(OUT / "02_warning_share.png", dpi=150)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    spectra()
    lives()
    warning()
