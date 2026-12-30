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
TABS = ["Overview", "Job recommendations", "Market dashboard"]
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
    """One direction of the tartan weave, kept soft."""
    return (
        f"repeating-linear-gradient({angle}deg, transparent 0 26px, {palette.BURGUNDY}80 26px 40px, "
        f"transparent 40px 54px, {palette.ANTIQUE_GOLD}80 54px 56px, transparent 56px 70px, "
        f"{palette.FOREST_GREEN}99 70px 84px, transparent 84px 96px)"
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
.hero {{background: {stripes(0)}, {stripes(90)}, {palette.DEEP_NAVY}; border-radius:14px; padding:.6rem;
        border:2px solid {palette.ANTIQUE_GOLD};}}
.hero-text {{background:{palette.DEEP_NAVY}; border:1px solid {palette.ANTIQUE_GOLD}; border-radius:10px;
             padding:.5rem 1.1rem; display:inline-block;}}
.hero-title {{color:{palette.SOFT_IVORY}; font-size:1.45rem; font-weight:700; line-height:1.3;}}
.hero-sub {{color:{palette.CHAMPAGNE}; font-size:.9rem;}}
[data-testid="stTab"] p {{font-size:1.1rem; font-weight:600;}}
[class*="st-key-card"], [class*="st-key-job"], .st-key-filters {{background:{CARD}; border-radius:14px;}}
[class*="st-key-job"] {{border-left:7px solid {palette.BURGUNDY};}}
.st-key-filters {{border-top:7px solid {palette.FOREST_GREEN};}}
[class*="st-key-kpi"] [data-testid="stMetric"] * {{color:{palette.SOFT_IVORY} !important;}}
[class*="st-key-kpi"] [data-testid="stMetricDelta"] {{background:transparent;}}
[data-testid="stProgressBarTrack"] {{background:{palette.CHAMPAGNE}; height:.6rem;}}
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


def open_tab(name):
    st.session_state["main_tab"] = name


def demand_chart(by_category, month):
    latest = by_category[by_category["month"] == month]
    return px.bar(latest.sort_values("share_pct"), x="share_pct", y="category", orientation="h",
                  title=f"Demand by category, {month}", color_discrete_sequence=[palette.DEEP_NAVY],
                  labels={"share_pct": "Share (%)", "category": ""})


def overview_tab(index, tables):
    st.subheader("Find work that fits your skills")
    st.write("This project studies Upwork job postings, suggests jobs for a set of skills and tracks the market.")
    facts = (
        ("Job postings", f"{len(index.jobs):,}"),
        ("Categories", f"{len(categories.CATEGORY_NAMES)} + Other"),
        ("Client countries", f"{len(recommender.available_countries(index))}"),
        ("Latest posting", f"{index.jobs['published_date'].max():%d %b %Y}"),
    )
    for number, (column, (label, value)) in enumerate(zip(st.columns(len(facts)), facts)):
        with column.container(border=True, key=f"card_fact{number}"):
            st.caption(label)
            st.subheader(value)
    left, right = st.columns([1.7, 1], gap="medium")
    if tables is not None:
        by_category = tables["category_monthly"]
        show_chart(left, "overview", demand_chart(by_category, by_category["month"].max()))
    with right.container(border=True, key="card_start"):
        st.markdown("#### :material/search: Find jobs")
        st.write("Enter your skills and add filters. Each job shows its pay, why it matched and a link.")
        st.button("Start searching", type="primary", width="stretch", on_click=open_tab, args=(TABS[1],))
    with right.container(border=True, key="card_trends"):
        st.markdown("#### :material/monitoring: See the market")
        st.write("Check demand, pay, country and monthly trends.")
        st.button("Open the dashboard", width="stretch", on_click=open_tab, args=(TABS[2],))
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
    pay = "Pay not stated" if job["pay"] == "not stated" else job["pay"]
    country = "Country not stated" if pd.isna(job["country"]) else job["country"]
    with st.container(border=True, key=f"job{job['rank']}"):
        text, action = st.columns([3.6, 1], vertical_alignment="center")
        text.markdown(f"#### {job['rank']}. {plain(job['title'])}")
        text.markdown(
            f":green-badge[{plain(pay)}] :blue-badge[{plain(job['category'])}] "
            f":orange-badge[{plain(country)}] :gray-badge[{plain(job['job_type'])}]"
        )
        text.caption(plain(job["explanation"]))
        action.progress(min(max(float(job["score"]), 0.0), 1.0), text=f"Match score {job['score']:.2f}")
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
    with st.container(horizontal=True):
        for label, skills in EXAMPLES.items():
            st.button(label, on_click=use_example, args=(skills,), width="stretch", key=f"example_{label}")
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
        st.plotly_chart(figure, width="stretch", theme=None, key=f"chart_{key}")


def kpi_row(monthly):
    previous, latest = monthly.iloc[-2], monthly.iloc[-1]
    cards = [
        ("Jobs per full day", "jobs_per_full_day", "{:,.0f}", "{:+,.0f}"),
        ("Hourly share (%)", "hourly_share_pct", "{:.1f}", "{:+,.1f}"),
        ("Median hourly midpoint ($)", "median_hourly_mid", "{:.2f}", "{:+,.2f}"),
        ("Median fixed budget ($)", "median_budget", "{:,.0f}", "{:+,.0f}"),
    ]
    for number, (column, (label, name, pattern, step)) in enumerate(zip(st.columns(len(cards)), cards)):
        change = latest[name] - previous[name]
        same = abs(change) < 0.05
        delta = f"No change vs {previous['month']}" if same else f"{step.format(change)} vs {previous['month']}"
        with column.container(key=f"kpi{number}"):
            st.metric(label, pattern.format(latest[name]), delta, delta_color="off",
                      delta_arrow="off" if same else "auto")


def takeaways(monthly, by_category):
    """Plain sentences worked out from the tables, so they stay true after a refresh."""
    previous, latest = monthly.iloc[-2], monthly.iloc[-1]
    now = by_category[by_category["month"] == latest["month"]].set_index("category")
    before = by_category[by_category["month"] == previous["month"]].set_index("category")
    change = (now["share_pct"] - before["share_pct"]).dropna()
    daily = latest["jobs_per_full_day"] - previous["jobs_per_full_day"]
    direction = "rose" if daily > 0 else "fell" if daily < 0 else "did not change"
    size = f" by {abs(daily):,.0f}" if daily else ""
    lines = [
        f"Jobs per full day {direction}{size} compared with {previous['month']}.",
        f"**{now['share_pct'].idxmax()}** has the largest share of jobs ({now['share_pct'].max():.1f}%).",
        f"**{now['median_hourly_mid'].idxmax()}** has the highest median hourly midpoint "
        f"(\\${now['median_hourly_mid'].max():.2f}).",
    ]
    if change.max() > 0:
        lines.append(f"Biggest rise in share: **{change.idxmax()}** (+{change.max():.1f} points).")
    if change.min() < 0:
        lines.append(f"Biggest fall in share: **{change.idxmin()}** ({change.min():.1f} points).")
    return lines


def demand_section(tables, latest_month, previous_month):
    by_category = tables["category_monthly"]
    left, right = st.columns(2)
    show_chart(left, "demand", demand_chart(by_category, latest_month))
    shares = by_category.pivot(index="category", columns="month", values="share_pct")
    change = (shares[latest_month] - shares[previous_month]).sort_values().rename("points").reset_index()
    change["direction"] = change["points"].map(lambda value: "Up" if value >= 0 else "Down")
    figure = px.bar(change, x="points", y="category", orientation="h", color="direction",
                    color_discrete_map={"Up": palette.FOREST_GREEN, "Down": palette.BURGUNDY},
                    category_orders={"category": change["category"].tolist()[::-1]},
                    title=f"Share change since {previous_month}",
                    labels={"points": "Percentage points", "category": "", "direction": ""})
    show_chart(right, "change", figure)

    weekly = tables["kpi_weekly"]
    weekly = weekly[weekly["full_days"] > 0]
    figure = px.area(weekly, x="week_start", y="jobs_per_full_day", markers=True,
                     hover_data=["full_days"], title="Jobs per full day by week",
                     color_discrete_sequence=[palette.FOREST_GREEN],
                     labels={"week_start": "Week starting", "jobs_per_full_day": "Jobs per day"})
    show_chart(st, "daily", figure)

    colours = palette.category_colours(categories.CATEGORY_ORDER, categories.OTHER)
    # A brighter green, so it is easy to tell apart from the navy line.
    colours = {name: "#4F9A5E" if value == palette.FOREST_GREEN else value for name, value in colours.items()}
    chosen = st.multiselect("Categories to compare", list(categories.CATEGORY_ORDER),
                            default=list(categories.CATEGORY_ORDER)[:4])
    trend = tables["category_weekly"]
    trend = trend[trend["category"].isin(chosen)]
    if trend.empty:
        st.info("Choose at least one category.")
        return
    figure = px.line(trend, x="week_start", y="share_pct", color="category", markers=True,
                     color_discrete_map=colours, title="Category share by week",
                     labels={"week_start": "Week starting", "share_pct": "Share (%)", "category": ""})
    figure.update_layout(legend=dict(orientation="h", y=-0.3))
    show_chart(st, "trend", figure)


def pay_section(latest):
    left, right = st.columns(2)
    figure = px.bar(latest.sort_values("median_hourly_mid"), x="median_hourly_mid", y="category", orientation="h",
                    title="Median hourly midpoint by category", color_discrete_sequence=[palette.STEEL_BLUE],
                    labels={"median_hourly_mid": "USD per hour", "category": ""})
    show_chart(left, "hourly", figure)
    figure = px.bar(latest.sort_values("median_budget"), x="median_budget", y="category", orientation="h",
                    title="Median fixed budget by category", color_discrete_sequence=[palette.BERRY_PINK],
                    labels={"median_budget": "USD per job", "category": ""})
    show_chart(right, "budget", figure)


def countries_section(tables, monthly, latest_month):
    left, right = st.columns([2, 1])
    countries = tables["country_monthly"]
    countries = countries[(countries["month"] == latest_month) & (countries["country"] != "Unknown")]
    figure = px.bar(countries.nlargest(10, "jobs").sort_values("share_pct"), x="share_pct", y="country",
                    orientation="h", title=f"Top 10 client countries, {latest_month}",
                    color_discrete_sequence=[palette.ANTIQUE_GOLD],
                    labels={"share_pct": "Share (%)", "country": ""})
    show_chart(left, "countries", figure)
    hourly = monthly["hourly_share_pct"].iloc[-1]
    types = pd.DataFrame({"type": ["Hourly", "Fixed-price"], "share": [hourly, 100 - hourly]})
    figure = px.pie(types, names="type", values="share", hole=0.6, title=f"Job types, {latest_month}",
                    color="type", color_discrete_map={"Hourly": palette.DEEP_NAVY, "Fixed-price": palette.BURGUNDY})
    show_chart(right, "types", figure)


def checks_section(drift):
    names = {"check": "Check", "item": "Item", "baseline": "Baseline", "new": "New", "change": "Change",
             "unit": "Unit", "threshold": "Threshold", "flagged": "Flagged"}
    flagged = drift[drift["flagged"]]
    st.write(f"{len(flagged)} of {len(drift)} drift checks flagged. A flag means a figure moved past its limit.")
    if not flagged.empty:
        st.dataframe(flagged, hide_index=True, width="stretch", column_config=names)
    with st.expander("All checks"):
        st.dataframe(drift, hide_index=True, width="stretch", column_config=names)


def dashboard_tab(tables):
    if tables is None:
        st.warning("Dashboard files are missing. Run NB03 Section 6 first.")
        return
    monthly = tables["kpi_monthly"].sort_values("month")
    latest_month, previous_month = monthly["month"].iloc[-1], monthly["month"].iloc[-2]
    by_category = tables["category_monthly"]
    st.subheader(f"Latest month: {latest_month}")
    kpi_row(monthly)
    st.caption("February and March 2024 are partial months, so compare daily rates, not totals.")
    with st.container(border=True, key="card_takeaways"):
        st.markdown("#### Key takeaways")
        st.markdown("\n".join(f"- {line}" for line in takeaways(monthly, by_category)))

    demand, pay, places, checks = st.tabs(["Demand", "Pay", "Countries and job types", "Data checks"])
    with demand:
        demand_section(tables, latest_month, previous_month)
    with pay:
        pay_section(by_category[by_category["month"] == latest_month])
    with places:
        countries_section(tables, monthly, latest_month)
    with checks:
        checks_section(tables["drift_checks"])


def main():
    st.set_page_config(page_title="Job Market Analysis", page_icon=":material/work:", layout="wide")
    palette.apply_plotly_template()
    style()
    overview, jobs_tab, market_tab = st.tabs(TABS, key="main_tab", on_change="rerun")
    index = get_index()
    tables = load_tables()
    with overview:
        overview_tab(index, tables)
    with jobs_tab:
        recommendations_tab(index)
    with market_tab:
        dashboard_tab(tables)


main()
