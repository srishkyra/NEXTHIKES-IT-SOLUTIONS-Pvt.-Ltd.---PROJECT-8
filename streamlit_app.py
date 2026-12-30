"""Streamlit app: project overview, job recommendations and the market dashboard.

Author: Srishti Sharma

Run from the project root:  streamlit run streamlit_app.py
The app uses the same recommender module as the API, and the dashboard tables
written by the monthly pipeline (NB03 Section 6).
"""

import re

import pandas as pd
import plotly.express as px
import streamlit as st

from src import categories, config, palette, pipeline, recommender

ANY = "Any"
TABLE_NAMES = (*pipeline.DASHBOARD_TABLES, "drift_checks")
CARD = "#FFFCF5"
EXAMPLES = {
    "Data analyst": "python data analysis dashboard",
    "Video editor": "youtube video editing",
    "Designer": "logo and brand identity design",
    "Web developer": "wordpress website developer",
    "Assistant": "virtual assistant email calendar",
}
KPI_COLOURS = (palette.DEEP_NAVY, palette.BURGUNDY, palette.FOREST_GREEN, palette.STEEL_BLUE)


def stripes(angle):
    """One direction of the tartan weave."""
    return (
        f"repeating-linear-gradient({angle}deg, transparent 0 22px, {palette.BURGUNDY}cc 22px 40px, "
        f"transparent 40px 52px, {palette.ANTIQUE_GOLD}cc 52px 55px, transparent 55px 67px, "
        f"{palette.FOREST_GREEN}cc 67px 85px, transparent 85px 96px)"
    )


def style():
    """Tartan visual identity. Only fixed text goes into this HTML, never job data."""
    kpis = "".join(
        f".st-key-kpi{i} {{background:{colour}; border-bottom:6px solid {palette.ANTIQUE_GOLD}; "
        f"border-radius:14px; padding:1rem 1.2rem;}}\n"
        for i, colour in enumerate(KPI_COLOURS)
    )
    st.markdown(f"""<style>
.block-container {{padding-top: 3.5rem; max-width: 1250px;}}
.hero {{background: {stripes(0)}, {stripes(90)}, {palette.DEEP_NAVY}; border-radius:18px; padding:1.6rem;
        border:3px solid {palette.ANTIQUE_GOLD};}}
.hero-text {{background:{palette.DEEP_NAVY}; border:1px solid {palette.ANTIQUE_GOLD}; border-radius:12px;
             padding:1.1rem 1.5rem; display:inline-block;}}
.hero-title {{color:{palette.SOFT_IVORY}; font-size:2rem; font-weight:700; line-height:1.25;}}
.hero-sub {{color:{palette.CHAMPAGNE}; font-size:1rem;}}
[data-testid="stTabs"] button p {{font-size:1.05rem; font-weight:600;}}
[class*="st-key-card"], [class*="st-key-job"], .st-key-filters {{background:{CARD}; border-radius:14px;}}
[class*="st-key-job"] {{border-left:7px solid {palette.BURGUNDY};}}
.st-key-filters {{border-top:7px solid {palette.FOREST_GREEN};}}
[class*="st-key-kpi"] [data-testid="stMetric"] * {{color:{palette.SOFT_IVORY} !important;}}
[class*="st-key-kpi"] [data-testid="stMetricDelta"] {{background:transparent;}}
{kpis}</style>""", unsafe_allow_html=True)
    st.markdown(
        '<div class="hero"><div class="hero-text">'
        '<div class="hero-title">Job Market Analysis and Recommendation System</div>'
        '<div class="hero-sub">Upwork job postings · recommendations · market trends</div>'
        "</div></div>",
        unsafe_allow_html=True,
    )


def plain(text):
    """Show job text as written: stops $, * and similar being read as formatting."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|>$~<:])", r"\\\1", str(text))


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


def overview_tab(index):
    st.subheader("Find work that fits your skills")
    st.write("This project studies Upwork job postings, suggests jobs for a set of skills and tracks the market.")
    facts = (
        ("Job postings", f"{len(index.jobs):,}"),
        ("Categories", f"{len(categories.CATEGORY_NAMES)}"),
        ("Client countries", f"{len(recommender.available_countries(index))}"),
        ("Latest posting", f"{index.jobs['published_date'].max():%d %b %Y}"),
    )
    for number, (column, (label, value)) in enumerate(zip(st.columns(len(facts)), facts)):
        with column.container(border=True, key=f"card_fact{number}"):
            st.caption(label)
            st.subheader(value)
    steps = (
        (":material/search: Search", "Open **Job recommendations**, enter your skills and add filters."),
        (":material/work: Compare", "Each job shows its pay, the reason it matched and a link."),
        (":material/monitoring: Track", "Open **Market dashboard** for demand, pay and country trends."),
    )
    for number, (column, (title, text)) in enumerate(zip(st.columns(len(steps)), steps)):
        with column.container(border=True, key=f"card_step{number}"):
            st.markdown(f"#### {title}")
            st.write(text)
    st.caption("Matching uses job titles only. The data ends in March 2024, so job links may have expired.")


def use_example(skills):
    st.session_state["skills"] = skills
    st.session_state["query"] = {"skills": skills, "top_n": st.session_state.get("top_n", config.RECOMMENDER_TOP_N)}


def filter_panel(index):
    """Filters on the left. The last search is kept, so results stay on screen."""
    with st.form("preferences", border=False):
        skills = st.text_input("Skills or keywords", key="skills", placeholder="python data analysis")
        category = st.selectbox("Category", [ANY, *categories.CATEGORY_NAMES])
        country = st.selectbox("Client country", [ANY, *recommender.available_countries(index)])
        job_type = st.selectbox("Job type", [ANY, *recommender.JOB_TYPES])
        min_pay = st.number_input("Minimum pay in USD", min_value=0.0, value=None, step=5.0,
                                  help="Per hour for hourly jobs, or the budget for fixed-price jobs.")
        top_n = st.slider("Number of jobs", 1, config.RECOMMENDER_MAX_TOP_N, config.RECOMMENDER_TOP_N, key="top_n")
        submitted = st.form_submit_button("Recommend jobs", type="primary", width="stretch")
    if submitted:
        st.session_state["query"] = {
            "skills": skills,
            "category": None if category == ANY else category,
            "country": None if country == ANY else country,
            "job_type": None if job_type == ANY else job_type,
            "min_pay": min_pay,
            "top_n": top_n,
        }


def job_card(job):
    with st.container(border=True, key=f"job{job['rank']}"):
        text, action = st.columns([4, 1], vertical_alignment="center")
        text.markdown(f"#### {job['rank']}. {plain(job['title'])}")
        text.markdown(
            f":green-badge[{plain(job['pay'])}] :blue-badge[{plain(job['category'])}] "
            f":orange-badge[{plain('Country not stated' if pd.isna(job['country']) else job['country'])}] "
            f":gray-badge[{plain(job['job_type'])}]"
        )
        text.caption(plain(job["explanation"]))
        action.markdown(f"**Match score {job['score']:.2f}**")
        action.link_button("Open job", job["link"], width="stretch")


def results_panel(index):
    query = st.session_state.get("query")
    if query is None:
        st.info("Enter your skills and press Recommend jobs, or try an example above.")
        return
    try:
        prefs = recommender.build_preferences(index, query)
    except recommender.PreferenceError as error:
        for field, message in error.errors.items():
            st.error(f"{field.replace('_', ' ').capitalize()}: {message}")
        return

    results = recommender.recommend(index, prefs)
    if results.empty:
        st.warning("No jobs match. Try fewer filters or different words.")
        return
    count, download = st.columns([3, 1], vertical_alignment="center")
    count.markdown(f"**{len(results)} jobs, best first**")
    download.download_button("Download CSV", results.to_csv(index=False), "recommendations.csv", "text/csv",
                             on_click="ignore", width="stretch")
    for job in results.to_dict("records"):
        job_card(job)


def recommendations_tab(index):
    st.caption("Try an example")
    for column, (label, skills) in zip(st.columns(len(EXAMPLES)), EXAMPLES.items()):
        column.button(label, on_click=use_example, args=(skills,), width="stretch", key=f"example_{label}")
    left, right = st.columns([1, 2.6], gap="medium")
    with left.container(border=True, key="filters"):
        filter_panel(index)
    with right:
        results_panel(index)


def show_chart(column, key, figure):
    figure.update_layout(paper_bgcolor=CARD, plot_bgcolor=CARD, legend_bgcolor=CARD, height=380,
                         margin=dict(l=10, r=10, t=50, b=10))
    figure.update_xaxes(automargin=True)
    figure.update_yaxes(automargin=True)
    with column.container(border=True, key=f"card_{key}"):
        st.plotly_chart(figure, width="stretch", theme=None)


def kpi_row(monthly):
    previous, latest = monthly.iloc[-2], monthly.iloc[-1]
    cards = [
        ("Jobs per full day", "jobs_per_full_day", "{:,.0f}"),
        ("Hourly share (%)", "hourly_share_pct", "{:.1f}"),
        ("Median hourly midpoint ($)", "median_hourly_mid", "{:.2f}"),
        ("Median fixed budget ($)", "median_budget", "{:,.0f}"),
    ]
    for number, (column, (label, name, pattern)) in enumerate(zip(st.columns(len(cards)), cards)):
        change = latest[name] - previous[name]
        with column.container(key=f"kpi{number}"):
            st.metric(label, pattern.format(latest[name]), f"{change:+,.1f} vs {previous['month']}",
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

    by_category = tables["category_monthly"]
    latest = by_category[by_category["month"] == latest_month]

    left, right = st.columns([2, 1])
    weekly = tables["kpi_weekly"]
    weekly = weekly[weekly["full_days"] > 0]
    figure = px.area(weekly, x="week_start", y="jobs_per_full_day", markers=True,
                     hover_data=["full_days"], title="Jobs per full day by week",
                     color_discrete_sequence=[palette.FOREST_GREEN],
                     labels={"week_start": "Week starting", "jobs_per_full_day": "Jobs per day"})
    show_chart(left, "daily", figure)
    hourly = monthly["hourly_share_pct"].iloc[-1]
    types = pd.DataFrame({"type": ["Hourly", "Fixed-price"], "share": [hourly, 100 - hourly]})
    figure = px.pie(types, names="type", values="share", hole=0.6, title=f"Job types, {latest_month}",
                    color="type", color_discrete_map={"Hourly": palette.DEEP_NAVY, "Fixed-price": palette.BURGUNDY})
    show_chart(right, "types", figure)

    left, right = st.columns(2)
    figure = px.bar(latest.sort_values("share_pct"), x="share_pct", y="category", orientation="h",
                    title=f"Demand by category, {latest_month}", color_discrete_sequence=[palette.DEEP_NAVY],
                    labels={"share_pct": "Share (%)", "category": ""})
    show_chart(left, "demand", figure)
    shares = by_category.pivot(index="category", columns="month", values="share_pct")
    change = (shares[latest_month] - shares[previous_month]).sort_values().rename("points").reset_index()
    change["direction"] = change["points"].map(lambda value: "Up" if value >= 0 else "Down")
    figure = px.bar(change, x="points", y="category", orientation="h", color="direction",
                    color_discrete_map={"Up": palette.FOREST_GREEN, "Down": palette.BURGUNDY},
                    category_orders={"category": change["category"].tolist()[::-1]},
                    title=f"Share change since {previous_month}",
                    labels={"points": "Percentage points", "category": "", "direction": ""})
    show_chart(right, "change", figure)

    left, right = st.columns(2)
    figure = px.bar(latest.sort_values("median_hourly_mid"), x="median_hourly_mid", y="category", orientation="h",
                    title="Median hourly midpoint by category", color_discrete_sequence=[palette.STEEL_BLUE],
                    labels={"median_hourly_mid": "USD per hour", "category": ""})
    show_chart(left, "hourly", figure)
    figure = px.bar(latest.sort_values("median_budget"), x="median_budget", y="category", orientation="h",
                    title="Median fixed budget by category", color_discrete_sequence=[palette.BERRY_PINK],
                    labels={"median_budget": "USD per job", "category": ""})
    show_chart(right, "budget", figure)

    colours = palette.category_colours(categories.CATEGORY_ORDER, categories.OTHER)
    chosen = st.multiselect("Categories to compare", list(categories.CATEGORY_ORDER),
                            default=list(categories.CATEGORY_ORDER)[:4])
    left, right = st.columns(2)
    trend = tables["category_weekly"]
    trend = trend[trend["category"].isin(chosen)]
    if trend.empty:
        left.info("Choose at least one category.")
    else:
        figure = px.line(trend, x="week_start", y="share_pct", color="category", markers=True,
                         color_discrete_map=colours, title="Category share by week",
                         labels={"week_start": "Week starting", "share_pct": "Share (%)", "category": ""})
        figure.update_layout(legend=dict(orientation="h", y=-0.3))
        show_chart(left, "trend", figure)
    countries = tables["country_monthly"]
    countries = countries[(countries["month"] == latest_month) & (countries["country"] != "Unknown")]
    figure = px.bar(countries.nlargest(10, "jobs").sort_values("share_pct"), x="share_pct", y="country",
                    orientation="h", title=f"Top 10 client countries, {latest_month}",
                    color_discrete_sequence=[palette.ANTIQUE_GOLD],
                    labels={"share_pct": "Share (%)", "country": ""})
    show_chart(right, "countries", figure)

    st.subheader("Drift checks")
    drift = tables["drift_checks"]
    flagged = drift[drift["flagged"]]
    st.write(f"{len(flagged)} of {len(drift)} checks flagged.")
    if not flagged.empty:
        st.dataframe(flagged, hide_index=True, width="stretch")
    with st.expander("All checks"):
        st.dataframe(drift, hide_index=True, width="stretch")


def main():
    st.set_page_config(page_title="Job Market Analysis", page_icon=":material/work:", layout="wide")
    palette.apply_plotly_template()
    style()
    overview, jobs_tab, market_tab = st.tabs(["Overview", "Job recommendations", "Market dashboard"])
    index = get_index()
    with overview:
        overview_tab(index)
    with jobs_tab:
        recommendations_tab(index)
    with market_tab:
        dashboard_tab()


main()
