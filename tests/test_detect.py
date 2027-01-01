import numpy as np

from bvib import detect as D


def test_broken_stick_finds_the_turn():
    y = np.r_[np.zeros(300), np.linspace(0, 2, 100)] + np.random.default_rng(0).normal(0, 0.05, 400)
    assert abs(D.broken_stick(y, 10) - 300) < 12


def test_lasting_rise_ignores_a_spike():
    y = np.zeros(200)
    y[50:55] = 1
    y[150:] = 1
    assert D.lasting_rise(y, 10) == 150


def test_smoothing_is_three_of_five_and_never_looks_ahead():
    s = np.zeros((20, 1))
    s[[5, 6]] = 1
    assert not (D.smooth(s) > 0.5).any()
    s[7] = 1
    assert np.flatnonzero(D.smooth(s) > 0.5)[0] == 7


def test_episodes_join_close_runs():
    over = np.zeros(100, bool)
    over[[10, 11, 15, 60]] = True
    assert D.episodes(over).tolist() == [10, 60]


def test_moving_baseline_follows_a_step_unless_held():
    x = np.zeros((200, 1))
    x[60:] = 1.0                                    # a lasting step, as damage would be
    free, held = D.follow(x, 10, 20, 10), D.follow(x, 10, 20, 10, hold=0.5)
    assert free[70] == 1 and free[-1] == 0         # seen at first, then absorbed into the baseline
    assert held[70] == 1 and held[-1] == 1         # the baseline stands still while over the limit
    drift = np.linspace(0, 1, 200)[:, None]        # slow drift stays small against a moving baseline
    assert D.follow(drift, 10, 20, 10)[30:].max() < 0.15


def test_lasting_limit_is_not_fooled_by_one_long_alarm():
    s = np.zeros(2000)
    s[200:900] = 1.0                               # a long plateau: one alarm episode at any limit below it
    for i in range(300, 800, 100):
        s[i:i + 3] = 2.0                           # five separate bursts on top of it
    r = D.Record("a", "XJTU", "", np.arange(2000.0), None, None, None, None, onset=2000)
    assert D.choose_limit([s], [r]) < 1.0          # the plain rule accepts a limit that is passed a third of the time
    assert D.choose_limit([s], [r], lasting=True) >= 2.0


def _record(name, rig, fault, rms_at, line_at, kurt_at, n=400):
    """A made-up bearing whose RMS, fault line and kurtosis each turn upward at a known recording."""
    ramp = lambda k: np.maximum(0, np.arange(n) - k) / 50  # noqa: E731
    dev = np.zeros((n, 2, len(D.INDICATORS)))
    for c, k in (("log_rms", rms_at), ("f_line", line_at), ("log_kurt", kurt_at)):
        dev[..., D.INDICATORS.index(c)] = ramp(k)[:, None]
    y = dev[..., 0].mean(1)
    return D.Record(name, rig, fault, np.arange(n) / 6, dev, None, None, None, D.broken_stick(y, 10), D.lasting_rise(y, 10))


def test_other_rules_for_the_start_of_damage_read_their_own_indicator():
    import detect_onset as O
    s = O.starts(_record("1_1", "XJTU", "outer", 200, 120, 330))
    assert abs(s["rms"] - 200) < 8 and abs(s["line"] - 120) < 8 and abs(s["kurtosis"] - 330) < 8
    assert s["latest"] == max(s["rms"], s["line"], s["kurtosis"])


def test_a_healthy_ims_bearing_takes_the_earliest_start_on_its_shaft():
    import detect_onset as O
    recs = [_record("1-3", "IMS", "inner", 300, 250, 350), _record("1-4", "IMS", "ball", 200, 150, 380), _record("1-1", "IMS", "", 0, 0, 0),
            _record("2-1", "IMS", "outer", 100, 90, 95), _record("2-2", "IMS", "", 0, 0, 0)]
    table = {(r.rig, r.name): O.starts(r) for r in recs if r.fault}
    O.apply(recs, table, "line")
    assert recs[0].onset == table[("IMS", "1-3")]["line"]
    assert recs[2].onset == min(recs[0].onset, recs[1].onset) and recs[4].onset == recs[3].onset

