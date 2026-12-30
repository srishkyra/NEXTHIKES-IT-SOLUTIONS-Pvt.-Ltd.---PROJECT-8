"""Results, registers and artefact management.

Author: Srishti Sharma

- results/results.json is the single authoritative store of headline results.
  Each notebook updates only the keys it owns and never overwrites the whole file.
- The project registers and the traceability matrix are CSV files in results/registers/.
- Figures are saved to results/figures/.
"""

import hashlib
import json
import os
import platform
import sys
import tempfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

# ---------------------------------------------------------------------------
# results.json
# ---------------------------------------------------------------------------
RESULTS_KEYS = (
    "dataset", "eda",
    "task1", "task2", "task3", "task4", "task5", "task6", "task7", "task8",
    "metadata",
)
KEY_OWNERSHIP = {
    "nb01": ("dataset", "eda"),
    "nb02": ("task1", "task2", "task3", "task4", "task7", "task8"),
    "nb03": ("task5", "task6"),
}


def utc_now():
    """Current UTC time as an ISO 8601 string (seconds precision)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def to_builtin(obj):
    """Recursively convert NumPy, pandas and Path objects into JSON-safe Python types."""
    if isinstance(obj, dict):
        return {str(k): to_builtin(v) for k, v in obj.items()}
    if isinstance(obj, pd.Series):
        return to_builtin(obj.to_dict())
    if isinstance(obj, np.ndarray):
        return [to_builtin(v) for v in obj.tolist()]
    if isinstance(obj, (list, tuple, set)):
        return [to_builtin(v) for v in obj]
    if obj is None or obj is pd.NaT:
        return None
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        obj = float(obj)
    if isinstance(obj, float):
        return None if (np.isnan(obj) or np.isinf(obj)) else obj
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if isinstance(obj, Path):
        try:
            return obj.resolve().relative_to(config.PROJECT_ROOT).as_posix()
        except ValueError:
            return obj.as_posix()
    return obj


def _empty_results():
    return {key: {} for key in RESULTS_KEYS}


def load_results(path=None):
    """Load results.json, or return an empty skeleton if it does not exist yet."""
    path = Path(path or config.RESULTS_JSON)
    if not path.exists():
        return _empty_results()
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    for key in RESULTS_KEYS:
        data.setdefault(key, {})
    return data


def _atomic_write_json(data, path):
    """Write JSON to a temporary file first, then replace, so a crash never corrupts the file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def init_results(path=None):
    """Create results.json with all top-level keys if it does not exist. Never overwrites."""
    path = Path(path or config.RESULTS_JSON)
    if not path.exists():
        _atomic_write_json(_empty_results(), path)
    return load_results(path)


def update_results(notebook, key, payload, path=None):
    """Merge `payload` into one key of results.json.

    - A notebook may write only the keys it owns (see KEY_OWNERSHIP).
    - "metadata" is shared: each notebook writes under metadata[notebook].
    - Sub-keys are merged, so later sections add to a key without deleting earlier entries.
    - Every sub-key gets a UTC timestamp in an "_updated_at" map.
    """
    path = Path(path or config.RESULTS_JSON)
    if notebook not in KEY_OWNERSHIP:
        raise ValueError(f"Unknown notebook '{notebook}'. Use one of {list(KEY_OWNERSHIP)}.")
    if key not in RESULTS_KEYS:
        raise ValueError(f"Unknown results key '{key}'.")
    if key != "metadata" and key not in KEY_OWNERSHIP[notebook]:
        raise PermissionError(f"{notebook} does not own the results key '{key}'.")
    if not isinstance(payload, dict):
        raise TypeError("payload must be a dict.")

    data = load_results(path)
    target = data["metadata"].setdefault(notebook, {}) if key == "metadata" else data[key]
    stamp = utc_now()
    timestamps = target.setdefault("_updated_at", {})
    for sub_key, value in to_builtin(payload).items():
        target[sub_key] = value
        timestamps[sub_key] = stamp
    _atomic_write_json(data, path)
    return data


def environment_info(packages):
    """Python, platform and installed package versions."""
    versions = {}
    for package in packages:
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = "not installed"
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": versions,
    }


# ---------------------------------------------------------------------------
# Registers and traceability matrix
# ---------------------------------------------------------------------------
REGISTER_COLUMNS = ["id", "description", "status", "evidence", "last_updated"]
TRACEABILITY_COLUMNS = [
    "task", "objective", "notebook_section", "evidence", "project_output", "status", "last_updated",
]
REGISTER_SCHEMAS = {
    "success_criteria": REGISTER_COLUMNS,
    "requirements_checklist": REGISTER_COLUMNS,
    "assumptions": REGISTER_COLUMNS,
    "limitations": REGISTER_COLUMNS,
    "decisions_log": REGISTER_COLUMNS,
    "traceability_matrix": TRACEABILITY_COLUMNS,
}
ALLOWED_STATUS = {
    "Pending", "In progress", "Met", "Partially met", "Not met",   # criteria, requirements, tasks
    "Open", "Accepted", "Rejected",                                # assumptions
    "Logged", "Mitigated",                                         # limitations
    "Adopted", "Revised", "Superseded",                            # decisions
}


def register_path(name):
    if name not in REGISTER_SCHEMAS:
        raise ValueError(f"Unknown register '{name}'. Use one of {list(REGISTER_SCHEMAS)}.")
    return config.REGISTERS_DIR / f"{name}.csv"


def validate_register(df, name):
    """Check columns, unique non-empty IDs and allowed status values. Raises on failure."""
    columns = REGISTER_SCHEMAS[name]
    id_col = columns[0]
    if list(df.columns) != columns:
        raise ValueError(f"{name}: columns {list(df.columns)} do not match {columns}.")
    if df[id_col].eq("").any() or df[id_col].isna().any():
        raise ValueError(f"{name}: empty {id_col} values.")
    if not df[id_col].is_unique:
        raise ValueError(f"{name}: duplicate {id_col} values.")
    bad = set(df["status"]) - ALLOWED_STATUS
    if bad:
        raise ValueError(f"{name}: invalid status values {bad}.")
    return True


def load_register(name):
    return pd.read_csv(register_path(name), dtype=str, keep_default_na=False)


def save_register(df, name):
    validate_register(df, name)
    df.to_csv(register_path(name), index=False)
    return register_path(name)


def init_register(name, entries, overwrite=False):
    """Create a register from a list of dicts. An existing register is kept unless overwrite=True,
    so re-running Section 1 never wipes progress recorded in later sections."""
    path = register_path(name)
    if path.exists() and not overwrite:
        return load_register(name), False
    df = pd.DataFrame(entries)
    df["last_updated"] = utc_now()
    df = df.reindex(columns=REGISTER_SCHEMAS[name]).fillna("").astype(str)
    save_register(df, name)
    return df, True


def update_register(name, entry_id, **fields):
    """Update fields (e.g. status, evidence) of one register entry."""
    df = load_register(name)
    id_col = REGISTER_SCHEMAS[name][0]
    mask = df[id_col] == str(entry_id)
    if not mask.any():
        raise KeyError(f"{name}: no entry with {id_col} = {entry_id}.")
    for field, value in fields.items():
        if field not in df.columns or field in (id_col, "last_updated"):
            raise KeyError(f"{name}: field '{field}' cannot be updated.")
        df.loc[mask, field] = str(value)
    df.loc[mask, "last_updated"] = utc_now()
    save_register(df, name)
    return df


def add_register_entry(name, entry):
    """Append a new entry (dict) to a register. Raises if the ID already exists."""
    df = load_register(name)
    id_col = REGISTER_SCHEMAS[name][0]
    if str(entry[id_col]) in set(df[id_col]):
        raise ValueError(f"{name}: {id_col} {entry[id_col]} already exists.")
    row = {col: str(entry.get(col, "")) for col in REGISTER_SCHEMAS[name]}
    row["last_updated"] = utc_now()
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    save_register(df, name)
    return df


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def save_figure(fig, name):
    """Save a Matplotlib figure as PNG in results/figures/ and return the path."""
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES_DIR / f"{name}.png"
    fig.savefig(path)
    return path


def save_plotly(fig, name):
    """Save a Plotly figure as a self-contained interactive HTML file (Plotly loaded from CDN)."""
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES_DIR / f"{name}.html"
    fig.write_html(path, include_plotlyjs="cdn")
    return path


def upsert_register_entry(name, entry):
    """Add an entry, or update its description, status and evidence if the ID already exists.
    Safe to re-run: running a section twice never creates duplicate register entries."""
    id_col = REGISTER_SCHEMAS[name][0]
    df = load_register(name)
    if str(entry[id_col]) in set(df[id_col]):
        fields = {k: v for k, v in entry.items() if k not in (id_col, "last_updated")}
        return update_register(name, entry[id_col], **fields)
    return add_register_entry(name, entry)


# ---------------------------------------------------------------------------
# Dataset content hash
# ---------------------------------------------------------------------------
def _canonical_frame(df):
    """Version-independent representation used for content hashing.

    Datetimes become int64 nanoseconds (UTC), numbers and booleans become float64, and
    text and categories become plain strings, so the hash depends on the values only and
    not on how a particular pandas or Parquet version stores them.
    """
    canonical = {}
    for col in df.columns:
        s = df[col]
        if isinstance(s.dtype, pd.CategoricalDtype) or pd.api.types.is_string_dtype(s) or s.dtype == object:
            canonical[col] = s.astype("string").fillna("<NA>").astype(object)
        elif pd.api.types.is_datetime64_any_dtype(s):
            if s.dt.tz is not None:
                s = s.dt.tz_convert("UTC").dt.tz_localize(None)
            canonical[col] = s.to_numpy(dtype="datetime64[ns]").view("int64")
        else:
            canonical[col] = s.astype("float64")
    return pd.DataFrame(canonical, index=pd.RangeIndex(len(df)))


def content_hash(df):
    """SHA-256 of a DataFrame's column names and values (row order matters, index ignored)."""
    canonical = _canonical_frame(df)
    digest = hashlib.sha256()
    digest.update("|".join(map(str, canonical.columns)).encode("utf-8"))
    digest.update(pd.util.hash_pandas_object(canonical, index=False).values.tobytes())
    return digest.hexdigest()
