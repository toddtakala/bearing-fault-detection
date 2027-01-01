"""Alarms on machines in service, by the rules frozen in docs/in-service.md: each recording against earlier ones at nearly the same speed.

Times are in days, speeds in rpm, and levels are logs (of RMS, or of features.impact_level). Nothing here reads a data file.
"""
import numpy as np
from scipy.signal import resample

from bvib import features

LIMITS = {"rms": 1.75, "impact": 1.3}
NEAREST = 10         # baseline recordings each recording is compared with
LAST = 5             # an alarm is the median of this many scored recordings
SPAN = 30.0          # days the five must lie within, and the length of the window before a fault report
QUIET = 0.10         # most healthy running an alarm may be on for
IMPACT_MIN_FS = 4000


def levels(x, fs, fs_to=None):
    """Log RMS and log impact level of one recording, brought down to `fs_to` first. The impact level is NaN below 4 kHz."""
    x = np.asarray(x, float)
    x = x - x.mean()
    if fs_to and fs > fs_to:
        x, fs = resample(x, round(x.size * fs_to / fs)), fs_to
    return np.log(np.sqrt((x**2).mean())), np.log(features.impact_level(x, fs)[0]) if fs >= IMPACT_MIN_FS else np.nan


def deviation(speed, level, base_speed, base_level, width):
    """Level less the median of the 10 baseline recordings nearest in speed. NaN if fewer than 10 are within `width` (a share of the speed)."""
    speed, level = np.asarray(speed, float), np.asarray(level, float)
    ok = np.isfinite(base_speed) & np.isfinite(base_level)
    bs, bl = np.asarray(base_speed, float)[ok], np.asarray(base_level, float)[ok]
    out = np.full(len(speed), np.nan)
    if len(bs) < NEAREST:
        return out
    for i in np.flatnonzero(np.isfinite(speed) & np.isfinite(level)):
        away = np.abs(bs - speed[i])
        near = np.argsort(away, kind="stable")[:NEAREST]
        if away[near[-1]] <= width * speed[i]:
            out[i] = level[i] - np.median(bl[near])
    return out


def alarm(t, dev, limit):
    """Is the alarm on? One value for each scored recording (finite `dev`): the median of the last five over the limit, the five within 30 days.

    Returns the times, and the alarm as 1, 0 or NaN where there aren't five recordings to judge by.
    """
    ok = np.isfinite(dev)
    t, d = np.asarray(t, float)[ok], np.asarray(dev, float)[ok]
    on = np.full(len(d), np.nan)
    for i in range(LAST - 1, len(d)):
        if t[i] - t[i - LAST + 1] <= SPAN:
            on[i] = np.median(d[i - LAST + 1:i + 1]) > np.log(limit)
    return t, on


def share_on(on):
    on = on[np.isfinite(on)]
    return on.mean() if len(on) else np.nan


def window_share(t, on, end):
    """Share of the judged recordings in the 30 days up to `end` with the alarm on."""
    return share_on(on[(t > end - SPAN) & (t <= end)])


def lookalikes(t, on, step=1.0):
    """Share of 30-day stretches of healthy running with the alarm on for at least half of them: what chance gives the turbine test."""
    if not len(t):
        return np.nan
    w = np.array([window_share(t, on, e) for e in np.arange(t[0] + SPAN, t[-1] + 1e-9, step)])
    w = w[np.isfinite(w)]
    return (w >= 0.5).mean() if len(w) else np.nan


def unbroken_since(t, on):
    """Days before the last recording at which the alarm came on for good. None if it is off at the end."""
    k = np.flatnonzero(np.isfinite(on))
    if not len(k) or on[k[-1]] != 1:
        return None
    off = np.flatnonzero(on[k] != 1)
    return t[k[-1]] - t[k[off[-1] + 1 if len(off) else 0]]
