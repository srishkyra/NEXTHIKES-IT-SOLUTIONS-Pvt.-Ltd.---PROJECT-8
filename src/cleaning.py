"""Raw data loading, integrity checks and cleaning helpers.

Author: Srishti Sharma

Loading and hashing helpers (NB01 Section 2) and the cleaning pipeline
(NB01 Section 3). The notebooks, the monthly pipeline and the tests import from
here so the logic exists only once.
"""

import hashlib
import html
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

RAW_COLUMNS = [
    "title",
    "link",
    "published_date",
    "is_hourly",
    "hourly_low",
    "hourly_high",
    "budget",
    "country",
]

# HTML entities such as &amp; &quot; &#39; found in job titles
HTML_ENTITY_PATTERN = r"&[A-Za-z]+;|&#\d+;"


def sha256_file(path, chunk_size=1024 * 1024):
    """SHA-256 hash of a file, read in chunks so large files do not fill memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_raw_csv(path=None):
    """Load the raw CSV exactly as delivered (no type conversion, no cleaning).

    Raises FileNotFoundError with set-up guidance if the file is missing, and
    ValueError if the columns differ from the expected raw schema.
    """
    path = Path(path or config.RAW_CSV)
    if not path.exists():
        raise FileNotFoundError(
            f"Raw data not found at {path}. Download the dataset and place "
            f"'{config.RAW_CSV_NAME}' in data/raw/."
        )
    df = pd.read_csv(path)
    if list(df.columns) != RAW_COLUMNS:
        raise ValueError(f"Unexpected columns: {list(df.columns)}. Expected {RAW_COLUMNS}.")
    return df


# ---------------------------------------------------------------------------
# Section 3: cleaning
# ---------------------------------------------------------------------------
JOB_ID_PATTERN = r"%7E(0[0-9a-f]+)"
CLEAN_COLUMNS = [
    "job_id",
    "title",
    "link",
    "published_date",
    "is_hourly",
    "hourly_low",
    "hourly_high",
    "budget",
    "country",
]


def extract_job_id(link):
    """Upwork job ID (the part after '~' in the URL, written as %7E). Missing if not found."""
    return link.astype("string").str.extract(JOB_ID_PATTERN, expand=False)


def clean_text(series):
    """Decode HTML entities once (e.g. '&amp;' -> '&'), collapse repeated whitespace and trim.

    Case and wording are preserved. Empty results become missing.
    """
    text = series.astype("string")
    decoded = text.map(html.unescape, na_action="ignore").astype("string")
    cleaned = decoded.str.replace(r"\s+", " ", regex=True).str.strip()
    return cleaned.mask(cleaned == "")


def invalid_pay_masks(df):
    """Boolean masks for pay values that cannot be valid offers."""
    return {
        "hourly_low_not_positive": df["hourly_low"].le(0),
        "hourly_high_not_positive": df["hourly_high"].le(0),
        "hourly_low_above_high": df["hourly_low"].gt(df["hourly_high"]),
        "budget_not_positive": df["budget"].le(0),
        "budget_on_hourly_job": df["is_hourly"] & df["budget"].notna(),
        "rate_on_fixed_job": ~df["is_hourly"] & (df["hourly_low"].notna() | df["hourly_high"].notna()),
    }


def clean_raw(df_raw):
    """Apply the agreed cleaning steps to a raw DataFrame.

    Returns (clean DataFrame, cleaning log DataFrame). Steps:
    1. Drop rows without a link (no identifier, cannot be traced).
    2. Extract the Upwork job ID from the link.
    3. Remove job-ID duplicates (the same posting captured again after the client edited it),
       keeping the last occurrence in file order as the latest version.
    4. Parse published_date as a UTC datetime.
    5. Decode HTML entities and normalise whitespace in title and country.
    6. Drop rows whose cleaned title is empty.
    7. Set impossible pay values to missing (non-positive values, low above high, pay field on
       the wrong job type). Valid extremes are kept for Section 4.
    8. Set final data types and column order.
    """
    log = []
    df = df_raw.copy()

    def record(step, rows_before, detail=""):
        log.append({"step": step, "rows_before": rows_before, "rows_after": len(df),
                    "rows_removed": rows_before - len(df), "detail": detail})

    n = len(df)
    df = df[df["link"].notna()].copy()
    record("Drop rows without a link", n)

    n = len(df)
    df["job_id"] = extract_job_id(df["link"])
    missing_ids = int(df["job_id"].isna().sum())
    df = df[df["job_id"].notna()].copy()
    record("Extract job ID; drop rows without one", n, f"{missing_ids} link(s) without a job ID")

    n = len(df)
    n_dup_ids = int(df["job_id"].duplicated(keep=False).sum())
    df = df[~df["job_id"].duplicated(keep="last")].copy()
    record("Remove job-ID duplicates (keep last in file order)", n,
           f"{n_dup_ids} rows shared a job ID")

    n = len(df)
    df["published_date"] = pd.to_datetime(df["published_date"], utc=True, format="ISO8601")
    unparsed = int(df["published_date"].isna().sum())
    df = df[df["published_date"].notna()].copy()
    record("Parse published_date as UTC datetime", n, f"{unparsed} unparseable")

    n = len(df)
    df["title"] = clean_text(df["title"])
    df["country"] = clean_text(df["country"])
    empty_titles = int(df["title"].isna().sum())
    df = df[df["title"].notna()].copy()
    record("Decode HTML entities and normalise whitespace (title, country); drop empty titles", n,
           f"{empty_titles} empty title(s)")

    n = len(df)
    for col in ["hourly_low", "hourly_high", "budget"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
    df["is_hourly"] = df["is_hourly"].astype(bool)
    masks = invalid_pay_masks(df)
    counts = {name: int(mask.sum()) for name, mask in masks.items()}
    df.loc[masks["hourly_low_not_positive"] | masks["hourly_low_above_high"], "hourly_low"] = np.nan
    df.loc[masks["hourly_high_not_positive"] | masks["hourly_low_above_high"], "hourly_high"] = np.nan
    df.loc[masks["budget_not_positive"] | masks["budget_on_hourly_job"], "budget"] = np.nan
    df.loc[masks["rate_on_fixed_job"], ["hourly_low", "hourly_high"]] = np.nan
    record("Set impossible pay values to missing", n,
           "; ".join(f"{k}={v}" for k, v in counts.items()))

    for col in ["job_id", "title", "link", "country"]:
        df[col] = df[col].astype("string")
    df = df[CLEAN_COLUMNS].reset_index(drop=True)
    return df, pd.DataFrame(log)


def validate_clean(df):
    """Named checks on a cleaned DataFrame. Every value must be True."""
    masks = invalid_pay_masks(df)
    return {
        "columns_in_expected_order": list(df.columns) == CLEAN_COLUMNS,
        "job_id_unique": bool(df["job_id"].is_unique),
        "job_id_complete": bool(df["job_id"].notna().all()),
        "link_unique": bool(df["link"].is_unique),
        "title_complete": bool(df["title"].notna().all()),
        "published_date_is_utc_datetime": str(df["published_date"].dtype).startswith("datetime64")
        and str(df["published_date"].dt.tz) == "UTC",
        "published_date_complete": bool(df["published_date"].notna().all()),
        "is_hourly_boolean": df["is_hourly"].dtype == bool,
        "no_html_entities_in_country": not bool(df["country"].str.contains(HTML_ENTITY_PATTERN, regex=True).fillna(False).any()),
        "no_repeated_whitespace_in_title": not bool(df["title"].str.contains(r"\s{2,}", regex=True).any()),
        "no_invalid_pay": not any(bool(m.any()) for m in masks.values()),
    }



# ---------------------------------------------------------------------------
# Section 4: outlier detection and treatment
# ---------------------------------------------------------------------------
def iqr_fences(series, k=1.5, log_scale=False):
    """Lower and upper Tukey fences (Q1 - k*IQR, Q3 + k*IQR).

    With log_scale=True the fences are computed on log10 values and returned on the
    original scale, which suits strongly right-skewed pay data.
    """
    values = series.dropna()
    if log_scale:
        values = np.log10(values)
    q1, q3 = values.quantile([0.25, 0.75])
    lower, upper = q1 - k * (q3 - q1), q3 + k * (q3 - q1)
    if log_scale:
        lower, upper = 10 ** lower, 10 ** upper
    return float(lower), float(upper)


def compute_upper_caps(df, columns=config.PAY_COLUMNS, quantile=config.WINSOR_UPPER_QUANTILE):
    """Upper winsorisation caps: the given quantile of each pay column (missing values ignored)."""
    return {col: float(df[col].dropna().quantile(quantile)) for col in columns}


def apply_caps(df, caps):
    """Add a '<column>_capped' copy of each pay column with values above its cap set to the cap.

    Raw columns are untouched and missing values stay missing. The same fixed caps are
    reused for new monthly data so that capped values are comparable over time.
    """
    out = df.copy()
    for col, cap in caps.items():
        out[f"{col}_capped"] = out[col].clip(upper=cap)
    return out
