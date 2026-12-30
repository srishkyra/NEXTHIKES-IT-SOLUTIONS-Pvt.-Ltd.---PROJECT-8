# Job Market Analysis and Recommendation System

Author: Srishti Sharma

Analysis of Upwork job postings, with demand forecasts, a job recommender and a market dashboard.

**Live app:** https://nexthikes-job-market-analysis.streamlit.app/

## Data

- 244,310 cleaned job postings, mostly from February and March 2024.
- Source columns: title, link, posting time, job type, pay and client country.
- The raw CSV is not in the repository. Place it at `data/raw/all_upwork_jobs_2024-02-07-2024-03-24.csv`.

## Results

| Task | Objective | Status | Evidence |
|---|---|---|---|
| Task 1 | Correlation between job title keywords and offered pay | Met | NB02 S3: 962 keyword tests with effect sizes, intervals and Holm correction; Hourly: best test R² 0.243; Fixed-price: best test R² 0.155 |
| Task 2 | Emerging job categories from posting frequency | Met | NB02 S4: 10 categories and 79 title clusters ranked by share growth with trend tests; emerging: 0 categories, 1 clusters |
| Task 3 | Predict high-demand job roles | Met | NB02 S5: 7 methods, rolling-origin MAE, RMSE and MAPE; selected Random forest, 14.4% margin over best baseline (Seasonal naive) at 7 days |
| Task 4 | Compare average hourly rates across countries | Met | NB02 S6: interactive choropleth and intervals for 79 countries with at least 50 hourly postings |
| Task 5 | Personalised job recommendation engine | Met | NB03 S1-S5; api/app.py, streamlit_app.py, docs/API.md |
| Task 6 | Track market dynamics over months | Met | NB03 S6; dashboard tab in streamlit_app.py |
| Task 7 | Remote work trends | Met | NB02 S7: 7 indicators with trend tests; 6 forecast 14 days ahead with Exponential smoothing; limitations L-04 and L-15 |
| Task 8 | Predict future job market trends | Met | NB02 S8: conservative, base and optimistic scenarios with ranges for total, 10 categories and 5 technology themes over 8 weeks |

### Recommender

- Proxy precision@10 over 20 test queries: 0.945 (shared-words baseline 0.880, random choice 0.089).
- Manual precision@5: 84% of 25 suggestions. Reviewed with AI assistance (Claude), based on job titles and categories.
- The proxy label is the job's title-based category, so treat these figures as indicative.

### Monthly pipeline

- Months loaded: 2024-02, 2024-03. Monthly delivery is simulated from one extract.
- Drift checks flagged: 1 of 25.

## Set up

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

To run the notebooks, also install `requirements-notebooks.txt`.

## Run

Notebooks, in this order:

1. `notebooks/NextHikes Solutions - Notebook 1.ipynb`
2. `notebooks/NextHikes Solutions - Notebook 2.ipynb`
3. `notebooks/NextHikes Solutions - Notebook 3.ipynb`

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

- Short time span: about five full weeks in the trend window, so only weekly seasonality can be studied and forecast horizons are limited to 1–2 weeks.
- February and March are both partial months; monthly comparisons are labels only.
- No description, skills or experience-level columns; NLP and recommendations rely on titles only.
- No remote or on-site field; Task 7 uses title keywords as a proxy and cannot measure office-versus-remote.
- A large share of hourly jobs has no rate; pay analysis uses a subset that may not represent all hourly jobs.
- Single platform (Upwork) and offered pay only; results describe the freelance market, not the wider labour market or pay actually received.
- No user interaction data; recommender evaluation uses proxy relevance only, with no Recall@K or NDCG@K.
- There is no client identifier, so reposts of the same job by the same client cannot be told apart from similar jobs by different clients.
- Placeholder and commission-based pay values cannot be reliably separated from genuine high offers; winsorisation limits their influence but does not remove them.
- Country, category and weekday together explain only 10.7% of the variation in log hourly pay; most variation comes from job details not in the data (skills, seniority, scope).
- Short collection gaps inside the trend window (17 Feb, 18 Feb, 20 Feb) slightly undercount those days; 13 Feb (from 08:00 UTC), 15 Feb (from 18:00 UTC) and 24 Mar (to 14:00 UTC) are partial days.
- Title preprocessing is designed for English; non-English titles may be grouped by language or left unclustered.
- Five full weeks cannot separate lasting emergence from short-term movement; growth results describe this window only.
- Forecasts rest on 37 days; the 14-day test has only 3 origins, the model is selected on the same test windows, and the 80% ranges are approximate.
- Title wording shows what clients chose to mention, not the actual working arrangement; a title without remote wording is not evidence of on-site work.
- Scenarios beyond 14 days are assumption-based, cannot be validated with this data and have no probability attached; yearly seasonality and external events are not covered.
- The data does not show whether a job is still open, and postings date from February and March 2024 or earlier, so recommendations demonstrate the method and are not live vacancies.
- Matching is by words, not meaning: a job that describes the same work with different words may be missed.
- Recommender evaluation is a proxy: categories are derived from title words, the same queries choose and report the weights, and there is no real user feedback.
- Monthly updates are simulated by splitting one extract into February and March, so only one month-to-month comparison is possible.
