"""Write README.md, taking every result from results.json and the registers.

Author: Srishti Sharma

Run from the project root:
    python -m scripts.make_readme
    python -m scripts.make_readme https://your-app.streamlit.app
Run it again whenever results change, so the README never goes out of date.
"""

import sys

from src import config, results

TEMPLATE = """# Job Market Analysis and Recommendation System

Author: Srishti Sharma

Analysis of Upwork job postings, with demand forecasts, a job recommender and a market dashboard.

**Live app:** {live_app}

## Data

- {rows:,} cleaned job postings, mostly from February and March 2024.
- Source columns: title, link, posting time, job type, pay and client country.
- The raw CSV is not in the repository. Place it at `data/raw/{raw_name}`.

## Results

{task_table}

### Recommender

{recommender}

### Monthly pipeline

{pipeline}

## Set up

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

To run the notebooks, also install `requirements-notebooks.txt`.

## Run

Notebooks, in this order:

{notebooks}

| Task | Command |
|---|---|
| API | `python -m api.app` |
| App | `streamlit run streamlit_app.py` |
| Containers | `docker compose up -d --build` |
| Tests | `ruff check . && pytest -q` |

- API details: [docs/API.md](docs/API.md)
- Containers and deployment: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

## Project structure

| Path | Contents |
|---|---|
| `notebooks/` | Analysis notebooks |
| `src/` | Cleaning, features, recommender, pipeline and results code |
| `api/` | Flask API |
| `streamlit_app.py` | Streamlit app |
| `scripts/` | Integration check, smoke test and file generators |
| `tests/` | pytest suite with invented sample data |
| `docker/`, `docker-compose.yml` | Container set-up |
| `data/` | Processed data and dashboard tables |
| `results/` | `results.json`, registers and figures |

## Limitations

{limitations}
"""


def task_table():
    matrix = results.load_register("traceability_matrix")
    lines = ["| Task | Objective | Status | Evidence |", "|---|---|---|---|"]
    for row in matrix.itertuples(index=False):
        cells = [str(value).replace("|", "/") for value in (row.task, row.objective, row.status, row.evidence)]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def recommender_summary(task5):
    evaluation = task5["evaluation"]
    precision = {row["approach"]: row["precision@10"] for row in evaluation["comparison"]}
    lines = [
        f"- Proxy precision@10 over {evaluation['queries']} test queries: {precision['Default weights']:.3f} "
        f"(shared-words baseline {precision['Shared words']:.3f}, random choice "
        f"{precision['Random choice (expected)']:.3f}).",
        f"- Manual precision@5: {evaluation['manual_precision_at_5']:.0%} of {evaluation['manual_rows']} "
        f"suggestions. {evaluation['review_method']}.",
        "- The proxy label is the job's title-based category, so treat these figures as indicative.",
    ]
    return "\n".join(lines)


def pipeline_summary(task6):
    months = ", ".join(row["month"] for row in task6["kpi_monthly"])
    return "\n".join([
        f"- Months loaded: {months}. Monthly delivery is simulated from one extract.",
        f"- Drift checks flagged: {task6['drift_flagged']} of {len(task6['drift'])}.",
    ])


def render(live_app):
    """Build the README text from the current results."""
    data = results.load_results()
    limitations = results.load_register("limitations")
    notebooks = sorted(path.name for path in (config.PROJECT_ROOT / "notebooks").glob("*.ipynb"))
    return TEMPLATE.format(
        live_app=live_app,
        rows=data["dataset"]["processed"]["rows"],
        raw_name=config.RAW_CSV_NAME,
        task_table=task_table(),
        recommender=recommender_summary(data["task5"]),
        pipeline=pipeline_summary(data["task6"]),
        notebooks="\n".join(f"{number}. `notebooks/{name}`" for number, name in enumerate(notebooks, 1)),
        limitations="\n".join(f"- {text}" for text in limitations["description"]),
    )


def main():
    text = render(sys.argv[1] if len(sys.argv) > 1 else "not deployed yet")
    notebooks = list((config.PROJECT_ROOT / "notebooks").glob("*.ipynb"))
    (config.PROJECT_ROOT / "README.md").write_text(text, encoding="utf-8")
    print(f"README.md written: {len(text.splitlines())} lines, {len(notebooks)} notebooks listed")


if __name__ == "__main__":
    main()
