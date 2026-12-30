import json

import pandas as pd
import pytest

from src import config, features, results


def test_notebooks_can_write_only_their_own_keys(temp_project):
    results.update_results("nb03", "task5", {"a": 1})
    results.update_results("nb03", "task5", {"b": 2})
    assert results.load_results()["task5"]["a"] == 1
    with pytest.raises(PermissionError):
        results.update_results("nb03", "task1", {"a": 1})


def test_register_upsert_does_not_duplicate(temp_project):
    results.init_register("limitations", [{"id": "L-01", "description": "x", "status": "Logged", "evidence": "e"}])
    results.upsert_register_entry("limitations", {"id": "L-01", "description": "y", "status": "Logged"})
    register = results.load_register("limitations")
    assert register["description"].tolist() == ["y"]


def test_content_hash_changes_with_the_values():
    frame = pd.DataFrame({"a": [1, 2]})
    assert results.content_hash(frame) == results.content_hash(frame.copy())
    assert results.content_hash(frame) != results.content_hash(pd.DataFrame({"a": [1, 3]}))


@pytest.mark.skipif(not config.RESULTS_JSON.exists(), reason="results.json is not present")
def test_committed_results_have_every_key():
    with config.RESULTS_JSON.open(encoding="utf-8") as handle:
        assert set(results.RESULTS_KEYS) <= set(json.load(handle))


@pytest.mark.skipif(not config.PROCESSED_PARQUET.exists(), reason="processed data is not present")
def test_committed_parquet_has_the_agreed_columns():
    frame = pd.read_parquet(config.PROCESSED_PARQUET)
    assert list(frame.columns) == features.ANALYTICAL_COLUMNS
    assert frame["job_id"].is_unique
