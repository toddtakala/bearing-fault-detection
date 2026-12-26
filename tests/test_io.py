"""Checks on the loaders. They need the raw data, and are skipped without it."""
import numpy as np
import pytest
from scipy.io import loadmat

from bvib import io

needs = lambda name: pytest.mark.skipif(not (io.RAW / name).exists(), reason=f"{name} not downloaded")  # noqa: E731


@needs("cwru")
@pytest.mark.parametrize("file", [99, 175, 217])
def test_cwru_picks_the_files_own_recording(file):
    x, _, _ = io.load_cwru(file)
    own = loadmat(io.RAW / "cwru" / f"{file}.mat")[f"X{file:03d}_DE_time"].squeeze()
    assert np.array_equal(x, own)


@needs("cwru")
def test_cwru_normal_rate_from_shaft_line():
    """The page doesn't state the baseline's rate. At 48 kHz a line falls at the recorded shaft speed; at 12 kHz it doesn't."""
    x, fs, rpm = io.load_cwru(97)
    p = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(x.size)))**2
    f = np.fft.rfftfreq(x.size, 1 / fs)
    near = (f > 20) & (f < 45)
    assert fs == 48000 and f[near][p[near].argmax()] == pytest.approx(rpm / 60, abs=0.3)


@needs("ims/3rd")
def test_ims_dead_files_dropped():
    for test in (1, 2, 3):
        assert io.load_ims(io.ims_files(test)[-1]).std(0).min() > 0.01


@needs("xjtu/XJTU-SY_Bearing_Datasets")
def test_xjtu_files_in_time_order():
    assert [int(p.stem) for p in io.xjtu_files(1, 1)] == list(range(1, 124))


def test_femto_loader_reads_both_separators(tmp_path):
    rows = [[9, 39, 39, 65664.0 + 39 * i, 0.5 + i, -0.1 - i] for i in range(4)]
    for sep in ",;":
        p = tmp_path / f"acc{ord(sep)}.csv"
        p.write_text("\n".join(sep.join(str(v) for v in r) for r in rows))
        t, x = io.load_femto(p)
        assert x.shape == (4, 2) and x[1, 0] == 1.5 and x[2, 1] == -2.1
        assert abs(t - (9 * 3600 + 39 * 60 + 39 + 0.065664)) < 1e-6
