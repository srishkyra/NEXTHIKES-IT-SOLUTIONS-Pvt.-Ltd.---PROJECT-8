"""Shared fixtures. The sample jobs are invented test data, not real postings.

Author: Srishti Sharma
"""

from pathlib import Path

import pytest

from src import cleaning, config, features, recommender

SAMPLE_CSV = Path(__file__).parent / "fixtures" / "sample_jobs.csv"
CAPS = {"hourly_low": 75.0, "hourly_high": 200.0, "budget": 9999.0}


@pytest.fixture(scope="session")
def sample_csv():
    return SAMPLE_CSV


@pytest.fixture(scope="session")
def caps():
    return dict(CAPS)


@pytest.fixture(scope="session")
def clean_jobs():
    clean, _ = cleaning.clean_raw(cleaning.load_raw_csv(SAMPLE_CSV))
    return clean


@pytest.fixture(scope="session")
def featured_jobs(clean_jobs):
    return features.build_features(clean_jobs, CAPS)


@pytest.fixture(scope="session")
def index(featured_jobs):
    return recommender.build_job_index(featured_jobs, min_df=1)


@pytest.fixture
def temp_project(tmp_path, monkeypatch):
    """Point results and registers at a temporary folder, so tests never touch real files."""
    monkeypatch.setattr(config, "RESULTS_JSON", tmp_path / "results.json")
    monkeypatch.setattr(config, "REGISTERS_DIR", tmp_path)
    return tmp_path
