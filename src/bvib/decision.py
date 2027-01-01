"""What to do about the alarms: delay-time theory, its simulation, and a replay of maintenance policies on the real records.

Costs are relative: a planned change costs 1, a failure costs r, an inspection round costs `ci`. A policy's cost rate is the total cost
over the total running time, which is the long-run average when every change puts in a new bearing (renewal reward).
"""
from dataclasses import dataclass

import numpy as np
from scipy.special import gamma
from scipy.stats import weibull_min

# --- delay-time model: a fault starts at X, and failure follows Y later (Aven and Jensen, Stochastic Models in Reliability, 5.5.1) ----------


@dataclass
class DelayTime:
    X: object  # scipy distributions
    Y: object
    n: int = 4000

    def __post_init__(self):
        self.x = self.X.ppf((np.arange(self.n) + 0.5) / self.n)
        self.y = self.Y.ppf((np.arange(self.n) + 0.5) / self.n)

    def cycle(self, T, ci, cp, cc, alpha=0.0):
        """Expected discounted cost of one cycle, and 1 - E[exp(-alpha length)] (or the mean length if alpha is 0)."""
        k = np.floor(self.x / T)
        room = (k + 1) * T - self.x                       # time from the fault to the next inspection
        i = np.searchsorted(self.y, room)                 # how many of the Y points fail before it
        live = 1 - i / self.n
        if alpha == 0:
            part = np.r_[0, np.cumsum(self.y)] / self.n
            length = self.x + part[i] + room * live
            return (cc * (1 - live) + cp * live + ci * (k + live)).mean(), length.mean()
        ey = np.r_[0, np.cumsum(np.exp(-alpha * self.y))] / self.n
        dx, end = np.exp(-alpha * self.x), np.exp(-alpha * (k + 1) * T)
        q = np.exp(-alpha * T)
        rounds = q * (1 - q**k) / (1 - q)                 # the k inspections before the fault, discounted
        cost = cc * dx * ey[i] + (cp + ci) * end * live + ci * rounds
        return cost.mean(), 1 - (dx * ey[i] + end * live).mean()

    def cost(self, T, ci, cp, cc, alpha=0.0):
        """Total discounted cost for ever, or cost per unit time if alpha is 0. T may be infinite when alpha is 0."""
        if np.isinf(T):
            return cc / (self.x.mean() + self.y.mean())
        a, b = self.cycle(T, ci, cp, cc, alpha)
        return a / b

    def failure(self, T):
        """Chance that a bearing fails before an inspection finds its fault."""
        room = (np.floor(self.x / T) + 1) * T - self.x
        return np.searchsorted(self.y, room).mean() / self.n


def simulate(d, T, ci, cp, cc, rng, n=20000, detect=1.0, false=0.0):
    """Cost per unit time when an inspection finds a fault with chance `detect`, and calls a healthy bearing bad with chance `false`."""
    x, y = d.X.rvs(n, random_state=rng), d.Y.rvs(n, random_state=rng)
    k = np.floor(x / T)                                    # inspections while healthy
    wrong = rng.geometric(false, n) if false > 0 else np.full(n, np.inf)
    after = rng.geometric(detect, n)                       # inspections after the fault until it is found
    found = (k + after) * T
    fail = x + y
    is_false, is_found = wrong <= k, found < fail
    length = np.where(is_false, wrong * T, np.where(is_found, found, fail)) if false > 0 else np.where(is_found, found, fail)
    cost = np.where(is_false | is_found, cp, cc)
    return (cost + ci * np.floor(length / T + 1e-9)).sum() / length.sum()


def failure_within(d, T, A, rng, n=100000):
    """Chance of at least one failure in [0, A] with perfect inspection every T."""
    t, alive, failed = np.zeros(n), np.ones(n, bool), np.zeros(n, bool)
    while alive.any():
        i = np.flatnonzero(alive)
        x, y = d.X.rvs(i.size, random_state=rng), d.Y.rvs(i.size, random_state=rng)
        look = (np.floor(x / T) + 1) * T
        bad = x + y < look
        failed[i] = bad & (t[i] + x + y <= A)
        t[i] += np.where(bad, x + y, look)
        alive[i] = ~failed[i] & ~bad & (t[i] < A)
    return failed.mean()


def fit_weibull(v):
    c, _, s = weibull_min.fit(np.maximum(v, 1e-3), floc=0)
    return weibull_min(c, scale=s)


# --- replay on real records ---------------------------------------------------------------------------------------------------------------


@dataclass
class Life:
    name: str
    hours: np.ndarray
    alarm: np.ndarray   # is the alarm on, at each recording
    failed: bool
    onset: int


def outcome(b, lead, every=None, phases=8):
    """(planned changes, failures, hours run, inspections), averaged over the starting times of the rounds.

    every=None is continuous monitoring. Otherwise someone looks at the alarm every `every` hours. A change happens `lead` hours after the alarm is
    seen; if the bearing fails first, it's a failure. A bearing whose test ended without failing just adds its running time.
    """
    end = b.hours[-1]
    on = np.flatnonzero(b.alarm)
    out = []
    for p in ((np.arange(phases) + 0.5) / phases if every else (0,)):
        if every:
            looks = np.arange(p * every, end, every)
            i = np.searchsorted(b.hours, looks, side="right") - 1
            hit = np.flatnonzero(b.alarm[i]) if len(i) else []
            seen, done = (looks[hit[0]], hit[0] + 1) if len(hit) else (np.inf, len(looks))
        else:
            seen, done = (b.hours[on[0]] if len(on) else np.inf), 0
        t = seen + lead
        out.append((1, 0, t, done) if t < end else (0, int(b.failed), end, done))
    return np.mean(out, axis=0)


def age_change(b, T):
    return np.array([1, 0, T, 0]) if T < b.hours[-1] else np.array([0, int(b.failed), b.hours[-1], 0])


def best_age(shape, scale, r):
    """The change age with the lowest long-run cost for Weibull lives, when a failure costs r planned changes. Infinite when waiting for failure is cheapest."""
    t = np.geomspace(1e-3, 8, 4000)                                           # in units of the scale
    S = np.exp(-t**shape)
    up = t[0] + np.concatenate([[0], np.cumsum(np.diff(t) * (S[1:] + S[:-1]) / 2)])
    c = (S + r * (1 - S)) / up
    i = int(c.argmin())
    return scale * t[i] if c[i] < (1 - 1e-4) * r / gamma(1 + 1 / shape) else np.inf


def rate(o, r, ci=0.0):
    """Cost per hour from rows of outcomes."""
    o = np.atleast_2d(o).sum(0)
    return (o[0] + r * o[1] + ci * o[3]) / o[2]


# --- second half of Phase 5: a look before changing, two alarm levels, a repair threshold, and a run of luck -------------------------------


def second_look(b, lead, again, power=1.0, wrong=0.0):
    """Expected (changes, failures, hours, looks) when someone checks the bearing at each alarm before changing it.

    The check comes when the alarm first shows, and `again` hours after the last check if the alarm is on then or as soon as it returns. It finds real damage with
    chance `power` and condemns a healthy bearing with chance `wrong`. Damage is real from the onset, on bearings that went on to fail. After a check says
    damaged, the change takes `lead` hours.
    """
    end, start = b.hours[-1], b.hours[b.onset] if b.failed else np.inf
    out, going, looks, free = np.zeros(4), 1.0, 0, -np.inf
    for t in b.hours[b.alarm]:
        if t < free or t >= end:
            continue
        looks, free = looks + 1, t + again
        p = going * (power if t >= start else wrong)
        out += p * np.array([1, 0, t + lead, looks] if t + lead < end else [0, int(b.failed), end, looks])
        going -= p
    return out + going * np.array([0, int(b.failed), end, looks])


def two_levels(b, caution, slow, fast, gap=10):
    """(changes, failures, hours, preparations). The caution level starts preparing, which takes `slow` hours; the change itself waits for the
    alarm in `b` and takes `fast` once prepared. If the caution stays off for `gap` recordings, preparations are stood down and start again."""
    end = b.hours[-1]
    i = np.flatnonzero(caution)
    starts = i[np.r_[True, np.diff(i) > gap]] if len(i) else i
    act = np.flatnonzero(b.alarm)
    t = np.inf
    if len(act):
        ready = b.hours[starts[starts <= act[0]][-1]] + slow
        t = max(ready, b.hours[act[0]] + fast)
    prepared = (b.hours[starts] <= min(t, end)).sum()
    return np.array([1, 0, t, prepared] if t < end else [0, int(b.failed), end, prepared])


def threshold_cost(d, share, T, ci, cp, cc):
    """Cost per hour and chance of failure when damage grows in a straight line and is acted on at `share` of its failure level (an array of shares
    to draw from), looking every T hours. This is the degradation part of Li and Pham's model, with a healthy period in front."""
    s = np.clip(np.asarray(share, float), 0, 1)
    rng = np.random.default_rng(0)
    x, y, s = rng.permutation(d.x), rng.permutation(d.y), np.resize(s, d.n)
    seen = (np.floor((x + s * y) / T) + 1) * T
    fail = x + y
    ok = seen < fail
    length = np.where(ok, seen, fail)
    return (np.where(ok, cp, cc) + ci * np.floor(length / T + 1e-9)).sum() / length.sum(), 1 - ok.mean()


def luck(o, base, r, n, rng, reps=20000):
    """Share of runs of n bearings, drawn from these, in which a policy costs less per hour than running to failure on the same draws."""
    pick = rng.integers(0, len(o), (reps, n))
    cost = lambda v: (v[:, 0] + r * v[:, 1])[pick].sum(1) / v[:, 2][pick].sum(1)  # noqa: E731
    return (cost(o) < cost(base)).mean()
