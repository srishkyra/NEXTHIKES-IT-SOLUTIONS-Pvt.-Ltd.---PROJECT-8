# Job Recommendation API

Author: Srishti Sharma

## Run

From the project root:

```bash
python -m api.app
```

Base URL: `http://127.0.0.1:8000`. Set `API_HOST` or `API_PORT` to change it.

The built-in Flask server is for local development only.

## GET /health

Checks that the service is up and the data is loaded.

| Field | Type | Meaning |
|---|---|---|
| `status` | text | `ok` |
| `jobs` | integer | Jobs in the index |
| `latest_posting` | ISO 8601 | Newest posting in the data |

```bash
curl http://127.0.0.1:8000/health
```

## GET /categories

Returns the values accepted by `/recommend`: `categories`, `job_types` and `countries`.

```bash
curl http://127.0.0.1:8000/categories
```

## POST /recommend

Send a JSON object with `Content-Type: application/json`.

| Field | Required | Type | Rule |
|---|---|---|---|
| `skills` | yes | text | 1 to 200 characters; at least one word must occur in job titles |
| `category` | no | text | A value from `/categories` |
| `country` | no | text | Client country; `US`, `USA`, `UK` and `UAE` also work |
| `job_type` | no | text | `Hourly` or `Fixed-price` |
| `min_pay` | no | number | Above zero; needs `job_type` |
| `top_n` | no | integer | 1 to 50, default 10 |

`min_pay` is in USD: per hour for hourly jobs, total budget for fixed-price jobs.

```bash
curl -X POST http://127.0.0.1:8000/recommend \
  -H "Content-Type: application/json" \
  -d '{"skills": "python data analysis", "job_type": "Hourly", "min_pay": 30, "top_n": 5}'
```

### Response

`count` is the number of results. `count: 0` with an empty list means nothing matched.

Each item in `results`:

| Field | Meaning |
|---|---|
| `rank` | 1 is the best match |
| `score` | Weighted total of the three scores below (0 to 1) |
| `relevance` | Similarity between your skills and the job title |
| `pay_fit` | Pay percentile within the job type; 0.5 when pay is not stated |
| `recency_score` | Halves every 7 days before the latest posting |
| `title`, `category`, `country`, `job_type` | Job details; `country` may be `null` |
| `pay` | Offered pay as text |
| `published_date` | ISO 8601, UTC |
| `explanation` | Why the job was suggested |
| `link`, `job_id` | Upwork link and ID |

## Errors

All errors use the same shape, with one message per field:

```json
{"errors": {"skills": "enter at least one skill or keyword"}}
```

| Status | When |
|---|---|
| 400 | Invalid input or a body that is not a JSON object |
| 404 | Unknown address |
| 405 | Wrong method |
| 413 | Body larger than 10,000 bytes |
| 500 | Unexpected server error |

## Limitations

- The data covers postings up to 24 March 2024, so links may have expired.
- Matching uses job titles only, because the data has no descriptions or skill lists.
- There is no authentication or rate limiting.
