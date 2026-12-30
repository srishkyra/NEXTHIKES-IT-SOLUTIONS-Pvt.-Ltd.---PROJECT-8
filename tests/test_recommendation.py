import pytest

from src import recommender


def recommend(index, **raw):
    return recommender.recommend(index, recommender.build_preferences(index, raw))


def test_best_match_comes_first_with_an_explanation(index):
    results = recommend(index, skills="python data analysis")
    assert results.iloc[0]["title"] == "Python data analysis"
    assert results["rank"].tolist() == list(range(1, len(results) + 1))
    assert results["score"].is_monotonic_decreasing
    assert "Title matches" in results.iloc[0]["explanation"]


def test_job_type_filter_is_respected(index):
    results = recommend(index, skills="video editing", job_type="fixed")
    assert set(results["job_type"].astype(str)) == {"Fixed-price"}


def test_minimum_pay_is_respected(index):
    results = recommend(index, skills="python", job_type="Hourly", min_pay=30)
    assert results["job_id"].tolist() == ["01a001"]


def test_no_match_gives_an_empty_table(index):
    results = recommend(index, skills="python", country="Germany")
    assert results.empty
    assert list(results.columns) == recommender.RESULT_COLUMNS


@pytest.mark.parametrize(("raw", "field"), [
    ({}, "skills"),
    ({"skills": "zzzz"}, "skills"),
    ({"skills": "python", "min_pay": 10}, "job_type"),
    ({"skills": "python", "job_type": "Hourly", "min_pay": 10**400}, "min_pay"),
    ({"skills": "python", "top_n": 0}, "top_n"),
    ({"skills": "python", "colour": "red"}, "colour"),
])
def test_invalid_preferences_name_the_field(index, raw, field):
    with pytest.raises(recommender.PreferenceError) as error:
        recommender.build_preferences(index, raw)
    assert field in error.value.errors
