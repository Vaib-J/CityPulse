
import streamlit as st
import pandas as pd
import plotly.express as px

from src.database.connection import get_db_connection


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="CityPulse | Historical Trends",
    page_icon="📈",
    layout="wide"
)

st.title("📈 Yearly AQI Trends")
st.caption("Historical air quality patterns across NCR cities")

st.markdown("---")


# --------------------------------------------------
# DATABASE QUERY FUNCTION
# --------------------------------------------------

@st.cache_data(ttl=300)
def load_data(query):

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query)

        records = cursor.fetchall()

        return pd.DataFrame(records)

    finally:
        if cursor:
            cursor.close()

        connection.close()


# --------------------------------------------------
# LOAD YEARLY AQI DATA
# --------------------------------------------------

try:

    yearly_df = load_data("""
        SELECT
            city_name,
            year,
            available_days,
            valid_aqi_days,
            missing_aqi_days,
            aqi_coverage_pct,
            average_aqi
        FROM vw_yearly_aqi_analytics
        ORDER BY city_name, year
    """)

except Exception as error:

    st.error(f"Database query failed: {error}")
    st.stop()


if yearly_df.empty:
    st.warning("No yearly AQI analytics available.")
    st.stop()


# --------------------------------------------------
# DATA PREPARATION
# --------------------------------------------------

yearly_df["year"] = yearly_df["year"].astype(int)

yearly_df["average_aqi"] = pd.to_numeric(
    yearly_df["average_aqi"],
    errors="coerce"
)

yearly_df["aqi_coverage_pct"] = pd.to_numeric(
    yearly_df["aqi_coverage_pct"],
    errors="coerce"
)

cities = sorted(yearly_df["city_name"].unique())


# --------------------------------------------------
# CITY FILTER
# --------------------------------------------------

st.subheader("Historical AQI Analysis")

selected_city = st.selectbox(
    "Select City",
    ["All Cities"] + cities
)

if selected_city == "All Cities":

    chart_df = yearly_df.copy()

else:

    chart_df = yearly_df[
        yearly_df["city_name"] == selected_city
    ].copy()


# --------------------------------------------------
# KPI SECTION
# --------------------------------------------------

latest_year = chart_df["year"].max()

latest_year_df = chart_df[
    chart_df["year"] == latest_year
]

mean_aqi = latest_year_df["average_aqi"].mean()

total_valid_days = latest_year_df["valid_aqi_days"].sum()

mean_coverage = latest_year_df["aqi_coverage_pct"].mean()

highest_aqi = chart_df["average_aqi"].max()


# --------------------------------------------------
# YEAR-OVER-YEAR AQI CHANGE
# --------------------------------------------------

# Calculate yearly AQI for the selected city or all cities
if selected_city == "All Cities":
    yoy_df = (
        yearly_df.groupby("year", as_index=False)["average_aqi"]
        .mean()
        .sort_values("year")
    )
else:
    yoy_df = (
        yearly_df[yearly_df["city_name"] == selected_city]
        [["year", "average_aqi"]]
        .sort_values("year")
    )

yoy_df = yoy_df.dropna(subset=["average_aqi"])

if len(yoy_df) >= 2:
    latest = yoy_df.iloc[-1]
    previous = yoy_df.iloc[-2]

    latest_aqi = latest["average_aqi"]
    previous_aqi = previous["average_aqi"]

    aqi_change = latest_aqi - previous_aqi

    yoy_percentage = (
        (aqi_change / previous_aqi) * 100
        if previous_aqi != 0 else None
    )

    yoy_value = f"{aqi_change:+.2f}"
    yoy_delta = (
        f"{yoy_percentage:+.2f}% vs {int(previous['year'])}"
        if yoy_percentage is not None
        else "Percentage unavailable"
    )

else:
    yoy_value = "N/A"
    yoy_delta = "Insufficient historical data"


# --------------------------------------------------
# UPDATED KPI SECTION
# --------------------------------------------------

st.subheader("Historical AQI Analysis")

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric("Latest Year Mean AQI", round(mean_aqi, 2))

col2.metric("Valid AQI Days", int(total_valid_days))

col3.metric("Mean AQI Coverage", f"{mean_coverage:.2f}%")

col4.metric("Highest Recorded Yearly AQI", round(highest_aqi, 2))

col5.metric(
    "YoY AQI Change",
    yoy_value,
    delta=yoy_delta,
    delta_color="inverse"
)


st.markdown("---")


# --------------------------------------------------
# YEARLY AQI TREND
# --------------------------------------------------

st.subheader("Yearly Average AQI Trend")

fig_trend = px.line(
    chart_df,
    x="year",
    y="average_aqi",
    color="city_name",
    markers=True,
    title="Year-wise Average AQI Across NCR Cities",
    labels={
        "year": "Year",
        "average_aqi": "Average AQI",
        "city_name": "City"
    },
    hover_data={
        "valid_aqi_days": True,
        "aqi_coverage_pct": True,
        "available_days": True
    }
)

fig_trend.update_layout(
    template="plotly_dark",
    hovermode="x unified",
    legend_title="City",
    xaxis=dict(
        dtick=1,
        title="Year"
    ),
    yaxis_title="Average AQI"
)

st.plotly_chart(
    fig_trend,
    width="stretch"
)


st.markdown("---")


# --------------------------------------------------
# YEARLY AQI COVERAGE
# --------------------------------------------------

st.subheader("Yearly Data Coverage")

fig_coverage = px.line(
    chart_df,
    x="year",
    y="aqi_coverage_pct",
    color="city_name",
    markers=True,
    title="Annual AQI Data Availability",
    labels={
        "year": "Year",
        "aqi_coverage_pct": "AQI Coverage (%)",
        "city_name": "City"
    }
)

fig_coverage.update_layout(
    template="plotly_dark",
    hovermode="x unified",
    xaxis=dict(dtick=1),
    yaxis=dict(
        title="Coverage (%)",
        range=[0, 105]
    )
)

st.plotly_chart(
    fig_coverage,
    width="stretch"
)


st.markdown("---")


# --------------------------------------------------
# YEARLY DATA TABLE
# --------------------------------------------------

st.subheader("Year-wise AQI Historical Records")

display_df = chart_df.sort_values(
    ["city_name", "year"]
)

st.dataframe(
    display_df,
    width="stretch",
    hide_index=True
)


st.caption(
    "Source: CityPulse historical air-quality dataset. "
    "AQI averages are calculated from available valid observations. "
    "Coverage indicates the proportion of available calendar days "
    "with valid AQI readings."
)

st.info(
    "Note: The latest year may contain incomplete observations. "
    "Interpret its AQI average and coverage accordingly."
)
