"""Statistical tests with effect sizes and confidence intervals.

Author: Srishti Sharma

Shared by NB01 (bivariate and multivariate EDA) and NB02 (formal testing). Every
test returns a flat dict so results can be collected into one table, corrected
for multiple comparisons and written to results.json. With samples this large,
almost every p-value is tiny, so each test also reports an effect size and a
plain-language size label; conclusions are based on the effect size.
"""

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

# Conventional thresholds (Cohen 1988; Tomczak & Tomczak 2014)
EFFECT_THRESHOLDS = {
    "cramers_v": (0.10, 0.30, 0.50),
    "epsilon_squared": (0.01, 0.06, 0.14),
    "rank_biserial": (0.10, 0.30, 0.50),
    "correlation": (0.10, 0.30, 0.50),
}


def effect_label(value, kind):
    """'negligible', 'small', 'medium' or 'large' for the absolute effect size."""
    small, medium, large = EFFECT_THRESHOLDS[kind]
    v = abs(value)
    if v >= large:
        return "large"
    if v >= medium:
        return "medium"
    if v >= small:
        return "small"
    return "negligible"


def chi_square_test(x, y, name=""):
    """Chi-square test of independence between two categorical Series, with Cramér's V."""
    table = pd.crosstab(x, y)
    chi2, p, dof, expected = stats.chi2_contingency(table, correction=False)
    n = int(table.to_numpy().sum())
    k = min(table.shape) - 1
    v = float(np.sqrt(chi2 / (n * k))) if k > 0 else np.nan
    return {
        "test": name, "method": "Chi-square", "n": n, "statistic": float(chi2), "dof": int(dof),
        "p_value": float(p), "effect_measure": "Cramér's V", "effect_size": v,
        "effect_label": effect_label(v, "cramers_v"),
        "min_expected": float(expected.min()),
    }


def mann_whitney_test(a, b, name="", label_a="a", label_b="b"):
    """Two-sided Mann-Whitney U test with rank-biserial correlation (positive = a tends higher)."""
    a, b = pd.Series(a).dropna(), pd.Series(b).dropna()
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    r = 2 * u / (len(a) * len(b)) - 1
    return {
        "test": name, "method": "Mann-Whitney U", "n": len(a) + len(b), "statistic": float(u), "dof": np.nan,
        "p_value": float(p), "effect_measure": "rank-biserial r", "effect_size": float(r),
        "effect_label": effect_label(r, "rank_biserial"),
        "detail": f"median {label_a} = {a.median():,.2f}, median {label_b} = {b.median():,.2f}",
    }


def kruskal_test(values, groups, name="", min_group_size=1):
    """Kruskal-Wallis H test across groups, with epsilon-squared effect size.

    Groups smaller than min_group_size are left out (reported in 'detail').
    """
    data = pd.DataFrame({"value": values, "group": groups}).dropna()
    sizes = data["group"].value_counts()
    kept = sizes[sizes >= min_group_size].index
    data = data[data["group"].isin(kept)]
    samples = [g["value"].to_numpy() for _, g in data.groupby("group", observed=True)]
    h, p = stats.kruskal(*samples)
    n, k = len(data), len(samples)
    eps2 = float((h - k + 1) / (n - k))
    return {
        "test": name, "method": "Kruskal-Wallis", "n": n, "statistic": float(h), "dof": k - 1,
        "p_value": float(p), "effect_measure": "epsilon²", "effect_size": eps2,
        "effect_label": effect_label(eps2, "epsilon_squared"),
        "detail": f"{k} groups; {int((sizes < min_group_size).sum())} groups below n={min_group_size} left out",
    }


def _fisher_ci(r, n, se_factor=1.0, confidence=0.95):
    """Confidence interval for a correlation via Fisher's z (se_factor > 1 for Spearman)."""
    if n <= 3 or abs(r) >= 1:
        return np.nan, np.nan
    z = np.arctanh(r)
    se = se_factor / np.sqrt(n - 3)
    crit = stats.norm.ppf(0.5 + confidence / 2)
    return float(np.tanh(z - crit * se)), float(np.tanh(z + crit * se))


def correlation_test(x, y, name="", method="spearman"):
    """Pearson or Spearman correlation with a 95% confidence interval (pairs with missing values dropped)."""
    data = pd.DataFrame({"x": x, "y": y}).dropna()
    n = len(data)
    if method == "pearson":
        r, p = stats.pearsonr(data["x"], data["y"])
        lo, hi = _fisher_ci(r, n)
        label = "Pearson"
    else:
        r, p = stats.spearmanr(data["x"], data["y"])
        lo, hi = _fisher_ci(r, n, se_factor=np.sqrt(1 + r ** 2 / 2))  # Bonett & Wright (2000)
        label = "Spearman"
    return {
        "test": name, "method": label, "n": n, "statistic": float(r), "dof": n - 2,
        "p_value": float(p), "effect_measure": f"{label} r", "effect_size": float(r),
        "effect_label": effect_label(r, "correlation"),
        "detail": f"95% CI [{lo:.3f}, {hi:.3f}]",
    }


def results_table(results, alpha=0.05, method="holm"):
    """Collect test dicts into one table and add p-values adjusted for multiple comparisons."""
    table = pd.DataFrame(results)
    table["p_adjusted"] = multipletests(table["p_value"], alpha=alpha, method=method)[1]
    table["significant"] = table["p_adjusted"] < alpha
    columns = ["test", "method", "n", "statistic", "dof", "p_value", "p_adjusted", "significant",
               "effect_measure", "effect_size", "effect_label", "detail", "min_expected"]
    return table.reindex(columns=[c for c in columns if c in table.columns])


def rank_biserial_ci(r, n_a, n_b, confidence=0.95):
    """Approximate confidence interval for a rank-biserial r (Hanley and McNeil, 1982).

    r is converted to the probability of superiority A = (r + 1) / 2, whose standard
    error has a closed form. Heavy ties make the interval approximate.
    """
    a = (r + 1) / 2
    q1, q2 = a / (2 - a), 2 * a ** 2 / (1 + a)
    variance = (a * (1 - a) + (n_a - 1) * (q1 - a ** 2) + (n_b - 1) * (q2 - a ** 2)) / (n_a * n_b)
    margin = 2 * stats.norm.ppf(0.5 + confidence / 2) * np.sqrt(max(variance, 0))
    return float(max(r - margin, -1)), float(min(r + margin, 1))


def median_difference_ci(a, b, n_boot=2000, seed=42, confidence=0.95):
    """Percentile bootstrap interval for median(a) - median(b).

    The median of a resample is a random order statistic of the original sample, so it
    is drawn directly from a Beta distribution instead of resampling every row.
    """
    rng = np.random.default_rng(seed)
    medians = []
    for sample in (a, b):
        values = np.sort(np.asarray(pd.Series(sample).dropna(), dtype=float))
        n = len(values)
        position = rng.beta((n + 1) / 2, (n + 1) / 2, size=n_boot)
        medians.append(values[np.minimum((position * n).astype(int), n - 1)])
    tail = (1 - confidence) / 2
    low, high = np.quantile(medians[0] - medians[1], [tail, 1 - tail])
    return float(low), float(high)
