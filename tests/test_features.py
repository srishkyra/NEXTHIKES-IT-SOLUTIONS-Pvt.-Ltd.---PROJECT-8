from src import features


def test_output_has_the_agreed_columns(featured_jobs):
    assert list(featured_jobs.columns) == features.ANALYTICAL_COLUMNS


def test_hourly_midpoint_and_job_type(featured_jobs):
    row = featured_jobs.set_index("job_id").loc["01a001"]
    assert row["hourly_mid"] == 30
    assert str(row["job_type"]) == "Hourly"


def test_categories_come_from_titles(featured_jobs):
    category = featured_jobs.set_index("job_id")["category"].astype(str)
    assert category["01a003"] == "Video, Audio & Animation"
    assert category["01a006"] == "Web Development"


def test_fixed_jobs_have_no_hourly_midpoint(featured_jobs):
    assert featured_jobs.loc[~featured_jobs["is_hourly"], "hourly_mid"].isna().all()
