"""Statistical helpers shared by analyze.py and composite.py."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats, integrate
import statsmodels.formula.api as smf

from load import CONDITIONS, SHORT

COND = [SHORT[c] for c in CONDITIONS]
RNG = np.random.default_rng(20261128)

# ============================================================ statistical helpers

def jzs_bf10(t, n, r=0.707):
    """Default Bayes factor for a one-sample / paired t (Rouder et al., 2009)."""
    nu = n - 1
    def integrand(g):
        a = 1 + n * g * r * r
        return (a ** -0.5 * (1 + t * t / (a * nu)) ** (-(nu + 1) / 2)
                * (2 * math.pi) ** -0.5 * g ** -1.5 * math.exp(-1 / (2 * g)))
    num, _ = integrate.quad(integrand, 0, np.inf, limit=200)
    den = (1 + t * t / nu) ** (-(nu + 1) / 2)
    return num / den


def boot_ci(x, n=10000, stat=np.mean):
    x = np.asarray(x, float)
    idx = RNG.integers(0, len(x), (n, len(x)))
    b = stat(x[idx], axis=1)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def paired(diff):
    """Summary of within-person differences."""
    d = np.asarray(pd.Series(diff).dropna(), float)
    n = len(d)
    m, sd = d.mean(), d.std(ddof=1)
    t, p = stats.ttest_1samp(d, 0)
    se = sd / math.sqrt(n)
    tcrit = stats.t.ppf(0.975, n - 1)
    try:
        w = stats.wilcoxon(d).pvalue
    except ValueError:
        w = float("nan")
    return dict(n=n, mean=m, sd=sd, ci_lo=m - tcrit * se, ci_hi=m + tcrit * se,
                boot_lo=boot_ci(d)[0], boot_hi=boot_ci(d)[1],
                dz=m / sd if sd > 0 else float("nan"), t=t, p=p, p_wilcoxon=w,
                bf10=jzs_bf10(t, n), n_pos=int((d > 0).sum()), n_neg=int((d < 0).sum()))


def n_for_power(dz, power=0.8, alpha=0.05):
    """Pairs needed for a two-sided paired t at this effect size."""
    if not np.isfinite(dz) or abs(dz) < 1e-6:
        return float("inf")
    for n in range(3, 5000):
        nc = abs(dz) * math.sqrt(n)
        tc = stats.t.ppf(1 - alpha / 2, n - 1)
        pw = stats.nct.sf(tc, n - 1, nc) + stats.nct.cdf(-tc, n - 1, nc)
        if pw >= power:
            return n
    return float("inf")


def mde(n, power=0.8, alpha=0.05):
    """Smallest dz a paired t with n pairs detects at this power."""
    lo, hi = 0.01, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        nc = mid * math.sqrt(n)
        tc = stats.t.ppf(1 - alpha / 2, n - 1)
        pw = stats.nct.sf(tc, n - 1, nc) + stats.nct.cdf(-tc, n - 1, nc)
        if not np.isfinite(pw):
            pw = 1.0
        lo, hi = (lo, mid) if pw >= power else (mid, hi)
    return hi


def wide(df, metric, scen, conds=COND):
    w = df[df.scenario == scen].pivot_table(index="name", columns="cond", values=metric)
    return w.reindex(columns=[c for c in conds if c in w.columns])


def icc(w):
    """ICC(3,1) consistency and ICC(2,1) absolute agreement on a complete
    subjects x sessions matrix (Shrout & Fleiss, 1979)."""
    x = w.dropna().values
    n, k = x.shape
    gm = x.mean()
    ssr = k * ((x.mean(1) - gm) ** 2).sum()
    ssc = n * ((x.mean(0) - gm) ** 2).sum()
    sst = ((x - gm) ** 2).sum()
    sse = sst - ssr - ssc
    msr, msc, mse = ssr / (n - 1), ssc / (k - 1), sse / ((n - 1) * (k - 1))
    icc3 = (msr - mse) / (msr + (k - 1) * mse)
    icc2 = (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)
    return float(icc3), float(icc2), n


def lmm(formula, data, groups="name"):
    m = smf.mixedlm(formula, data, groups=data[groups])
    last = None
    for method in ("lbfgs", "powell", "nm", "bfgs"):
        try:
            return m.fit(reml=False, method=method)
        except (np.linalg.LinAlgError, ValueError) as e:
            last = e
    raise last


def lrt(full, null):
    stat = 2 * (full.llf - null.llf)
    df = len(full.fe_params) - len(null.fe_params)
    return float(stat), int(df), float(stats.chi2.sf(stat, df))


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


