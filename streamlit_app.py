"""Streamlit app: job recommendations and the market dashboard.

Author: Srishti Sharma

Run from the project root:  streamlit run streamlit_app.py
The app uses the same recommender module as the API, and the dashboard tables
written by the monthly pipeline (NB03 Section 6).
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from src import categories, config, palette, pipeline, recommender

ANY = "Any"
TABLE_NAMES = (*pipeline.DASHBOARD_TABLES, "drift_checks")


@st.cache_resource(show_spinner="Loading jobs...")
def get_index():
    return recommender.load_index()


@st.cache_data
def get_table(name, modified):
    """`modified` is part of the cache key, so a refreshed file is read again."""
    return pd.read_csv(config.APP_DATA_DIR / f"{name}.csv")


def load_tables():
    paths = {name: config.APP_DATA_DIR / f"{name}.csv" for name in TABLE_NAMES}
    if not all(path.exists() for path in paths.values()):
        return None
    return {name: get_table(name, path.stat().st_mtime) for name, path in paths.items()}


def recommendations_tab(index):
    with st.form("preferences"):
        skills = st.text_input("Skills or keywords", placeholder="python data analysis")
        left, right = st.columns(2)
        category = left.selectbox("Category", [ANY, *categories.CATEGORY_NAMES])
        country = right.selectbox("Client country", [ANY, *recommender.available_countries(index)])
        job_type = left.selectbox("Job type", [ANY, *recommender.JOB_TYPES])
        min_pay = right.number_input(
            "Minimum pay in USD (per hour, or fixed budget)", min_value=0.0, value=None, step=5.0)
        top_n = st.slider("Number of jobs", 1, config.RECOMMENDER_MAX_TOP_N, config.RECOMMENDER_TOP_N)
        submitted = st.form_submit_button("Recommend jobs", type="primary")

    if not submitted:
        st.info("Enter your skills and press Recommend jobs.")
        return
    raw = {
        "skills": skills,
        "category": None if category == ANY else category,
        "country": None if country == ANY else country,
        "job_type": None if job_type == ANY else job_type,
        "min_pay": min_pay,
        "top_n": top_n,
    }
    try:
        prefs = recommender.build_preferences(index, raw)
    except recommender.PreferenceError as error:
        for field, message in error.errors.items():
            st.error(f"{field.replace('_', ' ').capitalize()}: {message}")
        return

    results = recommender.recommend(index, prefs)
    if results.empty:
        st.warning("No jobs match. Try fewer filters or different words.")
        return
    st.caption(f"{len(results)} jobs, best first. The data ends in March 2024, so links may have expired.")
    columns = ["rank", "title", "pay", "category", "country", "score", "explanation", "link"]
    st.dataframe(
        results[columns], hide_index=True, width="stretch",
        column_config={
            "score": st.column_config.NumberColumn("score", format="%.2f"),
            "title": st.column_config.TextColumn("title", width="large"),
            "explanation": st.column_config.TextColumn("why", width="large"),
            "link": st.column_config.LinkColumn("link", display_text="Open"),
        },
    )
    st.download_button("Download as CSV", results.to_csv(index=False), "recommendations.csv", "text/csv")


def show_chart(figure):
    st.plotly_chart(figure, width="stretch", theme=None)


def kpi_row(monthly):
    previous, latest = monthly.iloc[-2], monthly.iloc[-1]
    cards = [
        ("Jobs per full day", "jobs_per_full_day", "{:,.0f}"),
        ("Hourly share (%)", "hourly_share_pct", "{:.1f}"),
        ("Median hourly midpoint ($)", "median_hourly_mid", "{:.2f}"),
        ("Median fixed budget ($)", "median_budget", "{:,.0f}"),
    ]
    for column, (label, name, pattern) in zip(st.columns(len(cards)), cards):
        change = latest[name] - previous[name]
        column.metric(label, pattern.format(latest[name]), f"{change:+,.1f} vs {previous['month']}",
                      delta_color="off")


def dashboard_tab():
    tables = load_tables()
    if tables is None:
        st.warning("Dashboard files are missing. Run NB03 Section 6 first.")
        return
    monthly = tables["kpi_monthly"].sort_values("month")
    latest_month, previous_month = monthly["month"].iloc[-1], monthly["month"].iloc[-2]
    st.subheader(f"Latest month: {latest_month}")
    kpi_row(monthly)
    st.caption("February and March 2024 are partial months, so compare daily rates, not totals.")

    weekly = tables["kpi_weekly"]
    weekly = weekly[weekly["full_days"] > 0]
    figure = px.line(weekly, x="week_start", y="jobs_per_full_day", markers=True,
                     hover_data=["full_days"], title="Jobs per full day by week",
                     labels={"week_start": "Week starting", "jobs_per_full_day": "Jobs per day"})
    figure.update_yaxes(rangemode="tozero")
    show_chart(figure)

    colours = palette.category_colours(categories.CATEGORY_ORDER, categories.OTHER)
    chosen = st.multiselect("Categories", list(categories.CATEGORY_ORDER),
                            default=list(categories.CATEGORY_ORDER)[:4])
    trend = tables["category_weekly"]
    trend = trend[trend["category"].isin(chosen)]
    if trend.empty:
        st.info("Choose at least one category.")
    else:
        show_chart(px.line(trend, x="week_start", y="share_pct", color="category", markers=True,
                           color_discrete_map=colours, title="Category share by week",
                           labels={"week_start": "Week starting", "share_pct": "Share (%)"}))

    by_category = tables["category_monthly"]
    shares = by_category.pivot(index="category", columns="month", values="share_pct")
    change = (shares[latest_month] - shares[previous_month]).sort_values().rename("points").reset_index()
    show_chart(px.bar(change, x="points", y="category", orientation="h",
                      title=f"Category share change, {previous_month} to {latest_month}",
                      labels={"points": "Percentage points", "category": ""}))

    st.subheader(f"Pay by category, {latest_month}")
    pay = by_category[by_category["month"] == latest_month]
    st.dataframe(pay[["category", "jobs", "median_hourly_mid", "median_budget"]],
                 hide_index=True, width="stretch")

    st.subheader(f"Top client countries, {latest_month}")
    countries = tables["country_monthly"]
    countries = countries[(countries["month"] == latest_month) & (countries["country"] != "Unknown")]
    show_chart(px.bar(countries.nlargest(10, "jobs").sort_values("share_pct"), x="share_pct", y="country",
                      orientation="h", labels={"share_pct": "Share (%)", "country": ""}))

    st.subheader("Drift checks")
    drift = tables["drift_checks"]
    flagged = drift[drift["flagged"]]
    st.write(f"{len(flagged)} of {len(drift)} checks flagged.")
    if not flagged.empty:
        st.dataframe(flagged, hide_index=True, width="stretch")
    with st.expander("All checks"):
        st.dataframe(drift, hide_index=True, width="stretch")


def main():
    st.set_page_config(page_title="Job Market Analysis", layout="wide")
    palette.apply_plotly_template()
    st.title("Job Market Analysis and Recommendation System")
    jobs_tab, market_tab = st.tabs(["Job recommendations", "Market dashboard"])
    with jobs_tab:
        recommendations_tab(get_index())
    with market_tab:
        dashboard_tab()


main()
