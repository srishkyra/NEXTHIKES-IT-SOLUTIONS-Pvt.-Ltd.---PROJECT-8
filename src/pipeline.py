"""Monthly ingestion, SQLite storage, dashboard tables and drift checks.

Author: Srishti Sharma

A new monthly file goes through the same cleaning and feature steps as the
historical data (NB01), with the same stored caps. Jobs are stored by job_id, so
re-ingesting never creates duplicates. Dashboard tables are rebuilt after each
ingestion (NB03 Section 6).
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from src import cleaning, config, features, results

JOB_COLUMNS = [
    "job_id", "title", "link", "published_at", "date", "month", "week_start", "category",
    "country", "job_type", "hourly_mid", "budget", "hourly_mid_capped", "budget_capped",
    "source_file",
]
NUMERIC_COLUMNS = ("hourly_mid", "budget", "hourly_mid_capped", "budget_capped")
DASHBOARD_TABLES = (
    "kpi_weekly", "kpi_monthly", "category_weekly", "category_monthly", "country_monthly",
)


def write_monthly_files(raw_path=None, out_dir=None, first_new_month="2024-03"):
    """Simulate monthly delivery: one baseline file and one file per later month.

    The baseline holds every posting published before first_new_month.
    Returns the file paths in the order they should be ingested.
    """
    out_dir = Path(out_dir or config.MONTHLY_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = cleaning.load_raw_csv(raw_path)
    published = pd.to_datetime(raw["published_date"], utc=True, format="ISO8601")
    month = published.dt.strftime("%Y-%m")
    paths = [out_dir / "jobs_baseline.csv"]
    raw[month < first_new_month].to_csv(paths[0], index=False)
    for label in sorted(month[month >= first_new_month].unique()):
        paths.append(out_dir / f"jobs_{label}.csv")
        raw[month == label].to_csv(paths[-1], index=False)
    return paths


def load_caps():
    """The pay caps computed once on the historical data (D-25)."""
    return results.load_results()["dataset"]["outliers"]["caps"]


def prepare_file(path, caps):
    """Raw monthly CSV -> validated rows with the columns stored in the database."""
    path = Path(path)
    clean, _ = cleaning.clean_raw(cleaning.load_raw_csv(path))
    failed = [name for name, passed in cleaning.validate_clean(clean).items() if not passed]
    if failed:
        raise ValueError(f"{path.name} failed cleaning checks: {failed}")
    jobs = features.build_features(clean, caps)
    jobs["published_at"] = jobs["published_date"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    jobs["date"] = jobs["date"].dt.strftime("%Y-%m-%d")
    jobs["week_start"] = jobs["week_start"].dt.strftime("%Y-%m-%d")
    jobs["month"] = jobs["month_label"]
    jobs["source_file"] = path.name
    return jobs[JOB_COLUMNS]


def connect(db_path=None):
    """Open the database and create the two base tables if they are missing."""
    db_path = Path(db_path or config.SQLITE_DB)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    columns = ", ".join(
        f"{name} {'REAL' if name in NUMERIC_COLUMNS else 'TEXT'}"
        f"{' PRIMARY KEY' if name == 'job_id' else ''}"
        for name in JOB_COLUMNS
    )
    connection.execute(f"CREATE TABLE IF NOT EXISTS jobs ({columns})")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS ingestion_log (file TEXT, file_hash TEXT, ingested_at TEXT, "
        "rows_read INTEGER, inserted INTEGER, updated INTEGER, total_jobs INTEGER)"
    )
    return connection


def reset_database(db_path=None):
    """Delete the database so a load can start from nothing."""
    Path(db_path or config.SQLITE_DB).unlink(missing_ok=True)


def read_table(name, db_path=None):
    if name not in (*DASHBOARD_TABLES, "jobs", "ingestion_log", "drift_checks"):
        raise ValueError(f"Unknown table '{name}'.")
    with closing(connect(db_path)) as connection:
        return pd.read_sql_query(f"SELECT * FROM {name}", connection)


def ingest_file(path, db_path=None, caps=None, force=False):
    """Add one monthly file to the database and return what happened.

    A file already ingested (same content hash) is skipped unless force=True.
    A job_id that is already stored is replaced by the newer row (D-56).
    """
    path = Path(path)
    file_hash = cleaning.sha256_file(path)
    with closing(connect(db_path)) as connection:
        seen = connection.execute(
            "SELECT 1 FROM ingestion_log WHERE file_hash = ?", (file_hash,)
        ).fetchone()
        total = connection.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        if seen and not force:
            return {"file": path.name, "status": "skipped", "rows_read": 0,
                    "inserted": 0, "updated": 0, "total_jobs": total}

        jobs = prepare_file(path, caps or load_caps())
        records = jobs.astype(object).where(jobs.notna(), None).itertuples(index=False, name=None)
        placeholders = ", ".join("?" * len(JOB_COLUMNS))
        updates = ", ".join(f"{name} = excluded.{name}" for name in JOB_COLUMNS[1:])
        with connection:  # one transaction: the rows and the log are saved together
            connection.executemany(
                f"INSERT INTO jobs ({', '.join(JOB_COLUMNS)}) VALUES ({placeholders}) "
                f"ON CONFLICT(job_id) DO UPDATE SET {updates}",
                records,
            )
            new_total = connection.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            inserted = new_total - total
            connection.execute(
                "INSERT INTO ingestion_log VALUES (?, ?, ?, ?, ?, ?, ?)",
                (path.name, file_hash, results.utc_now(), len(jobs), inserted,
                 len(jobs) - inserted, new_total),
            )
    return {"file": path.name, "status": "ingested", "rows_read": len(jobs),
            "inserted": inserted, "updated": len(jobs) - inserted, "total_jobs": new_total}


def full_days(jobs):
    """Rows that fall on complete collection days: inside the trend window, not an anomaly day."""
    inside = jobs["date"].between(config.TREND_WINDOW_START, config.TREND_WINDOW_END)
    return jobs[inside & ~jobs["date"].isin(list(config.KNOWN_ANOMALY_DATES))]


def daily_rate(jobs):
    """Weekday-balanced jobs per day: the mean of the seven weekday means."""
    if jobs.empty:
        return float("nan")
    counts = jobs.groupby("date").size()
    weekday = pd.to_datetime(counts.index).day_of_week
    return float(counts.groupby(weekday).mean().mean())


def _summary(group):
    """KPIs for one period or one segment within a period."""
    complete = full_days(group)
    return {
        "jobs": len(group),
        "full_days": complete["date"].nunique(),
        "jobs_per_full_day": daily_rate(complete),
        "hourly_share_pct": group["job_type"].eq("Hourly").mean() * 100,
        "median_hourly_mid": group["hourly_mid"].median(),
        "median_budget": group["budget"].median(),
    }


def _period_table(jobs, period):
    rows = [{period: key, **_summary(group)} for key, group in jobs.groupby(period)]
    return pd.DataFrame(rows)


def _segment_table(jobs, period, segment):
    totals = jobs.groupby(period).size()
    table = jobs.groupby([period, segment]).agg(
        jobs=("job_id", "size"),
        median_hourly_mid=("hourly_mid", "median"),
        median_budget=("budget", "median"),
    ).reset_index()
    table["share_pct"] = table["jobs"] / table[period].map(totals) * 100
    return table


def build_dashboard_tables(jobs):
    """Aggregate the stored jobs. Postings from before collection started are left out."""
    recent = jobs[jobs["date"] >= config.COLLECTION_START].copy()
    recent["country"] = recent["country"].fillna("Unknown")
    return {
        "kpi_weekly": _period_table(recent, "week_start"),
        "kpi_monthly": _period_table(recent, "month"),
        "category_weekly": _segment_table(recent, "week_start", "category"),
        "category_monthly": _segment_table(recent, "month", "category"),
        "country_monthly": _segment_table(recent, "month", "country"),
    }


def drift_checks(jobs, baseline_month, new_month):
    """Compare a new month with the baseline month, using full days only."""
    complete = full_days(jobs)
    base = complete[complete["month"] == baseline_month]
    new = complete[complete["month"] == new_month]
    if base.empty or new.empty:
        raise ValueError("Both months need at least one full collection day.")

    rows = []

    def add(check, item, before, after, relative, threshold):
        change = (after - before) / before if relative else after - before
        rows.append({
            "check": check, "item": item, "baseline": before, "new": after, "change": change,
            "unit": "relative" if relative else "percentage points",
            "threshold": threshold, "flagged": bool(abs(change) > threshold),
        })

    add("volume", "jobs per day", daily_rate(base), daily_rate(new),
        True, config.DRIFT_VOLUME_THRESHOLD)
    for column, item in (("hourly_mid", "median hourly midpoint"), ("budget", "median fixed budget")):
        add("pay", item, base[column].median(), new[column].median(),
            True, config.DRIFT_PAY_THRESHOLD)
    add("job type", "hourly share", base["job_type"].eq("Hourly").mean() * 100,
        new["job_type"].eq("Hourly").mean() * 100, False, config.DRIFT_SHARE_THRESHOLD)

    for check, column in (("category mix", "category"), ("country mix", "country")):
        before = base[column].fillna("Unknown").value_counts(normalize=True) * 100
        after = new[column].fillna("Unknown").value_counts(normalize=True) * 100
        items = before.index.union(after.index)
        if column == "country":
            items = before.drop("Unknown", errors="ignore").head(config.DRIFT_TOP_COUNTRIES).index
        for item in items:
            add(check, item, before.get(item, 0.0), after.get(item, 0.0),
                False, config.DRIFT_SHARE_THRESHOLD)
    return pd.DataFrame(rows)


def refresh_dashboard(db_path=None, export_dir=None):
    """Rebuild every dashboard table, store it in SQLite and export a CSV copy."""
    export_dir = Path(export_dir or config.APP_DATA_DIR)
    export_dir.mkdir(parents=True, exist_ok=True)
    jobs = read_table("jobs", db_path)
    tables = build_dashboard_tables(jobs)
    months = sorted(full_days(jobs)["month"].unique())
    if len(months) >= 2:
        tables["drift_checks"] = drift_checks(jobs, months[-2], months[-1])
    with closing(connect(db_path)) as connection, connection:
        connection.execute("DROP TABLE IF EXISTS drift_checks")
        for name, table in tables.items():
            table.to_sql(name, connection, if_exists="replace", index=False)
    (export_dir / "drift_checks.csv").unlink(missing_ok=True)
    for name, table in tables.items():
        table.to_csv(export_dir / f"{name}.csv", index=False)
    return tables
