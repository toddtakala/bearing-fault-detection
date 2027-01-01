"""The rules of docs/in-service.md on made-up machines whose true state is known."""
import numpy as np
import pandas as pd
import pytest
from scipy.io import savemat

import extract_service as X
import score_service as Q
from bvib import service as S


def curve(rpm):
    """RMS that triples between 1,130 and 1,200 rpm, like the published plot of the turbines."""
    return np.log(0.6 + 0.2 * (rpm - 1000) / 130 * (rpm > 1000) + 2.0 * np.clip((rpm - 1130) / 70, 0, 1))


def farm(seed=0, rms_fault=0.0, impact_fault=0.0):
    """Six turbines, a recording every 12 hours for 3.8 years. Turbine 5's first bearing gets worse from 0.5 years until its repair at 1.2."""
    rng, out = np.random.default_rng(seed), []
    for m in range(1, 7):
        t = np.arange(0, 3.8 * Q.YEAR, 0.5)
        rpm = np.where(rng.random(len(t)) < 0.35, rng.uniform(720, 1000, len(t)), np.where(rng.random(len(t)) < 0.5, rng.normal(1170, 15, len(t)), rng.uniform(1000, 1200, len(t))))
        wear = np.clip((t / Q.YEAR - 0.5) / 0.6, 0, 1) * (t / Q.YEAR < 1.2) * (m == 5)
        out.append(pd.DataFrame({"machine": m, "t": t, "speed": rpm, "rms": curve(rpm) + rng.normal(0, 0.12, len(t)) + rms_fault * wear,
                                 "impact": np.log(2.3) + rng.normal(0, 0.06, len(t)) + impact_fault * wear}))
    return pd.concat(out, ignore_index=True)


def test_like_with_like_stays_quiet_while_speed_varies_and_the_rigs_rule_does_not():
    r = Q.turbines(farm())
    ours = r[(r.part == "healthy") & (r.alarm == "rms") & (r.limit == 1.75)].groupby("comparison").share_on.mean()
    assert ours["like with like"] < 0.01 and ours["as on the rigs"] > 0.10


def test_a_fault_is_caught_and_judged_against_both_pass_marks():
    j = Q.judge_turbines(Q.turbines(farm(rms_fault=np.log(2.5), impact_fault=np.log(1.8))))
    assert j.prediction_held.all() and (j.on_before_fault > 0.9).all() and (j.chance < 0.05).all()
    j = Q.judge_turbines(Q.turbines(farm()))
    assert not j.catches.any() and j.quiet.all() and not j.prediction_held.any()


def test_a_drifting_healthy_farm_fails_the_quiet_mark():
    d = farm(rms_fault=np.log(2.5), impact_fault=np.log(1.8))
    d.loc[d.machine != 5, "rms"] += 0.5 * d.t / Q.YEAR
    j = Q.judge_turbines(Q.turbines(d)).set_index("alarm")
    assert j.catches["rms"] and not j.quiet["rms"] and not j.prediction_held["rms"] and j.prediction_held["impact"]


def test_the_baseline_starts_again_after_each_repair():
    d = farm()
    d.loc[(d.machine == 5) & (d.t > 1.2 * Q.YEAR), "rms"] += np.log(3)    # a new bearing that simply runs louder
    r = Q.turbines(d)
    r = r[(r.turbine == 5) & (r.comparison == "like with like") & (r.alarm == "rms") & (r.limit == 1.75)].set_index("stretch")
    assert r.share_on["planet bearing"] < 0.01 and r.share_on["new gearbox"] < 0.01


def cases(loud, seed=1):
    """Mill cases 1 to 11: daily recordings, 120 days before the repair and 120 after. `loud` maps a case to how many times louder it ends."""
    rng, out = np.random.default_rng(seed), []
    for c in range(1, 12):
        t = np.arange(240.0)
        rpm = rng.normal(1100, 30, 240)
        grow = np.clip(t / 90, 0, 1) * (t < 120) * np.log(loud.get(c, 1))
        out.append(pd.DataFrame({"machine": c, "t": t, "speed": rpm, "rms": 2 * np.log(rpm / 1100) + rng.normal(0, 0.1, 240) + grow,
                                 "impact": np.nan if c in (1, 3) else np.log(2.2) + rng.normal(0, 0.05, 240) + grow, "after": t >= 120}))
    return pd.concat(out, ignore_index=True)


def test_mill_counts_only_bearing_cases_that_can_be_scored():
    r = Q.mill(cases({c: 3 for c in (2, 3, 4, 5, 6, 7, 11)}))
    j = Q.judge_mill(r).set_index("alarm")
    assert (j.caught["rms"], j.scored["rms"]) == (6, 10) and (j.caught["impact"], j.scored["impact"]) == (5, 8)   # case 11 is not a bearing
    assert j.prediction_held.all() and j.caught_low["rms"] < 0.6 < j.caught_high["rms"]
    days = r[(r.case == 2) & (r.limit == 1.75)].days_on_before_repair.iloc[0]
    assert 40 < days < 90


def test_half_of_the_mill_cases_is_not_more_than_half():
    j = Q.judge_mill(Q.mill(cases({c: 3 for c in (1, 2, 3, 4, 5)}))).set_index("alarm")
    assert j.caught["rms"] == 5 and not j.catches["rms"]


def test_a_recording_is_not_scored_without_ten_neighbors_in_speed():
    bs, bl = np.r_[np.full(10, 1100.0), np.full(9, 1180.0)], np.zeros(19)
    d = S.deviation([1100, 1105, 1180, np.nan], [0.5, 0.5, 0.5, 0.5], bs, bl, 0.01)
    assert d[0] == d[1] == 0.5 and np.isnan(d[2:]).all()


def test_alarm_needs_five_scored_recordings_within_thirty_days():
    t, on = S.alarm([0, 1, 2, 3, 4, 50, 51], [1, 1, np.nan, 1, 1, 1, 1], 1.75)
    assert len(t) == 6 and np.isnan(on).all()
    t, on = S.alarm(np.arange(8), [0, 0, 0, 1, 1, 1, 0, 0], 1.75)
    assert list(on[4:]) == [0, 1, 1, 1] and S.unbroken_since(t, on) == 2


def test_levels_leave_impacts_out_below_four_kilohertz():
    x = np.random.default_rng(0).standard_normal(12800)
    rms, impact = S.levels(3 * x + 5, 12800)
    assert rms == pytest.approx(np.log(3), abs=0.02) and np.exp(impact) < 2.4
    assert np.isnan(S.levels(x, 12800, 640)[1]) and np.isnan(S.levels(x[:640], 640)[1])


def test_scoring_stops_if_the_turbines_cannot_be_told_apart():
    with pytest.raises(SystemExit):
        Q.check_counts(farm())


def test_turbine_five_is_timed_from_the_end_of_its_long_gap():
    years = np.r_[np.linspace(0, 0.015, 35), 0.3327 + np.arange(100) / 730]
    assert (X.paper_clock(years, 5)[:35] < 0).all() and X.paper_clock(years, 5)[35] == 0
    assert X.paper_clock(years, 1)[35] == pytest.approx(0.3327 * X.YEAR)


def test_mill_reader_takes_the_changed_bearing_and_the_lowest_rate(tmp_path, monkeypatch):
    rng = np.random.default_rng(0)

    def side(rates, label):
        raw = np.empty((1, len(rates)), object)
        for i, fs in enumerate(rates):
            raw[0, i] = 2 * rng.standard_normal((1, 4 * fs))
        n = len(rates)
        return {"rawData": raw, "samplingRate": np.array([rates], float), "RPM": np.full((1, n), 1000.0), "time": np.array([f"2022-01-{i + 1:02d}T00:00:00" + ".083" * (i == 0) for i in range(n)]), "label": np.array([label])}

    (tmp_path / "sca/9").mkdir(parents=True)
    savemat(tmp_path / "sca/9/test.mat", {"faultOrigin": "FS", "DS": side([5120, 5120, 5120], [0, 0, 0]), "FS": side([5120, 2560, 5120], [3, 3, -1])})
    savemat(tmp_path / "sca/9/train.mat", {"faultOrigin": "FS", "DS": side([5120, 5120], [0, 0]), "FS": side([5120, 5120], [0, 0])})
    monkeypatch.setattr(X.io, "RAW", tmp_path)
    d = pd.DataFrame(X._mill_case(9), columns=["machine", "changed", "after", "time", "speed", "rms", "impact"])
    assert d.groupby(["changed", "after"]).size().to_dict() == {(False, False): 3, (False, True): 2, (True, False): 2, (True, True): 2}   # the machine-off recording is dropped
    assert d[d.changed].impact.isna().all() and d[~d.changed].impact.notna().all()
    assert d.rms[~d.changed].to_numpy() == pytest.approx(np.log(2), abs=0.03)
