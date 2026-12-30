"""Smoke test for the running containers (NB03 Section 8).

Author: Srishti Sharma

Start the stack (docker compose up -d --build), then run:
    python -m scripts.smoke_test
Results are recorded only if every check passes.
"""

import json
import sys
import time
import urllib.error
import urllib.request

from src import results

API_URL = "http://127.0.0.1:8000"
DASHBOARD_URL = "http://127.0.0.1:8501"
WAIT_SECONDS = 180


def fetch(url, body=None):
    """Return (status code, response text)."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def wait_for(url):
    """Containers need time to load the data, so retry until the address answers."""
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        try:
            if fetch(url)[0] == 200:
                return
        except OSError:
            pass
        time.sleep(3)
    sys.exit(f"No answer from {url} after {WAIT_SECONDS} s. Run: docker compose logs")


def run_checks():
    wait_for(f"{API_URL}/health")
    wait_for(f"{DASHBOARD_URL}/_stcore/health")
    checks = {}

    status, text = fetch(f"{API_URL}/health")
    checks["API health"] = status == 200 and json.loads(text)["status"] == "ok"
    status, text = fetch(f"{API_URL}/categories")
    checks["API categories"] = status == 200 and len(json.loads(text)["categories"]) > 0
    status, text = fetch(f"{API_URL}/recommend", {"skills": "python data analysis", "top_n": 5})
    checks["API recommend"] = status == 200 and json.loads(text)["count"] == 5
    checks["API validation"] = fetch(f"{API_URL}/recommend", {})[0] == 400
    status, text = fetch(f"{DASHBOARD_URL}/_stcore/health")
    checks["dashboard health"] = status == 200 and text.strip() == "ok"
    return checks


def main():
    checks = run_checks()
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"{sum(checks.values())} of {len(checks)} checks passed")
    if not all(checks.values()):
        sys.exit(1)

    results.update_results("nb03", "task5", {"docker": {
        "checks": len(checks), "passed": sum(checks.values()), "names": list(checks),
    }})
    for name, entry_id, evidence in [
        ("success_criteria", "SC-13", "docker-compose.yml; scripts/smoke_test.py"),
        ("requirements_checklist", "REQ-15", "docker/Dockerfile.api, docker/Dockerfile.dashboard"),
        ("requirements_checklist", "REQ-16", "docker-compose.yml"),
        ("requirements_checklist", "REQ-17", "docs/DEPLOYMENT.md"),
    ]:
        results.update_register(name, entry_id, status="Met", evidence=evidence)
    print("Recorded: results task5.docker and the registers")


if __name__ == "__main__":
    main()
