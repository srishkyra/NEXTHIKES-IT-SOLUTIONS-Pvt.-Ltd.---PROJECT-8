from src import pipeline


def test_ingesting_twice_never_duplicates(sample_csv, caps, tmp_path):
    database = tmp_path / "jobs.db"
    first = pipeline.ingest_file(sample_csv, db_path=database, caps=caps)
    again = pipeline.ingest_file(sample_csv, db_path=database, caps=caps)
    forced = pipeline.ingest_file(sample_csv, db_path=database, caps=caps, force=True)

    assert first["inserted"] == 10
    assert again["status"] == "skipped"
    assert (forced["inserted"], forced["updated"], forced["total_jobs"]) == (0, 10, 10)


def test_dashboard_tables_are_written(sample_csv, caps, tmp_path):
    database = tmp_path / "jobs.db"
    pipeline.ingest_file(sample_csv, db_path=database, caps=caps)
    tables = pipeline.refresh_dashboard(db_path=database, export_dir=tmp_path)

    assert tables["kpi_monthly"]["month"].tolist() == ["2024-02", "2024-03"]
    assert all((tmp_path / f"{name}.csv").exists() for name in tables)
    assert "drift_checks" in tables
