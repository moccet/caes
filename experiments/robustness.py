"""Robustness checks for the CAES design numbers (E6 to E9). Standard library only.

All inputs are stated assumptions, not observed data from any deployment.
Run: python experiments/robustness.py   (writes results/robustness.json and results/e6_e9_*.csv)
"""
import csv, json, math, os, random, statistics, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from caes.stats import n_zero_events, design_effect, bernoulli_cusum_params, ppi_mean, wilson, clopper_pearson

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results'); os.makedirs(OUT, exist_ok=True)
SEED = 20261129
res = {}

def write(name, rows):
    with open(f'{OUT}/{name}.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)

# E6. Imperfect human review. If adjudicated double review detects a true S4 error with
# probability s, the zero-event rule bounds the detected rate s*p, so the items needed to
# bound the true rate p below 0.1% are ceil(log(0.05)/log(1 - s*0.001)) (exact).
rows = []
for s in [1.0, 0.95, 0.90, 0.80, 0.70]:
    rows.append(dict(review_sensitivity=s, items_needed_0_1pct=math.ceil(math.log(0.05)/math.log(1 - s*0.001)),
                     true_rate_bound_if_2995_clean=round(1 - 0.05**(1/2995) if s == 1 else (1 - 0.05**(1/2995))/s, 5)))
write('e6_review_sensitivity', rows); res['e6'] = rows

# E7. Is the Kish design effect adequate for zero-event bounds? Clinician error rates follow a
# beta distribution with mean p = 0.1% and intraclass correlation rho; m = 20 notes per clinician.
# Exact probability of observing zero S4 errors when the true mean rate equals the 0.1% target
# (a valid design keeps this at or below 0.05).
def log_beta(a, b): return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
def p_zero_cluster(p, rho, m):
    if rho == 0: return (1 - p) ** m
    ab = 1 / rho - 1; a, b = p * ab, (1 - p) * ab
    return math.exp(log_beta(a, b + m) - log_beta(a, b))
rows = []
p, m = 0.001, 20
for rho in [0.0, 0.01, 0.05, 0.10, 0.20]:
    pz = p_zero_cluster(p, rho, m)
    n_ind = n_zero_events(p); c_ind = math.ceil(n_ind / m)
    n_def = math.ceil(n_ind * design_effect(m, rho)); c_def = math.ceil(n_def / m)
    c_need = 1
    while pz ** c_need > 0.05: c_need += 1
    rows.append(dict(icc=rho, prob_zero_with_2995=round(pz ** c_ind, 5), items_kish=n_def,
                     prob_zero_with_kish=round(pz ** c_def, 5), items_exact_beta_binomial=c_need * m))
write('e7_cluster_check', rows); res['e7'] = rows

# E8. CUSUM robustness (h = 4, designed for 0.5% to 1.5%), 2,000 replicates each.
rng = random.Random(SEED)
def run_len(rate_at, p0, p1, h, cap=400000):
    w1, w0 = bernoulli_cusum_params(p0, p1); s, t = 0.0, 0
    while t < cap:
        t += 1
        s = max(0.0, s + (w1 if rng.random() < rate_at(t) else w0))
        if s >= h: return t
    return cap
h, p0, p1 = 4.0, 0.005, 0.015
out = {}
# (a0) baseline: in-control rate known exactly
arl = sorted(run_len(lambda t: p0, p0, p1, h) for _ in range(2000))
out['known_p0'] = dict(median_items_to_false_alarm=int(statistics.median(arl)),
                       p10_items_to_false_alarm=arl[len(arl)//10],
                       share_false_alarm_before_5000=round(sum(a < 5000 for a in arl)/len(arl), 3),
                       mean_items_to_false_alarm=round(statistics.mean(arl)),
                       mean_items_to_detect_1_5pct=round(statistics.mean(run_len(lambda t: p1, p0, p1, h) for _ in range(2000))))
# (a) in-control rate estimated from a Stage 2 sample of n0 items, CUSUM tuned to the estimate
for n0 in [2000, 5000]:
    arl = []
    for _ in range(2000):
        x = sum(1 for _ in range(n0) if rng.random() < p0)
        ph = max(x, 0.5) / n0
        arl.append(run_len(lambda t: p0, ph, 3 * ph, h))
    arl.sort()
    out[f'estimated_p0_n{n0}'] = dict(median_items_to_false_alarm=int(statistics.median(arl)),
                                      p10_items_to_false_alarm=arl[len(arl)//10],
                                      share_false_alarm_before_5000=round(sum(a < 5000 for a in arl)/len(arl), 3),
                                      mean_items_to_false_alarm=round(statistics.mean(arl)))
# (b) gradual drift: rate rises linearly from 0.5% to 1.5% over 2,000 items, then stays at 1.5%
drift = lambda t: p0 + (p1 - p0) * min(t, 2000) / 2000
rl = [run_len(drift, p0, p1, h) for _ in range(2000)]
out['linear_drift_2000'] = dict(mean_items_to_alarm=round(statistics.mean(rl)), median_items_to_alarm=int(statistics.median(rl)))
# (c) imperfect audit labels: sensitivity 0.9, false-positive rate 0.0005
obs = lambda q: 0.9 * q + 0.0005 * (1 - q)
rl0 = [run_len(lambda t: obs(p0), p0, p1, h) for _ in range(2000)]
rl1 = [run_len(lambda t: obs(p1), p0, p1, h) for _ in range(2000)]
rl0s = sorted(rl0)
out['noisy_labels'] = dict(median_items_to_false_alarm=int(statistics.median(rl0s)), p10_items_to_false_alarm=rl0s[len(rl0s)//10],
                           share_false_alarm_before_5000=round(sum(a < 5000 for a in rl0s)/len(rl0s), 3),
                           mean_items_to_false_alarm=round(statistics.mean(rl0)), mean_items_to_detect_1_5pct=round(statistics.mean(rl1)))
res['e8'] = out

def ppi_tuned(y_lab, f_lab, f_unlab, z=1.959963984540054):
    # Power-tuned prediction-powered estimate of a mean (PPI++, Angelopoulos, Duchi and Zrnic 2023).
    n, N = len(y_lab), len(f_unlab)
    my, mfl, mfu = sum(y_lab)/n, sum(f_lab)/n, sum(f_unlab)/N
    cov = sum((y - my)*(f - mfl) for y, f in zip(y_lab, f_lab))/(n - 1)
    vfl = sum((f - mfl)**2 for f in f_lab)/(n - 1)
    lam = 0.0 if vfl == 0 else cov/((1 + n/N)*vfl)
    est = my + lam*(mfu - mfl)
    vfu = sum((f - mfu)**2 for f in f_unlab)/(N - 1)
    r = [y - lam*f for y, f in zip(y_lab, f_lab)]; mr = sum(r)/n
    se = math.sqrt(lam*lam*vfu/N + sum((x - mr)**2 for x in r)/(n - 1)/n)
    return est, est - z*se, est + z*se

# E9. Prediction-powered inference at the S3-or-worse gate rate (0.5%), 1,000 replicates.
def draw_counts(k, p, se, sp):
    # returns (true positives labelled, list of (y, f)) for k items
    ys, fs = [], []
    for _ in range(k):
        y = 1 if rng.random() < p else 0
        f = (1 if rng.random() < se else 0) if y else (1 if rng.random() > sp else 0)
        ys.append(y); fs.append(f)
    return ys, fs
rows = []
for n_h, N_j, se, sp in [(1000, 50000, 0.95, 0.99), (2000, 50000, 0.95, 0.99), (2000, 50000, 0.98, 0.995)]:
    pr = 0.005; cov_p = cov_cp = cov_w = cov_t = 0; wp = []; wcp = []; ww = []; wt = []; reps = 1000
    for _ in range(reps):
        yl, fl = draw_counts(n_h, pr, se, sp)
        # judge-only set: only the judge's positive count matters for ppi_mean
        pos = 0
        for _ in range(N_j):
            y = rng.random() < pr
            pos += (rng.random() < se) if y else (rng.random() > sp)
        fu = [1] * pos + [0] * (N_j - pos)
        est, lo, hi = ppi_mean(yl, fl, fu); wp.append(hi - lo); cov_p += lo <= pr <= hi
        l2, h2 = clopper_pearson(sum(yl), n_h); wcp.append(h2 - l2); cov_cp += l2 <= pr <= h2
        l3, h3 = wilson(sum(yl), n_h); ww.append(h3 - l3); cov_w += l3 <= pr <= h3
        _, l4, h4 = ppi_tuned(yl, fl, fu); wt.append(h4 - l4); cov_t += l4 <= pr <= h4
    rows.append(dict(n_human=n_h, n_judge=N_j, judge_se=se, judge_sp=sp, coverage_ppi=round(cov_p/reps, 3),
                     coverage_wilson_human_only=round(cov_w/reps, 3), coverage_exact_human_only=round(cov_cp/reps, 3),
                     coverage_ppi_tuned=round(cov_t/reps, 3),
                     width_ratio_vs_wilson=round(statistics.mean(wp)/statistics.mean(ww), 2),
                     width_ratio_tuned_vs_wilson=round(statistics.mean(wt)/statistics.mean(ww), 2),
                     width_ratio_vs_exact=round(statistics.mean(wp)/statistics.mean(wcp), 2)))
write('e9_ppi_rare', rows); res['e9'] = rows

json.dump(res, open(f'{OUT}/robustness.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
