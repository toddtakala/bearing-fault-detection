"""90% intervals over bearings that hold the truth about as often as they say, for the small samples of this study (docs/intervals.md).

The plain percentile bootstrap is too narrow with 4 to 17 bearings. Candidates, compared by scripts/check_intervals.py:

  percentile  the middle 90% of the resampled values
  wider       the same with the percentiles moved out for sample size (Hesterberg, 2015, The American Statistician 69:371-386)
  t           estimate +- Student's t x a standard error from each bearing's influence; on the log scale for a ratio of costs
  boot-t      the same with resampled t values in place of Student's (Efron and Tibshirani, 1993, chapter 12)
  misses      boot-t, widened where the share of failures missed could be higher or lower than in the sample (Clopper and Pearson's limits)
  plus two    for accuracy: t, after adding one bearing all right and one all wrong to each class (Agresti and Caffo, 2000)

Costs are rows of (cost in planned changes, hours run, failed, life), one row per bearing, and a cost ratio is in planned changes per failure: divide
it by the price of a failure for the share of running to failure. Every function takes any number of leading dimensions.
"""
import numpy as np
from scipy.stats import beta, binom, norm, t as student

LEVEL = 0.90


def weights(n, reps=4000, seed=0):
    """Resampling as counts: reps x n."""
    return np.random.default_rng(seed).multinomial(n, np.full(n, 1 / n), reps).astype(float)


def moved_out(n_eff, n, level=LEVEL):
    """Percentiles to read for a nominal `level`: Student's t for the normal, and n - 1 for n in the spread."""
    a = norm.cdf(np.sqrt(n / (n - 1)) * student.ppf((1 - level) / 2, n_eff))
    return a, 1 - a


# --- cost as a share of running to failure, and the difference between two ----------------------------------------------------------------


def log_cost(v):
    """log of (cost per hour run) / (cost per hour of running to failure), and each bearing's influence on it. v: ... x n x 4."""
    m = v.mean(-2, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        u = v / m
        return np.log(m[..., 0, 0] * m[..., 0, 3] / (m[..., 0, 1] * m[..., 0, 2])), u[..., 0] - u[..., 1] - u[..., 2] + u[..., 3]


def se(u):
    n = u.shape[-1]
    return np.sqrt((u**2).sum(-1) / (n * (n - 1)))


SIGN = np.array([1, -1, -1, 1.0])


def _resampled(v, w):
    """Cost ratio on every resample and its gradient in the four means: ... x reps, ... x reps x 4."""
    m = w @ v / v.shape[-2]
    with np.errstate(divide="ignore", invalid="ignore"):
        r = m[..., 0] * m[..., 3] / (m[..., 1] * m[..., 2])
        return r, SIGN * r[..., None] / m


def _resampled_se(x, g, w):
    """Standard error on every resample of a statistic with gradient g (... x reps x k) in the means of x (... x n x k)."""
    n, k = x.shape[-2:]
    pairs = [(i, j) for i in range(k) for j in range(i, k)]
    cross = w @ np.stack([x[..., i] * x[..., j] for i, j in pairs], -1) / n
    mean = w @ x / n
    var = (sum((1 if i == j else 2) * g[..., i] * g[..., j] * cross[..., c] for c, (i, j) in enumerate(pairs)) - (g * mean).sum(-1)**2) / (n - 1)
    return np.sqrt(np.maximum(var, 0))


def _boot_t(est, s, est_b, s_b, level):
    with np.errstate(divide="ignore", invalid="ignore"):
        t_b = (est_b - est[..., None]) / s_b
    t_b = np.where(np.isfinite(t_b), t_b, np.nan)
    with np.errstate(all="ignore"):
        a, b = np.nanquantile(t_b, [(1 - level) / 2, (1 + level) / 2], axis=-1)
    return np.where(np.isfinite(b), est - b * s, est), np.where(np.isfinite(a), est - a * s, est)


def miss_limits(k, n, level=LEVEL):
    """Clopper and Pearson's limits for a share, k of n."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(invalid="ignore"):
        return np.where(k > 0, beta.ppf((1 - level) / 2, k, n - k + 1), 0.0), np.where(k < n, beta.ppf((1 + level) / 2, k + 1, n - k), 1.0)


def _with_misses(v, share, price=10):
    """The cost ratio if `share` of the failures had been missed, other things as in the sample. A missed failure costs its full price and runs its
    full life; with none in the sample, it has the average life of the failures."""
    failed = v[..., 2] > 0
    missed = failed & (v[..., 0] >= price - 1e-9)
    caught, k, n = failed & ~missed, missed.sum(-1), failed.sum(-1)
    mean = lambda m: (v * m[..., None]).sum(-2) / np.maximum(m.sum(-1), 1)[..., None]  # noqa: E731
    life = mean(failed)[..., 3]
    full = np.stack([np.full_like(life, price), life, np.ones_like(life), life], -1)
    a = np.where((k > 0)[..., None], mean(missed), full)
    b = np.where((n - k > 0)[..., None], mean(caught), full)
    total = n[..., None] * (share[..., None] * a + (1 - share[..., None]) * b) + (v * ~failed[..., None]).sum(-2)
    return total[..., 0] * total[..., 3] / (total[..., 1] * total[..., 2]), k, n


def cost_interval(v, how="misses", w=None, level=LEVEL, price=10):
    """Interval for the cost ratio itself (not its log). `price` is what a failure costs, which marks the missed ones."""
    v = np.asarray(v, float)
    n, (th, u) = v.shape[-2], log_cost(v)
    s = se(u)
    if how == "t":
        q = student.ppf((1 + level) / 2, n - 1)
        return np.exp(th - q * s), np.exp(th + q * s)
    w = weights(n) if w is None else w
    r_b, g = _resampled(v, w)
    with np.errstate(divide="ignore", invalid="ignore"):
        th_b = np.log(r_b)
        if how in ("boot-t", "misses"):
            lo, hi = (np.exp(x) for x in _boot_t(th, s, th_b, _resampled_se(v, g / r_b[..., None], w), level))
            if how == "boot-t":
                return lo, hi
            _, k, m = _with_misses(v, np.zeros(v.shape[:-2]), price)
            few, many = miss_limits(k, m, level)
            least = np.where(v[..., 2].min(-1) > 0, 1.0, 0.0)                  # when every bearing fails, each needs at least a planned change
            return np.maximum(np.minimum(lo, _with_misses(v, few, price)[0]), least), np.maximum(hi, _with_misses(v, many, price)[0])
    th_b = np.where(np.isfinite(th_b), th_b, np.nan)
    lo, hi = ((1 - level) / 2, (1 + level) / 2) if how == "percentile" else moved_out(n - 1, n, level)
    return tuple(np.exp(np.nanquantile(th_b, [lo, hi], axis=-1)))


def cost_change_interval(v, base, how="t", w=None, level=LEVEL):
    """Interval for cost(v) - cost(base) on the same bearings."""
    v, base = np.asarray(v, float), np.asarray(base, float)
    n, (a, ua), (b, ub) = v.shape[-2], log_cost(v), log_cost(base)
    a, b = np.exp(a), np.exp(b)
    d, s = a - b, se(a[..., None] * ua - b[..., None] * ub)
    if how == "t":
        q = student.ppf((1 + level) / 2, n - 1)
        return d - q * s, d + q * s
    w = weights(n) if w is None else w
    (ra, ga), (rb, gb) = _resampled(v, w), _resampled(base, w)
    d_b = ra - rb
    if how == "boot-t":
        return _boot_t(d, s, d_b, _resampled_se(np.concatenate([v, base], -1), np.concatenate([ga, -gb], -1), w), level)
    d_b = np.where(np.isfinite(d_b), d_b, np.nan)
    lo, hi = ((1 - level) / 2, (1 + level) / 2) if how == "percentile" else moved_out(n - 1, n, level)
    return tuple(np.nanquantile(d_b, [lo, hi], axis=-1))


# --- balanced accuracy: the mean over classes of the mean over each class's bearings --------------------------------------------------------


def balanced_interval(classes, how="plus two", ws=None, level=LEVEL, bounds=(0, 1)):
    """classes: a list of arrays (... x bearings). `t` uses Welch's degrees of freedom."""
    k = len(classes)
    if how == "plus two":
        add = lambda c, x: np.full((*c.shape[:-1], 1), float(x))  # noqa: E731
        classes, how = [np.concatenate([c, add(c, bounds[0]), add(c, bounds[1])], -1) for c in classes], "t"
    est = sum(c.mean(-1) for c in classes) / k
    var = [c.var(-1, ddof=1) / c.shape[-1] / k**2 for c in classes]
    total = sum(var)
    with np.errstate(divide="ignore", invalid="ignore"):
        df = np.where(total > 0, total**2 / sum(v**2 / (c.shape[-1] - 1) for v, c in zip(var, classes)), min(c.shape[-1] for c in classes) - 1)
    if how == "t":
        q = student.ppf((1 + level) / 2, df) * np.sqrt(total)
        return np.clip(est - q, *bounds), np.clip(est + q, *bounds)
    ws = ws or [weights(c.shape[-1], seed=i) for i, c in enumerate(classes)]
    boot = sum(c @ w.T / c.shape[-1] for c, w in zip(classes, ws)) / k
    if how == "percentile":
        return tuple(np.quantile(boot, [(1 - level) / 2, (1 + level) / 2], axis=-1))
    plain = sum(c.var(-1) / c.shape[-1] / k**2 for c in classes)
    with np.errstate(divide="ignore", invalid="ignore"):
        a = norm.cdf(np.where(plain > 0, np.sqrt(total / plain), 1) * student.ppf((1 - level) / 2, df))
    b = np.sort(boot, axis=-1)
    take = lambda p: np.take_along_axis(b, np.clip(np.round(p * (b.shape[-1] - 1)).astype(int), 0, b.shape[-1] - 1)[..., None], -1)[..., 0]  # noqa: E731
    return take(a), take(1 - a)


# --- a percentile of a small sample: no resampling, exact for any distribution -------------------------------------------------------------


def percentile_interval(x, q, level=LEVEL, floor=0.0, ceiling=np.inf):
    """Order statistics that hold the true q-th quantile at least `level` of the time. Where the sample can't bound it, floor or ceiling."""
    s, n, a = np.sort(x, axis=-1), np.shape(x)[-1], (1 - level) / 2
    lo = [i for i in range(1, n + 1) if binom.cdf(i - 1, n, q) <= a]             # P(the i-th smallest is above the quantile)
    hi = [i for i in range(1, n + 1) if 1 - binom.cdf(i - 1, n, q) <= a]         # P(the i-th smallest is below it)
    return (s[..., lo[-1] - 1] if lo else np.full(s.shape[:-1], floor)), (s[..., hi[0] - 1] if hi else np.full(s.shape[:-1], ceiling))


# --- the shape of a Weibull fitted to lives: the estimate over the truth has the same distribution whatever the truth is ---------------------


def weibull_shape(*groups):
    """Maximum likelihood shape. Each group is ... x n, all positive. With several groups, one shape is fitted and each group keeps its own scale."""
    y = [np.log(x) - np.log(x).max(-1, keepdims=True) for x in map(np.asarray, groups)]
    n = np.array([v.shape[-1] for v in y])
    share = n / n.sum()
    k = 1.2 / np.maximum(np.sqrt(sum(w * v.var(-1) for w, v in zip(share, y))), 1e-9)
    mean = sum(w * v.mean(-1) for w, v in zip(share, y))
    for _ in range(60):                                                       # Newton's method on 1/k + mean(y) - weighted mean(y)
        f, df = 1 / k + mean, -1 / k**2
        for w, v in zip(share, y):
            e = np.exp(k[..., None] * v)
            a, b, c = e.sum(-1), (e * v).sum(-1), (e * v * v).sum(-1)
            f, df = f - w * b / a, df - w * (c / a - (b / a)**2)
        k = np.maximum(k - f / df, k / 3)
    return k


def _drawn(groups, reps, seed):
    rng = np.random.default_rng(seed)
    return [rng.weibull(1.0, (reps, np.shape(x)[-1])) for x in groups]


def shape_interval(*groups, level=LEVEL, reps=20000, seed=0):
    """Exact for Weibull lives (Thoman, Bain and Antle, 1969), and for groups that share a shape but not a scale."""
    pivot, k = weibull_shape(*_drawn(groups, reps, seed)), weibull_shape(*groups)
    lo, hi = np.quantile(pivot, [(1 - level) / 2, (1 + level) / 2])
    return k / hi, k / lo


def shape_centered(*groups, reps=20000, seed=0):
    """The shape corrected for running high in small samples: as likely to be above the truth as below it."""
    return weibull_shape(*groups) / np.median(weibull_shape(*_drawn(groups, reps, seed)))


def _loglik(k, groups):
    return sum(v.shape[-1] * (np.log(k) - np.log((v**k[..., None]).mean(-1)) - 1) + (k - 1) * np.log(v).sum(-1) for v in groups)


def groups_differ(groups, what="scale", reps=20000, seed=0):
    """Likelihood ratio test on Weibull lives, and its chance under no difference, simulated (the statistic doesn't depend on the true shape or
    scales). what="scale": do the groups need their own scales, given one shape? "shape": do they need their own shapes as well?"""
    def ratio(g):
        g = [np.asarray(v, float) for v in g]
        own = _loglik(weibull_shape(*g), g)
        if what == "scale":
            one = np.concatenate(g, -1)
            return 2 * (own - _loglik(weibull_shape(one), [one]))
        return 2 * (sum(_loglik(weibull_shape(v), [v]) for v in g) - own)
    seen, null = ratio(groups), ratio(_drawn(groups, reps, seed))
    return float(seen), float((1 + (null >= seen).sum()) / (1 + reps))
