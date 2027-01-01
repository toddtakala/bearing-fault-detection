"""Features on a simulated bearing, where the fault and its resonance are known."""
import numpy as np
import pytest

from bvib import features as F
from bvib.geometry import CWRU_DE

FS, SHAFT, RESONANCE = 25600, 30.0, 7000.0


def simulate(line, seconds=4.0, noise=0.5, inner=False, seed=0):
    """Impacts at `line` x shaft speed, each ringing at RESONANCE, in Gaussian noise. 0.5% random slip between impacts."""
    rng = np.random.default_rng(seed)
    n = int(FS * seconds)
    x = rng.normal(0, noise, n)
    if line is None:
        return x
    gaps = rng.normal(1, 0.005, int(line * SHAFT * seconds)) / (line * SHAFT)
    ring_t = np.arange(int(0.004 * FS)) / FS
    for t in np.cumsum(gaps):
        i = int(t * FS)
        if i + ring_t.size < n:
            a = 1 + 0.8 * np.cos(2 * np.pi * SHAFT * t) if inner else 1
            x[i:i + ring_t.size] += 3 * a * np.exp(-1500 * ring_t) * np.sin(2 * np.pi * RESONANCE * ring_t)
    return x


def test_definitions():
    t = np.arange(FS) / FS
    s = F.time_features(np.sin(2 * np.pi * 50 * t))
    assert (s["crest"], s["kurtosis"]) == pytest.approx((np.sqrt(2), 1.5), rel=1e-3)
    assert F.time_features(simulate(None))["kurtosis"] == pytest.approx(3, abs=0.1)


@pytest.mark.parametrize("key", ["bpfo", "bpfi", "bsf2"])
def test_true_line_is_strongest(key):
    f = F.extract(simulate(CWRU_DE.orders[key], inner=key == "bpfi"), FS, SHAFT, CWRU_DE)  # resonance is above 6 kHz: ku_
    others = [k for k in ("bpfo", "bpfi", "bsf2") if k != key]
    assert f[f"ku_{key}"] > 15 and all(f[f"ku_{key}"] > f[f"ku_{o}"] + 8 for o in others)


def test_kurtogram_finds_the_resonance():
    f = F.extract(simulate(CWRU_DE.orders["bpfo"]), FS, SHAFT, CWRU_DE)
    assert f["ku_lo"] < RESONANCE < f["ku_hi"]


def test_noise_has_no_line_and_strength_does_not_depend_on_length():
    short, long = (F.extract(simulate(None, s, seed=1), FS, SHAFT, CWRU_DE)["ku_bpfo"] for s in (4, 12))
    assert short < 8 and abs(short - long) < 3


def test_band_signal_keeps_amplitude():
    t = np.arange(FS) / FS
    x = 2 * np.cos(2 * np.pi * 3000 * t)
    z, _ = F.band_signal(np.fft.rfft(x), x.size, FS, 2000, 4000)
    assert np.abs(z).mean() == pytest.approx(2, rel=1e-3)


def test_best_band_survives_interference():
    """Sharp electrical-like pulses at 52.5 Hz near 11 kHz draw the kurtogram away from the resonance, but not the
    strongest-line rule. The fault leaks into the kurtogram's band, so the test is how much weaker it is there."""
    x = simulate(CWRU_DE.orders["bpfo"], noise=0.8)
    t = np.arange(64) / FS
    burst = 8 * np.exp(-3000 * t) * np.sin(2 * np.pi * 11000 * t)
    for i in (np.arange(1, 200) * FS / 52.5).astype(int):
        x[i:i + 64] += burst
    f = F.extract(x, FS, SHAFT, CWRU_DE)
    assert RESONANCE < f["ku_lo"] < 11000 < f["ku_hi"]
    assert f["b_lo"] <= RESONANCE <= f["b_lo"] + 2000 and f["b_bpfo"] > f["ku_bpfo"] + 10


def test_whitening_flattens_the_spectrum_and_keeps_the_impacts():
    from bvib import windows as W
    rng = np.random.default_rng(0)
    t = np.arange(24000) / W.FS
    hits = np.cumsum(rng.integers(390, 411, 55))                         # impacts that slip a little, as a rolling element does
    x = rng.normal(size=t.size) + 20 * np.sin(2 * np.pi * 30 * t)       # noise under a strong shaft line
    x[hits] += 15
    y = W.white(x)
    a = np.abs(np.fft.rfft(y))
    f = np.fft.rfftfreq(y.size, 1 / W.FS)
    band = (f > 0) & (f <= W.TOP)
    assert np.allclose(a[band], a[band][0]) and np.allclose(a[f > W.TOP], 0, atol=1e-9)
    assert np.median(np.abs(y[hits])) > 4 * y.std() and np.median(np.abs(x[hits])) < 2 * x.std()   # the impacts stand out more than before
    z = W.noshaft(x, 30.0)
    assert np.abs(np.fft.rfft(z))[np.argmin(np.abs(f - 30))] < 1e-6


# --- impact level ------------------------------------------------------------------------------------------------------

def knocks(n, fs, rate, size, rng, hz=8000, decay=1200):
    """Ringing at `hz`, struck `rate` times a second with 1% slip."""
    x, t, k = np.zeros(n), 0.0, np.arange(int(0.006 * fs)) / fs
    ring = np.exp(-decay * k) * np.sin(2 * np.pi * hz * k)
    while (i := int(t * fs)) + ring.size < n:
        x[i:i + ring.size] += size * ring
        t += (1 + 0.01 * rng.standard_normal()) / rate
    return x


def gears(n, fs, size):
    """A 900 Hz gear mesh, 12 harmonics with sidebands at the shaft speed, which drifts by half a percent."""
    t = np.arange(n) / fs
    turn = 2 * np.pi * (30 * t + 0.08 * np.sin(2 * np.pi * 0.3 * t))
    return sum(size / h**0.5 * (1 + 0.4 * np.cos(turn)) * np.cos(30 * h * turn + h) for h in range(1, 13))


@pytest.mark.parametrize("fs", [25600, 97656])
def test_impact_level_rises_while_overall_vibration_barely_moves(fs):
    rng = np.random.default_rng(0)
    noise = rng.standard_normal(5 * fs)
    hit = noise + knocks(noise.size, fs, 150, 3.0, rng)
    level, lo, hi = F.impact_level(hit, fs)
    assert F.impact_level(noise, fs)[0] < 2.3
    assert hit.std() / noise.std() < 1.2
    assert level > 3 and lo <= 8000 <= hi


@pytest.mark.parametrize("fs", [25600, 97656])
def test_impact_level_sees_impacts_under_gear_tones_that_hide_them_from_overall_vibration(fs):
    rng, n = np.random.default_rng(0), 4 * fs
    machine = rng.standard_normal(n) + gears(n, fs, 3.0)
    hit = machine + knocks(n, fs, 285, 4.0, rng)
    assert hit.std() / machine.std() < 1.05
    assert F.impact_level(machine, fs)[0] < 2.3                        # the tones alone don't count as impacts
    assert F.impact_level(hit, fs)[0] > 1.15 * F.impact_level(machine, fs)[0]
    assert abs(F.impact_level(hit, fs, clean=False)[0] / F.impact_level(machine, fs, clean=False)[0] - 1) < 0.03  # unseen if they stay in


def test_impact_level_is_not_set_by_one_knock_in_a_long_recording():
    x = np.random.default_rng(1).standard_normal(5 * FS)
    x[2 * FS + 5000:2 * FS + 5100] += 60 * np.exp(-np.arange(100) / 15) * np.sin(np.arange(100))
    assert F.impact_level(x, FS)[0] < 2.3


def test_impact_level_is_the_same_at_any_gain():
    rng = np.random.default_rng(2)
    x = rng.standard_normal(3 * FS) + knocks(3 * FS, FS, 150, 3.0, rng)
    assert F.impact_level(50 * x + 7, FS)[0] == pytest.approx(F.impact_level(x, FS)[0])
