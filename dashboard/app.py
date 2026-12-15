
import streamlit as st
import pandas as pd
import plotly.express as px

from src.database.connection import get_db_connection


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="CityPulse | NCR Air Quality",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 CityPulse")
st.caption("NCR Air Quality Analytics Dashboard")

st.markdown("---")


# --------------------------------------------------
# DATABASE QUERY FUNCTION
# --------------------------------------------------

@st.cache_data(ttl=300)
def load_data(query):

    connection = get_db_connection()

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query)

        records = cursor.fetchall()

        return pd.DataFrame(records)

    finally:
        cursor.close()
        connection.close()


# --------------------------------------------------
# LOAD DASHBOARD DATA
# --------------------------------------------------

try:

    summary_df = load_data("""
        SELECT *
        FROM vw_city_air_quality_summary
        ORDER BY average_aqi DESC
    """)

    category_df = load_data("""
        SELECT *
        FROM vw_aqi_category_distribution
    """)

except Exception as error:

    st.error(f"Database connection or query failed: {error}")
    st.stop()


if summary_df.empty:
    st.warning("No historical analytics data available.")
    st.stop()


# --------------------------------------------------
# KPI SECTION
# --------------------------------------------------

total_cities = summary_df["city_name"].nunique()

overall_aqi = summary_df["average_aqi"].mean()

total_severe_days = summary_df["severe_days"].sum()

overall_pm25 = summary_df["average_pm25"].mean()

overall_pm10 = summary_df["average_pm10"].mean()


st.subheader("Regional Overview")

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric("Cities Covered", total_cities)

col2.metric("Mean City AQI", round(overall_aqi, 2))

col3.metric("Severe AQI Days", int(total_severe_days))

col4.metric("Mean City PM2.5", round(overall_pm25, 2))

col5.metric("Mean City PM10", round(overall_pm10, 2))


st.markdown("---")


# --------------------------------------------------
# CITY COMPARISON
# --------------------------------------------------

st.subheader("City-wise Air Quality Comparison")

left, right = st.columns(2)

with left:

    fig_aqi = px.bar(
        summary_df,
        x="city_name",
        y="average_aqi",
        color="city_name",
        title="Average AQI by City",
        labels={
            "city_name": "City",
            "average_aqi": "Average AQI"
        }
    )

    st.plotly_chart(fig_aqi, use_container_width=True)


with right:

    pollutant_df = summary_df.melt(
        id_vars=["city_name"],
        value_vars=["average_pm25", "average_pm10"],
        var_name="pollutant",
        value_name="average_reading"
    )

    pollutant_df["pollutant"] = pollutant_df[
        "pollutant"
    ].map({
        "average_pm25": "PM2.5",
        "average_pm10": "PM10"
    })

    fig_pollutants = px.bar(
        pollutant_df,
        x="city_name",
        y="average_reading",
        color="pollutant",
        barmode="group",
        title="Average PM2.5 vs PM10",
        labels={
            "city_name": "City",
            "average_reading": "Average concentration"
        }
    )

    st.plotly_chart(fig_pollutants, use_container_width=True)


st.markdown("---")


# --------------------------------------------------
# AQI CATEGORY DISTRIBUTION
# --------------------------------------------------

st.subheader("AQI Category Distribution")

selected_city = st.selectbox(
    "Select a city",
    ["All Cities"] + sorted(category_df["city_name"].unique())
)

if selected_city == "All Cities":
    chart_df = category_df.copy()
else:
    chart_df = category_df[
        category_df["city_name"] == selected_city
    ]

fig_category = px.bar(
    chart_df,
    x="city_name",
    y="percentage_of_recorded_days",
    color="aqi_category",
    barmode="stack",
    title="Distribution of Recorded AQI Categories",
    labels={
        "city_name": "City",
        "percentage_of_recorded_days": "Percentage of recorded days",
        "aqi_category": "AQI Category"
    }
)

st.plotly_chart(fig_category, use_container_width=True)


st.markdown("---")


# --------------------------------------------------
# CITY SUMMARY TABLE
# --------------------------------------------------

st.subheader("City-wise Historical Summary")

st.dataframe(
    summary_df,
    use_container_width=True,
    hide_index=True
)


st.caption(
    "Source: CityPulse historical air-quality dataset. "
    "City-level averages summarize available observations "
    "and should not be interpreted as individual station readings."
)
