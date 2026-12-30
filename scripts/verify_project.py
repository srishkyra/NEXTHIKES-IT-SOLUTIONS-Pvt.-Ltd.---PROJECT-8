"""Final verification of the whole project (input to NB03 Section 9).

Author: Srishti Sharma

Run from the project root:  python -m scripts.verify_project
It writes results/verification.csv and, when the consistency checks pass, marks SC-15 as Met.
"""

import json
import subprocess

import pandas as pd

from scripts import make_readme
from src import config, results

ROOT = config.PROJECT_ROOT
REQUIRED_FILES = [
    "README.md", "requirements.txt", "requirements-dev.txt", "requirements-notebooks.txt",
    "ruff.toml", "pytest.ini", ".gitignore", ".dockerignore", "docker-compose.yml",
    "docker/Dockerfile.api", "docker/Dockerfile.dashboard", ".github/workflows/ci.yml",
    "api/app.py", "streamlit_app.py", ".streamlit/config.toml", "docs/API.md", "docs/DEPLOYMENT.md",
    "src/recommender.py", "src/pipeline.py", "results/results.json",
    "data/processed/jobs_clean.parquet", "data/app/kpi_monthly.csv", "data/app/drift_checks.csv",
]
FORBIDDEN_IN_GIT = ("data/raw/", "data/monthly/", "data/app/jobs.db", ".env", ".venv/")
MAX_FILE_MB = 50

checks = []


def check(area, name, passed, detail=""):
    checks.append({"area": area, "check": name, "passed": bool(passed), "detail": "" if passed else detail})


def check_files():
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).exists()]
    check("files", "required files exist", not missing, ", ".join(missing))


def check_notebooks():
    paths = sorted((ROOT / "notebooks").glob("*.ipynb"))
    check("notebooks", "exactly three notebooks", len(paths) == 3, f"found {[p.name for p in paths]}")
    for path in paths:
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        code = [c for c in cells if c["cell_type"] == "code" and "".join(c["source"]).strip()]
        outputs = [o for c in code for o in c.get("outputs", [])]
        counts = [c.get("execution_count") for c in code]
        in_order = all(n is not None for n in counts) and counts == sorted(counts)
        gates = sum("QA GATE PASSED" in "".join(c["source"]) for c in code)
        passed = sum("QA GATE PASSED" in "".join(o.get("text", "")) for o in outputs)
        unwritten = sum("To be written" in "".join(c["source"]) for c in cells if c["cell_type"] == "markdown")
        check(path.name, "all cells run, top to bottom", in_order, "restart the kernel and run all")
        check(path.name, "no errors", not any(o["output_type"] == "error" for o in outputs), "error output")
        check(path.name, "no warnings", not any(o.get("name") == "stderr" for o in outputs), "stderr output")
        check(path.name, "every QA gate passed", gates == passed, f"{passed} of {gates} passed")
        check(path.name, "no unwritten observations", unwritten == 0, f"{unwritten} placeholder(s)")


def check_consistency():
    data = results.load_results()
    expected_hash = data["dataset"]["processed"]["content_hash"]
    frame = pd.read_parquet(config.PROCESSED_PARQUET)
    check("consistency", "processed data matches its recorded hash",
          results.content_hash(frame) == expected_hash, "jobs_clean.parquet has changed")
    for notebook in ("nb02", "nb03"):
        used = data["metadata"].get(notebook, {}).get("input_content_hash")
        check("consistency", f"{notebook} used the same data", used == expected_hash, "hash differs")

    dashboard = pd.read_csv(config.APP_DATA_DIR / "kpi_monthly.csv")
    recorded = pd.DataFrame(data["task6"]["kpi_monthly"])
    try:
        pd.testing.assert_frame_equal(dashboard, recorded, check_dtype=False, rtol=1e-9)
        same = True
    except AssertionError:
        same = False
    check("consistency", "dashboard KPIs match results.json", same, "re-run NB03 Section 6")
    drift = pd.read_csv(config.APP_DATA_DIR / "drift_checks.csv")
    check("consistency", "dashboard drift flags match results.json",
          int(drift["flagged"].sum()) == data["task6"]["drift_flagged"], "re-run NB03 Section 6")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    live = next(line for line in readme.splitlines() if line.startswith("**Live app:**"))
    current = make_readme.render(live.removeprefix("**Live app:**").strip())
    check("consistency", "README matches results.json", readme == current,
          "run: python -m scripts.make_readme")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def check_git():
    try:
        tracked = [name for name in git("ls-files", "-z").split("\0") if name]
        changes = git("status", "--porcelain").splitlines()
    except (OSError, subprocess.CalledProcessError):
        check("git", "repository found", False, "run git init (NB03 Section 8)")
        return
    bad = [name for name in tracked
           if any(name == item or (item.endswith("/") and name.startswith(item)) for item in FORBIDDEN_IN_GIT)]
    large = [name for name in tracked
             if (ROOT / name).is_file() and (ROOT / name).stat().st_size > MAX_FILE_MB * 1e6]
    untracked = [name for name in REQUIRED_FILES if name not in tracked]
    check("git", "no raw, secret or local files committed", not bad, ", ".join(bad[:5]))
    check("git", f"no file above {MAX_FILE_MB} MB", not large, ", ".join(large))
    check("git", "required files committed", not untracked, ", ".join(untracked))
    check("git", "nothing left to commit", not changes, f"{len(changes)} change(s)")


def open_items():
    items = []
    for name in ("success_criteria", "requirements_checklist"):
        register = results.load_register(name)
        for row in register[register["status"] != "Met"].itertuples(index=False):
            items.append(f"{row.id} [{row.status}] {row.description}")
    return items


def main():
    for step in (check_files, check_notebooks, check_consistency, check_git):
        try:
            step()
        except (OSError, KeyError, ValueError, StopIteration) as error:
            check("script", step.__name__, False, f"{type(error).__name__}: {error}")

    consistency = [row["passed"] for row in checks if row["area"] == "consistency"]
    if consistency and all(consistency):
        results.update_register("success_criteria", "SC-15", status="Met",
                                evidence="scripts/verify_project.py consistency checks")
    pd.DataFrame(checks).to_csv(config.RESULTS_DIR / "verification.csv", index=False)

    failed = [row for row in checks if not row["passed"]]
    print(f"{len(checks) - len(failed)} of {len(checks)} checks passed\n")
    for row in failed:
        print(f"FAIL  {row['area']}: {row['check']} ({row['detail']})")
    print("\nRegister entries not yet Met:")
    print("\n".join(f"- {item}" for item in open_items()) or "- none")


if __name__ == "__main__":
    main()
