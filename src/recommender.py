"""Content-based job recommender.

Author: Srishti Sharma

Shared by NB03, the Flask API, the Streamlit app and the tests.
Jobs with the same processed title share one TF-IDF row, which keeps the index small.
"""

from dataclasses import dataclass

import nltk
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer

from src import categories, config, nlp

JOB_COLUMNS = [
    "job_id", "title", "link", "category", "country", "job_type",
    "hourly_low", "hourly_high", "budget", "published_date",
]
NLTK_RESOURCES = {"stopwords": "corpora/stopwords", "wordnet": "corpora/wordnet"}


def ensure_nltk_data():
    """Download the NLTK data only if it is missing (needed on a new machine or server)."""
    for name, location in NLTK_RESOURCES.items():
        try:
            nltk.data.find(location)
        except LookupError:
            try:
                nltk.data.find(f"{location}.zip")
            except LookupError:
                if not nltk.download(name, quiet=True):
                    raise RuntimeError(f"Could not download the NLTK resource '{name}'.")


def preprocess_query(text):
    """Apply to the user's text exactly the steps applied to job titles."""
    normalised = categories.normalise_title(pd.Series([text], dtype="string"))
    return nlp.preprocess_titles(normalised).iloc[0]


@dataclass
class JobIndex:
    jobs: pd.DataFrame  # one row per job
    vectorizer: TfidfVectorizer
    title_matrix: sparse.csr_matrix  # one row per distinct processed title
    title_codes: np.ndarray  # job row -> title_matrix row


def job_features(df, half_life_days=config.RECENCY_HALF_LIFE_DAYS):
    """Columns used to filter, score and display jobs."""
    jobs = df[JOB_COLUMNS].reset_index(drop=True).copy()
    hourly = jobs["job_type"].astype(str).eq("Hourly")

    # Highest stated pay, in the job's own unit (D-50); the two pay types are never mixed
    jobs["pay_value"] = jobs["budget"].where(~hourly, jobs["hourly_high"].fillna(jobs["hourly_low"]))
    jobs["pay_percentile"] = jobs.groupby(hourly)["pay_value"].rank(pct=True)

    age_days = (jobs["published_date"].max() - jobs["published_date"]).dt.total_seconds() / 86_400
    jobs["recency_score"] = np.power(0.5, age_days / half_life_days)
    return jobs


def build_job_index(df, min_df=config.RECOMMENDER_MIN_DF, max_df=0.5):
    """Fit TF-IDF on distinct processed titles and attach the job features."""
    ensure_nltk_data()
    processed = nlp.preprocess_titles(df["title_norm"])
    title_codes, unique_titles = pd.factorize(processed.astype(str))
    vectorizer = TfidfVectorizer(
        tokenizer=str.split, token_pattern=None, lowercase=False,
        ngram_range=(1, 2), min_df=min_df, max_df=max_df, sublinear_tf=True,
    )
    title_matrix = vectorizer.fit_transform(unique_titles).tocsr()
    jobs = job_features(df)
    jobs["title_row"] = title_codes  # used to remove repeated titles
    return JobIndex(jobs, vectorizer, title_matrix, title_codes)


def relevance_scores(index, text):
    """Cosine similarity (0 to 1) between the user's text and every job title."""
    query = index.vectorizer.transform([preprocess_query(text)])
    by_title = (index.title_matrix @ query.T).toarray().ravel()  # rows are L2-normalised
    return np.clip(by_title[index.title_codes], 0.0, 1.0)


# ---------------------------------------------------------------------------
# Part 2 (NB03 S3): user profile and preferences
# ---------------------------------------------------------------------------
JOB_TYPES = ("Hourly", "Fixed-price")
JOB_TYPE_ALIASES = {"hourly": "Hourly", "fixed": "Fixed-price", "fixed-price": "Fixed-price"}
COUNTRY_ALIASES = {
    "usa": "United States", "us": "United States",
    "uk": "United Kingdom", "uae": "United Arab Emirates",
}
MAX_SKILLS_LENGTH = 200


class PreferenceError(ValueError):
    """Invalid preferences. `errors` maps each field to a message for the user."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(f"{name}: {message}" for name, message in errors.items()))


@dataclass(frozen=True)
class UserPreferences:
    skills: str
    category: str | None = None
    country: str | None = None
    job_type: str | None = None
    min_pay: float | None = None
    top_n: int = config.RECOMMENDER_TOP_N


def _blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _match(value, options, aliases=None):
    """Case-insensitive match of a text value against the allowed options, or None."""
    if not isinstance(value, str):
        return None
    lookup = {option.lower(): option for option in options}
    lookup.update({alias: target for alias, target in (aliases or {}).items() if target in options})
    return lookup.get(value.strip().lower())


def known_terms(index, text):
    """Terms of the user's text that the job titles also use, with their TF-IDF weights."""
    vector = index.vectorizer.transform([preprocess_query(text)])
    terms = index.vectorizer.get_feature_names_out()[vector.indices]
    return pd.Series(vector.data, index=terms, name="weight").sort_values(ascending=False)


def available_countries(index):
    return sorted(index.jobs["country"].dropna().unique())


def build_preferences(index, raw):
    """Validate a dict of user input and return UserPreferences. All errors are reported together."""
    allowed = list(UserPreferences.__dataclass_fields__)
    errors = {name: "unknown field" for name in raw if name not in allowed}
    values = {name: raw.get(name) for name in allowed}

    skills = values["skills"]
    if not isinstance(skills, str) or not skills.strip():
        errors["skills"] = "enter at least one skill or keyword"
    elif len(skills) > MAX_SKILLS_LENGTH:
        errors["skills"] = f"use at most {MAX_SKILLS_LENGTH} characters"
    elif known_terms(index, skills).empty:
        errors["skills"] = "none of these words appear in job titles; try other words"
    else:
        values["skills"] = skills.strip()

    choices = {
        "category": (categories.CATEGORY_NAMES, None, "choose one of the listed categories"),
        "country": (available_countries(index), COUNTRY_ALIASES, "no jobs from this client country"),
        "job_type": (JOB_TYPES, JOB_TYPE_ALIASES, "choose Hourly or Fixed-price"),
    }
    for name, (options, aliases, message) in choices.items():
        if _blank(values[name]):
            values[name] = None
            continue
        values[name] = _match(values[name], options, aliases)
        if values[name] is None:
            errors[name] = message

    min_pay = values["min_pay"]
    if _blank(min_pay):
        values["min_pay"] = None
    elif (isinstance(min_pay, bool) or not isinstance(min_pay, (int, float))
          or not 0 < min_pay <= 1e12):
        errors["min_pay"] = "enter a number above zero"
    else:
        values["min_pay"] = float(min_pay)
        if values["job_type"] is None and "job_type" not in errors:
            errors["job_type"] = "choose a job type when you set a minimum pay"

    top_n = values["top_n"]
    if top_n is None:
        values["top_n"] = config.RECOMMENDER_TOP_N
    elif (isinstance(top_n, bool) or not isinstance(top_n, int)
          or not 1 <= top_n <= config.RECOMMENDER_MAX_TOP_N):
        errors["top_n"] = f"enter a whole number from 1 to {config.RECOMMENDER_MAX_TOP_N}"

    if errors:
        raise PreferenceError(errors)
    return UserPreferences(**values)


# ---------------------------------------------------------------------------
# Part 3 (NB03 S4): filtering, scoring, ranking and explanations
# ---------------------------------------------------------------------------
NEUTRAL_PAY_FIT = 0.5  # used when a job states no pay
RESULT_COLUMNS = [
    "rank", "score", "relevance", "pay_fit", "recency_score", "title", "category", "country",
    "job_type", "pay", "published_date", "explanation", "link", "job_id",
]


def filter_mask(index, prefs):
    """True for jobs that satisfy every filter the user set."""
    jobs = index.jobs
    mask = np.ones(len(jobs), dtype=bool)
    if prefs.category:
        mask &= jobs["category"].astype(str).eq(prefs.category).to_numpy()
    if prefs.country:
        mask &= jobs["country"].eq(prefs.country).fillna(False).to_numpy(dtype=bool)
    if prefs.job_type:
        mask &= jobs["job_type"].astype(str).eq(prefs.job_type).to_numpy()
    if prefs.min_pay is not None:  # needs a job type, so units are never mixed
        mask &= jobs["pay_value"].ge(prefs.min_pay).fillna(False).to_numpy(dtype=bool)
    return mask


def score_candidates(index, prefs, weights=None, min_relevance=config.RECOMMENDER_MIN_RELEVANCE):
    """Filtered jobs that are relevant enough, with their component and final scores."""
    weights = weights or config.RECOMMENDER_WEIGHTS
    relevance = relevance_scores(index, prefs.skills)
    keep = filter_mask(index, prefs) & (relevance >= min_relevance)

    candidates = index.jobs.loc[keep].copy()
    candidates["relevance"] = relevance[keep]
    candidates["pay_fit"] = candidates["pay_percentile"].fillna(NEUTRAL_PAY_FIT)
    candidates["score"] = (weights["relevance"] * candidates["relevance"]
                           + weights["pay_fit"] * candidates["pay_fit"]
                           + weights["recency"] * candidates["recency_score"])
    return candidates


def rank_jobs(candidates, top_n):
    """Best first, one job per processed title. Ties are broken the same way every time."""
    ordered = candidates.sort_values(
        ["score", "relevance", "published_date", "job_id"], ascending=[False, False, False, True])
    top = ordered.drop_duplicates("title_row").head(top_n).copy()
    top.insert(0, "rank", range(1, len(top) + 1))
    return top


def format_pay(job):
    """Offered pay as text, in the job's own unit."""
    if str(job["job_type"]) == "Fixed-price":
        return "not stated" if pd.isna(job["budget"]) else f"${job['budget']:,.0f} fixed budget"
    low, high = job["hourly_low"], job["hourly_high"]
    if pd.isna(low) and pd.isna(high):
        return "not stated"
    if pd.isna(low) or pd.isna(high) or low == high:
        return f"${(high if pd.isna(low) else low):,.2f} per hour"
    return f"${low:,.2f} to ${high:,.2f} per hour"


def matched_terms(index, prefs, title_row, limit=4):
    """The user's terms that also occur in this title, heaviest first."""
    query = index.vectorizer.transform([preprocess_query(prefs.skills)])
    shared = query.multiply(index.title_matrix[title_row]).tocsr()
    order = np.argsort(-shared.data)
    names = index.vectorizer.get_feature_names_out()
    return [str(names[i]) for i in shared.indices[order][:limit]]


def explain(index, prefs, job):
    """One sentence per reason, built only from facts about the job."""
    reasons = [f"Title matches: {', '.join(matched_terms(index, prefs, job['title_row']))}."]
    if prefs.category:
        reasons.append(f"In your category, {prefs.category}.")
    if prefs.country:
        reasons.append(f"Client is in {prefs.country}.")
    if prefs.min_pay is not None:
        reasons.append(f"Pay meets your minimum of ${prefs.min_pay:,.0f}.")
    elif pd.notna(job["pay_percentile"]):
        reasons.append(f"Pay percentile among {str(job['job_type']).lower()} jobs: {job['pay_percentile']:.0%}.")
    days = (index.jobs["published_date"].max() - job["published_date"]).days
    reasons.append("Posted within a day of the latest posting." if days < 1
                   else f"Posted {days} day{'s' if days > 1 else ''} before the latest posting.")
    return " ".join(reasons)


def recommend(index, prefs, weights=None, min_relevance=config.RECOMMENDER_MIN_RELEVANCE):
    """Top jobs for one user, with explanations. Returns an empty table if nothing qualifies."""
    top = rank_jobs(score_candidates(index, prefs, weights, min_relevance), prefs.top_n)
    if top.empty:
        return pd.DataFrame(columns=RESULT_COLUMNS)
    top["pay"] = top.apply(format_pay, axis=1)
    top["explanation"] = [explain(index, prefs, job) for _, job in top.iterrows()]
    return top[RESULT_COLUMNS].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Part 4 (NB03 S7): loading for the API and the app
# ---------------------------------------------------------------------------
def load_index(path=None):
    """Read the processed dataset and build the job index."""
    columns = [*JOB_COLUMNS, "title_norm"]
    return build_job_index(pd.read_parquet(path or config.PROCESSED_PARQUET, columns=columns))
