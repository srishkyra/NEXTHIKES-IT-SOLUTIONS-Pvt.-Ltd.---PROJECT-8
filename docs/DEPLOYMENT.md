# Build, Run and Deploy

Author: Srishti Sharma

## Before you start

- Docker Desktop is installed and running.
- `data/processed/jobs_clean.parquet` exists (NB01).
- `data/app/` holds the dashboard files (NB03 Section 6).

## Run with Docker Compose

From the project root:

```bash
docker compose up -d --build
docker compose ps
```

- API: http://127.0.0.1:8000/health
- Dashboard: http://127.0.0.1:8501

The containers read the data from your machine through read-only volumes. The data is not copied into the images.

To use other ports, copy `.env.example` to `.env` and edit it. The smoke test expects the default ports.

## Test, inspect and stop

```bash
python -m scripts.smoke_test
docker compose logs --tail 50
docker compose down
```

## Add a new month

Run the pipeline on your machine. The dashboard reads the new files on its next refresh.

```bash
python -c "from src import pipeline; print(pipeline.ingest_file('data/monthly/FILE.csv')); pipeline.refresh_dashboard()"
```

The recommender keeps using `jobs_clean.parquet`, so new months change the dashboard only.

## Deploy to Streamlit Community Cloud

1. Push the project to GitHub, including `data/processed/jobs_clean.parquet` and `data/app/*.csv`.
2. Sign in at https://share.streamlit.io with GitHub.
3. Create an app: choose the repository, branch `main`, main file `streamlit_app.py`.
4. Open **Advanced settings** and choose Python 3.12.
5. Deploy, then run the smoke checks below.

The API is not deployed there. The app imports the recommender directly.

## Smoke checks for the live app

- The page opens with both tabs.
- A search for `python data analysis` returns jobs.
- An empty search shows a validation message.
- The dashboard shows four KPIs, the charts and the drift checks.
