import pytest

from src import cleaning


def test_sample_passes_every_cleaning_check(clean_jobs):
    assert all(cleaning.validate_clean(clean_jobs).values())


def test_rows_without_links_and_repeated_ids_are_removed(clean_jobs):
    assert len(clean_jobs) == 10
    repeated = clean_jobs.loc[clean_jobs["job_id"] == "01a010", "title"]
    assert repeated.tolist() == ["Facebook ads campaign"]


def test_html_entities_are_decoded(clean_jobs):
    assert "Logo & brand design" in set(clean_jobs["title"])


def test_impossible_pay_becomes_missing(clean_jobs):
    row = clean_jobs.set_index("job_id").loc["01a008"]
    assert row[["hourly_low", "hourly_high"]].isna().all()


def test_wrong_columns_are_rejected(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("title,link\nA,B\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unexpected columns"):
        cleaning.load_raw_csv(path)
