"""Central configuration for the Job Market Analysis and Recommendation System.

Author: Srishti Sharma

Every path is built from the project root, so the same code runs unchanged in the
notebooks, the Flask API, the Streamlit app, the tests and the Docker containers.
New constants are added here as later sections need them.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
APP_DATA_DIR = DATA_DIR / "app"
MONTHLY_DIR = DATA_DIR / "monthly"

RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
REGISTERS_DIR = RESULTS_DIR / "registers"
RESULTS_JSON = RESULTS_DIR / "results.json"

RAW_CSV_NAME = "all_upwork_jobs_2024-02-07-2024-03-24.csv"
RAW_CSV = RAW_DIR / RAW_CSV_NAME
PROCESSED_PARQUET = PROCESSED_DIR / "jobs_clean.parquet"
SQLITE_DB = APP_DATA_DIR / "jobs.db"

REQUIRED_DIRS = (
    RAW_DIR,
    PROCESSED_DIR,
    APP_DATA_DIR,
    MONTHLY_DIR,
    FIGURES_DIR,
    REGISTERS_DIR,
)

# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------
SEED = 42

# ---------------------------------------------------------------------------
# Dataset time facts (all timestamps are UTC)
# ---------------------------------------------------------------------------
TIMEZONE = "UTC"
COLLECTION_START = "2024-02-13"
TREND_WINDOW_START = "2024-02-16"
TREND_WINDOW_END = "2024-03-23"  # inclusive
KNOWN_ANOMALY_DATES = {
    "2024-02-13": "Collection start (08:00 UTC)",
    "2024-02-15": "Collection outage until 18:00 UTC",
    "2024-03-24": "Partial day (collection ended 14:16 UTC)",
}

# ---------------------------------------------------------------------------
# Outlier treatment (NB01 Section 4)
# ---------------------------------------------------------------------------
PAY_COLUMNS = ("hourly_low", "hourly_high", "budget")
WINSOR_UPPER_QUANTILE = 0.99  # upper tail only; the lower tail is kept as posted

def ensure_directories():
    """Create every required project directory if it does not exist yet."""
    for directory in REQUIRED_DIRS:
        directory.mkdir(parents=True, exist_ok=True)
    return REQUIRED_DIRS

# ---------------------------------------------------------------------------
# Notebook 02: inference and forecasting parameters
# ---------------------------------------------------------------------------
NB02_ALPHA = 0.05
NB02_CORRECTION = "holm"
MIN_KEYWORD_COUNT = 200  # minimum postings with pay, counted per job type
N_BOOTSTRAP = 2000  # resamples for bootstrap confidence intervals
SEASONAL_PERIOD_DAYS = 7
FORECAST_HORIZON_DAYS = 7  # primary horizon
FORECAST_HORIZON_MAX_DAYS = 14  # secondary horizon

RECOMMENDER_TOP_N = 10
RECOMMENDER_MAX_TOP_N = 50
RECOMMENDER_WEIGHTS = {"relevance": 0.70, "pay_fit": 0.15, "recency": 0.15}
RECENCY_HALF_LIFE_DAYS = 7
RECOMMENDER_MIN_DF = 5
RECOMMENDER_MIN_RELEVANCE = 0.15


# Monthly pipeline and drift monitoring (NB03 S6). Thresholds are rules of thumb.
DRIFT_VOLUME_THRESHOLD = 0.10  # relative change in jobs per day
DRIFT_PAY_THRESHOLD = 0.10  # relative change in median pay
DRIFT_SHARE_THRESHOLD = 2.0  # change in a share, in percentage points
DRIFT_TOP_COUNTRIES = 10  # countries checked, ranked by the baseline month

# API (NB03 S7). Port 8000, because macOS AirPlay already uses 5000.
API_HOST = "127.0.0.1"
API_PORT = 8000
API_MAX_BODY_BYTES = 10_000
