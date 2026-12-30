"""Integration check for the API and the Streamlit app (NB03 Section 7).

Author: Srishti Sharma

Start the API first (python -m api.app), then in a second terminal run:
    python -m scripts.check_integration
Results are recorded only if every check passes.
"""

import json
import re
import sys
import urllib.error
import urllib.request

from streamlit.testing.v1 import AppTest

from src import config, recommender, results

BASE_URL = f"http://127.0.0.1:{config.API_PORT}"


def call(path, body=None):
    """Return (status code, parsed JSON) for one request."""
    data = None if body is None else (body if isinstance(body, str) else json.dumps(body)).encode()
    request = urllib.request.Request(BASE_URL + path, data=data,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def api_checks(index):
    checks = {}
    status, health = call("/health")
    checks["health returns ok"] = status == 200 and health["status"] == "ok"
    checks["health job count matches"] = health["jobs"] == len(index.jobs)

    status, options = call("/categories")
    checks["categories lists options"] = status == 200 and bool(options["countries"])

    body = {"skills": "python data analysis", "job_type": "Hourly", "min_pay": 30, "top_n": 5}
    status, answer = call("/recommend", body)
    direct = recommender.recommend(index, recommender.build_preferences(index, body))
    checks["recommend returns results"] = status == 200 and answer["count"] == len(direct) > 0
    checks["API matches the module"] = (
        [row["job_id"] for row in answer["results"]] == list(direct["job_id"]))

    bad_requests = {
        "missing skills": {}, "unknown field": {"skills": "python", "colour": "red"},
        "huge minimum pay": '{"skills": "python", "job_type": "Hourly", "min_pay": 1' + "0" * 400 + "}",
        "not JSON": "hello", "not an object": "[1, 2]",
    }
    for name, payload in bad_requests.items():
        status, answer = call("/recommend", payload)
        checks[f"{name} gives 400"] = status == 400 and "errors" in answer
    checks["unknown address gives 404"] = call("/nothing")[0] == 404
    checks["wrong method gives 405"] = call("/recommend")[0] == 405
    checks["large body gives 413"] = call("/recommend", {"skills": "x" * 20_000})[0] == 413
    return checks


def app_checks(index):
    checks = {}
    app = AppTest.from_file(str(config.PROJECT_ROOT / "streamlit_app.py"), default_timeout=180).run()
    checks["app starts without errors"] = not app.exception
    checks["dashboard shows four KPIs"] = len(app.metric) == 4

    def submit(skills):
        app.text_input(key="skills").input(skills)
        next(button for button in app.button if button.label == "Recommend jobs").click().run()

    submit("python data analysis")
    expected = recommender.recommend(
        index, recommender.build_preferences(index, {"skills": "python data analysis"}))
    cards = [block.value for block in app.markdown if re.match(r"#### \d+\. ", block.value)]
    titles = [re.sub(r"\\(.)", r"\1", card.split(". ", 1)[1]) for card in cards]
    checks["app matches the module"] = not app.exception and titles == list(expected["title"])

    submit("")
    checks["app shows a validation message"] = not app.exception and len(app.error) == 1
    return checks


def record(checks):
    results.update_results("nb03", "task5", {"integration": {
        "checks": len(checks), "passed": sum(checks.values()), "names": list(checks),
    }})
    for name, entry_id, evidence in [
        ("success_criteria", "SC-08", "api/app.py, streamlit_app.py, docs/API.md; scripts/check_integration.py"),
        ("requirements_checklist", "REQ-06", "docs/API.md"),
        ("requirements_checklist", "REQ-07", "streamlit_app.py"),
        ("requirements_checklist", "REQ-08", "NB03 S6 pipeline; dashboard tab in streamlit_app.py"),
        ("requirements_checklist", "REQ-11", "Pandas throughout; SQL through SQLite in src/pipeline.py"),
        ("requirements_checklist", "REQ-14", "api/app.py"),
        ("traceability_matrix", "Task 5", "NB03 S1-S5; api/app.py, streamlit_app.py, docs/API.md"),
        ("traceability_matrix", "Task 6", "NB03 S6; dashboard tab in streamlit_app.py"),
    ]:
        results.update_register(name, entry_id, status="Met", evidence=evidence)


def main():
    try:
        call("/health")
    except urllib.error.URLError:
        sys.exit("The API is not running. Start it with: python -m api.app")
    index = recommender.load_index()
    checks = {**api_checks(index), **app_checks(index)}
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"{sum(checks.values())} of {len(checks)} checks passed")
    if not all(checks.values()):
        sys.exit(1)
    record(checks)
    print("Recorded: results task5.integration and the registers")


if __name__ == "__main__":
    main()
