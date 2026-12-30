"""Feature engineering for the analytical dataset.

Author: Srishti Sharma

Pay, time, title and category features plus analysis flags (NB01 Section 5).
build_features() runs every step in order and returns the analytical dataset.
The notebooks, the monthly pipeline and the tests import from here so every
dataset gets exactly the same features.
"""

import re

import numpy as np
import pandas as pd

from src import categories, cleaning, config

WEEKDAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
RATE_STATUS_ORDER = ["both bounds", "low only", "high only", "no rate", "not applicable"]
BUDGET_BANDS = {
    "bins": [0, 25, 100, 500, 1_000, 5_000, np.inf],
    "labels": [
        "Micro (≤25)",
        "Small (26–100)",
        "Medium (101–500)",
        "Large (501–1,000)",
        "Very large (1,001–5,000)",
        "Major (>5,000)",
    ],
}
PERIOD_ORDER = ["Before collection", "Collection start-up", "Trend window", "After trend window"]


# ---------------------------------------------------------------------------
# Pay features
# ---------------------------------------------------------------------------
def add_pay_features(df):
    """Job type, rate status, hourly midpoint and range, budget bands and log pay.

    The hourly midpoint and range need both bounds; single-bound rows stay missing
    (no imputation). Midpoints are built from raw and from capped bounds.
    """
    out = df.copy()
    hourly = out["is_hourly"]
    low, high = out["hourly_low"], out["hourly_high"]
    both = hourly & low.notna() & high.notna()

    out["job_type"] = pd.Categorical(np.where(hourly, "Hourly", "Fixed-price"), categories=["Hourly", "Fixed-price"])
    out["rate_status"] = pd.Categorical(
        np.select(
            [~hourly, both, hourly & low.notna(), hourly & high.notna()],
            ["not applicable", "both bounds", "low only", "high only"],
            default="no rate",
        ),
        categories=RATE_STATUS_ORDER,
    )
    out["hourly_mid"] = ((low + high) / 2).where(both)
    out["hourly_mid_capped"] = ((out["hourly_low_capped"] + out["hourly_high_capped"]) / 2).where(both)
    out["hourly_range"] = (high - low).where(both)
    out["hourly_range_ratio"] = (high / low).where(both)
    out["hourly_mid_log10"] = np.log10(out["hourly_mid"])
    out["budget_log10"] = np.log10(out["budget"])
    out["budget_band"] = pd.cut(out["budget"], bins=BUDGET_BANDS["bins"], labels=BUDGET_BANDS["labels"], right=True)
    out["has_pay"] = both | (~hourly & out["budget"].notna())
    return out


# ---------------------------------------------------------------------------
# Time features
# ---------------------------------------------------------------------------
def add_time_features(df, trend_start=config.TREND_WINDOW_START, trend_end=config.TREND_WINDOW_END,
                      collection_start=config.COLLECTION_START, anomaly_dates=config.KNOWN_ANOMALY_DATES):
    """Calendar, weekly and collection-period features from the UTC published_date.

    - date: the UTC calendar day (timezone-aware midnight).
    - month_label: 'YYYY-MM' label only, because both months are partial.
    - week_start: Monday of the ISO calendar week.
    - trend_week: 7-day blocks counted from the trend-window start (1 = first block).
      Every full block contains each weekday exactly once, so weekly comparisons are not
      biased by weekday mix. is_full_trend_week marks the complete blocks.
    """
    out = df.copy()
    ts = out["published_date"]
    start = pd.Timestamp(trend_start, tz="UTC")
    end_exclusive = pd.Timestamp(trend_end, tz="UTC") + pd.Timedelta(days=1)
    collection = pd.Timestamp(collection_start, tz="UTC")

    out["date"] = ts.dt.normalize()
    out["month_label"] = ts.dt.strftime("%Y-%m").astype("string")
    out["week_start"] = out["date"] - pd.to_timedelta(ts.dt.day_of_week, unit="D")
    out["weekday"] = pd.Categorical(ts.dt.day_name(), categories=WEEKDAY_ORDER, ordered=True)
    out["weekday_num"] = ts.dt.day_of_week.astype("int8")
    out["hour_utc"] = ts.dt.hour.astype("int8")
    out["is_weekend"] = out["weekday_num"] >= 5

    out["in_trend_window"] = (ts >= start) & (ts < end_exclusive)
    out["period"] = pd.Categorical(
        np.select(
            [ts < collection, ts < start, out["in_trend_window"]],
            PERIOD_ORDER[:3],
            default=PERIOD_ORDER[3],
        ),
        categories=PERIOD_ORDER,
        ordered=True,
    )
    days_from_start = (out["date"] - start).dt.days
    trend_week = (days_from_start // 7 + 1).where(out["in_trend_window"])
    out["trend_week"] = trend_week.astype("Int8")
    n_days = (end_exclusive - start).days
    full_weeks = n_days // 7
    out["is_full_trend_week"] = out["trend_week"].le(full_weeks).fillna(False).astype(bool)
    anomaly_days = pd.to_datetime(list(anomaly_dates)).tz_localize("UTC")
    out["is_anomaly_day"] = out["date"].isin(anomaly_days)
    return out


# ---------------------------------------------------------------------------
# Title and category features
# ---------------------------------------------------------------------------
CATEGORY_TIER_ORDER = ["main", "fallback", "none"]
_MAIN_RULES_ANY = re.compile("|".join(p.pattern for _, p in categories.compile_rules()))


def add_title_features(df):
    """Normalised title, title length features and the rule-based category."""
    out = df.copy()
    out["title_norm"] = categories.normalise_title(out["title"])
    out["title_word_count"] = out["title_norm"].str.split().str.len().fillna(0).astype("int16")
    out["title_char_count"] = out["title"].str.len().astype("int16")
    out["title_has_non_ascii"] = out["title"].str.contains(r"[^\x00-\x7F]", regex=True).astype(bool)
    out["title_norm_empty"] = out["title_norm"].eq("").astype(bool)

    assigned = categories.categorise(out["title_norm"])
    out["category"] = assigned["category"]
    out["category_keyword"] = assigned["category_keyword"].astype("string")
    main_match = out["title_norm"].str.contains(_MAIN_RULES_ANY, regex=True)
    out["category_tier"] = pd.Categorical(
        np.where(out["category"] == categories.OTHER, "none", np.where(main_match, "main", "fallback")),
        categories=CATEGORY_TIER_ORDER,
    )
    return out


# ---------------------------------------------------------------------------
# Analysis flags
# ---------------------------------------------------------------------------
def add_analysis_flags(df, caps):
    """Boolean flags that define which rows each analysis may use."""
    out = df.copy()
    out["pay_analysis_hourly"] = out["is_hourly"] & out["hourly_mid"].notna()
    out["pay_analysis_fixed"] = ~out["is_hourly"] & out["budget"].notna()
    out["pay_above_cap"] = (
        out["hourly_low"].gt(caps["hourly_low"])
        | out["hourly_high"].gt(caps["hourly_high"])
        | out["budget"].gt(caps["budget"])
    )
    out["country_known"] = out["country"].notna()
    out["category_known"] = out["category"] != categories.OTHER
    out["trend_analysis"] = out["in_trend_window"]
    out["weekly_trend_analysis"] = out["in_trend_window"] & out["is_full_trend_week"]
    return out


# ---------------------------------------------------------------------------
# Full feature pipeline
# ---------------------------------------------------------------------------
ANALYTICAL_COLUMNS = [
    # identifiers and clean source fields
    "job_id", "link", "title", "published_date", "is_hourly", "country",
    "hourly_low", "hourly_high", "budget",
    # pay
    "hourly_low_capped", "hourly_high_capped", "budget_capped",
    "job_type", "rate_status", "hourly_mid", "hourly_mid_capped", "hourly_range", "hourly_range_ratio",
    "hourly_mid_log10", "budget_log10", "budget_band", "has_pay",
    # time
    "date", "month_label", "week_start", "weekday", "weekday_num", "hour_utc", "is_weekend",
    "in_trend_window", "period", "trend_week", "is_full_trend_week", "is_anomaly_day",
    # title and category
    "title_norm", "title_word_count", "title_char_count", "title_has_non_ascii", "title_norm_empty",
    "category", "category_keyword", "category_tier",
    # analysis flags
    "pay_analysis_hourly", "pay_analysis_fixed", "pay_above_cap", "country_known", "category_known",
    "trend_analysis", "weekly_trend_analysis",
]


def build_features(df_clean, caps):
    """Clean data (cleaning.CLEAN_COLUMNS) + fixed caps -> analytical dataset (ANALYTICAL_COLUMNS)."""
    out = cleaning.apply_caps(df_clean[cleaning.CLEAN_COLUMNS], caps)
    out = add_pay_features(out)
    out = add_time_features(out)
    out = add_title_features(out)
    out = add_analysis_flags(out, caps)
    return out[ANALYTICAL_COLUMNS].reset_index(drop=True)
