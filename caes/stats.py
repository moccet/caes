"""Statistical utilities for CAES. Standard library only, so results are reproducible anywhere.

Every function here implements a published method; the docstring names it.
"""
from __future__ import annotations
import math, random
from typing import Iterable, Sequence

# ---------- beta / binomial helpers (no SciPy dependency) ----------

def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, EPS, FPMIN = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
        c = 1.0 + aa / c; c = c if abs(c) > FPMIN else FPMIN
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > FPMIN else FPMIN)
        c = 1.0 + aa / c; c = c if abs(c) > FPMIN else FPMIN
        de = d * c; h *= de
        if abs(de - 1.0) < EPS:
            break
    return h

def betainc(a: float, b: float, x: float) -> float:
    """Regularised incomplete beta I_x(a, b)."""
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1 - x) / b

def beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if betainc(a, b, mid) < q: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def _z(alpha: float) -> float:
    # inverse normal via bisection on erf
    target = 1 - alpha / 2
    lo, hi = 0.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < target: lo = mid
        else: hi = mid
    return (lo + hi) / 2

# ---------- intervals for a proportion ----------

def wilson(x: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval (Wilson 1927). Two-sided 1-alpha."""
    if n == 0: return (0.0, 1.0)
    z = _z(alpha); p = x / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))

def clopper_pearson(x: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Exact (Clopper-Pearson 1934) two-sided interval."""
    lo = 0.0 if x == 0 else beta_ppf(alpha / 2, x, n - x + 1)
    hi = 1.0 if x == n else beta_ppf(1 - alpha / 2, x + 1, n - x)
    return (lo, hi)

def upper_bound_one_sided(x: int, n: int, alpha: float = 0.05) -> float:
    """Exact one-sided upper 1-alpha bound for a rate (used for rare severe errors)."""
    if x == n: return 1.0
    return beta_ppf(1 - alpha, x + 1, n - x)

def lower_bound_one_sided(x: int, n: int, alpha: float = 0.05) -> float:
    """Exact one-sided lower 1-alpha bound (used for sensitivity claims)."""
    if x == 0: return 0.0
    return beta_ppf(alpha, x, n - x + 1)

def n_zero_events(max_rate: float, alpha: float = 0.05) -> int:
    """Smallest n such that 0 events in n gives an exact one-sided upper bound below max_rate.
    Solves (1-p)^n <= alpha. Rule of three (Hanley and Lippman-Hand 1983) is the approximation 3/p."""
    return math.ceil(math.log(alpha) / math.log(1 - max_rate))

def n_for_bound(max_rate: float, events_allowed: int, alpha: float = 0.05) -> int:
    """Smallest n such that observing `events_allowed` events still gives upper bound < max_rate."""
    n = events_allowed + 1
    while upper_bound_one_sided(events_allowed, n, alpha) >= max_rate:
        n = int(n * 1.05) + 1
    lo, hi = max(events_allowed + 1, int(n / 1.06)), n
    while lo < hi:
        mid = (lo + hi) // 2
        if upper_bound_one_sided(events_allowed, mid, alpha) < max_rate: hi = mid
        else: lo = mid + 1
    return lo

def n_sensitivity(lower_target: float, misses_allowed: int = 0, alpha: float = 0.05) -> int:
    """Smallest number of positive cases so that (n - misses)/n has exact lower bound >= lower_target."""
    n = misses_allowed + 1
    while lower_bound_one_sided(n - misses_allowed, n, alpha) < lower_target:
        n += 1
    return n

def design_effect(m: float, icc: float) -> float:
    """Kish design effect for cluster sampling: 1 + (m - 1) * ICC."""
    return 1 + (m - 1) * icc

def newcombe_diff(x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05) -> tuple[float, float, float]:
    """Newcombe (1998) hybrid score interval for p1 - p2 (method 10)."""
    p1, p2 = x1 / n1, x2 / n2
    l1, u1 = wilson(x1, n1, alpha); l2, u2 = wilson(x2, n2, alpha)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return d, lo, hi

def benjamini_hochberg(pvals: Sequence[float], q: float = 0.05) -> list[bool]:
    """Benjamini-Hochberg (1995) step-up FDR control. Returns reject flags in input order."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    k_max = 0
    for rank, i in enumerate(order, start=1):
        if pvals[i] <= rank * q / m: k_max = rank
    rej = [False] * m
    for rank, i in enumerate(order, start=1):
        if rank <= k_max: rej[i] = True
    return rej

# ---------- agreement ----------

def _paired(a, b):
    if len(a) != len(b) or not len(a):
        raise ValueError("two raters need the same number of ratings, and at least one")

def cohen_kappa(a: Sequence, b: Sequence) -> float:
    _paired(a, b)
    n = len(a); cats = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((list(a).count(c) / n) * (list(b).count(c) / n) for c in cats)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)

def gwet_ac1(a: Sequence, b: Sequence) -> float:
    """Gwet's AC1 (Gwet 2008) for two raters, nominal categories. Less sensitive to the
    high-prevalence paradox described by Feinstein and Cicchetti (1990)."""
    _paired(a, b)
    n = len(a); cats = sorted(set(a) | set(b)); q = len(cats)
    if q < 2: return 1.0
    po = sum(x == y for x, y in zip(a, b)) / n
    pi = {c: (list(a).count(c) + list(b).count(c)) / (2 * n) for c in cats}
    pe = sum(p * (1 - p) for p in pi.values()) / (q - 1)
    return (po - pe) / (1 - pe)

def weighted_kappa(a: Sequence[int], b: Sequence[int], k: int) -> float:
    """Quadratic-weighted kappa for ordinal grades 0..k-1 (severity)."""
    _paired(a, b)
    n = len(a)
    O = [[0] * k for _ in range(k)]
    for x, y in zip(a, b): O[x][y] += 1
    ra = [sum(O[i]) / n for i in range(k)]; rb = [sum(O[i][j] for i in range(k)) / n for j in range(k)]
    w = lambda i, j: ((i - j) ** 2) / ((k - 1) ** 2)
    num = sum(w(i, j) * O[i][j] / n for i in range(k) for j in range(k))
    den = sum(w(i, j) * ra[i] * rb[j] for i in range(k) for j in range(k))
    return 1.0 if den == 0 else 1 - num / den

# ---------- monitoring ----------

def bernoulli_cusum_params(p0: float, p1: float) -> tuple[float, float]:
    """Log-likelihood-ratio increments for a Bernoulli CUSUM (Page 1954; Reynolds and Stoumbos 1999)."""
    w1 = math.log(p1 / p0)            # added when an event occurs
    w0 = math.log((1 - p1) / (1 - p0))  # added (negative) when no event
    return w1, w0

def run_cusum(events: Iterable[int], p0: float, p1: float, h: float) -> int | None:
    """Returns 1-based index of the first alarm, or None."""
    w1, w0 = bernoulli_cusum_params(p0, p1)
    s = 0.0
    for t, e in enumerate(events, start=1):
        s = max(0.0, s + (w1 if e else w0))
        if s >= h: return t
    return None

def simulate_run_length(p_true: float, p0: float, p1: float, h: float, reps: int, cap: int, seed: int) -> list[int]:
    rng = random.Random(seed); out = []
    w1, w0 = bernoulli_cusum_params(p0, p1)
    for _ in range(reps):
        s, t = 0.0, 0
        while t < cap:
            t += 1
            s = max(0.0, s + (w1 if rng.random() < p_true else w0))
            if s >= h: break
        out.append(t)
    return out

# ---------- prediction-powered inference (Angelopoulos et al. 2023) ----------

def ppi_mean(y_lab: Sequence[float], f_lab: Sequence[float], f_unlab: Sequence[float], alpha: float = 0.05):
    """PPI estimate and CI for a mean (e.g. an error rate) using a small human-labelled set
    (y_lab with judge predictions f_lab) and a large judge-only set (f_unlab)."""
    n, N = len(y_lab), len(f_unlab)
    if n != len(f_lab) or n < 2 or N < 2:
        raise ValueError("ppi_mean needs a judge label for every human label, and at least two items in each set")
    mf = sum(f_unlab) / N
    rect = [y - f for y, f in zip(y_lab, f_lab)]
    mr = sum(rect) / n
    est = mf + mr
    vf = sum((f - mf) ** 2 for f in f_unlab) / (N - 1)
    vr = sum((r - mr) ** 2 for r in rect) / (n - 1)
    se = math.sqrt(vf / N + vr / n)
    z = _z(alpha)
    return est, est - z * se, est + z * se
