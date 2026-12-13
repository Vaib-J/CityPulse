
from pathlib import Path

import pandas as pd

from connection import get_db_connection


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "ncr_historical_air_quality.csv"
)

BATCH_SIZE = 500


# --------------------------------------------------
# HELPER: CONVERT PANDAS VALUES TO MYSQL VALUES
# --------------------------------------------------

def clean_value(value):

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    return value


# --------------------------------------------------
# LOAD HISTORICAL DATA
# --------------------------------------------------

def load_historical_data():

    connection = None
    cursor = None

    try:

        # 1. Read transformed data
        print("Reading transformed historical data...")

        df = pd.read_csv(INPUT_FILE)

        df["date"] = pd.to_datetime(
            df["date"],
            errors="raise"
        )

        print("Records read:", len(df))

        # 2. Connect to MySQL
        connection = get_db_connection()
        cursor = connection.cursor()

        # 3. Get city IDs
        cursor.execute(
            "SELECT city_id, city_name FROM dim_city"
        )

        city_mapping = {
            city_name: city_id
            for city_id, city_name in cursor.fetchall()
        }

        print("City mapping:", city_mapping)

        # Validate city names
        unknown_cities = (
            set(df["city_name"].unique())
            - set(city_mapping.keys())
        )

        if unknown_cities:
            raise ValueError(
                f"Unknown cities found: {unknown_cities}"
            )

        # 4. Prevent accidental duplicate loading
        cursor.execute(
            "SELECT COUNT(*) FROM fact_air_quality_daily"
        )

        existing_records = cursor.fetchone()[0]

        if existing_records > 0:
            raise RuntimeError(
                f"Fact table already contains {existing_records} "
                "records. Refusing to load duplicates."
            )

        # 5. Prepare insert query
        insert_query = """
            INSERT INTO fact_air_quality_daily (
                city_id,
                observation_date,
                aqi,
                aqi_category,
                main_pollutant,
                stations_reporting,
                stations_reporting_count,
                stations_total,
                stations_reporting_status,
                pm25_avg_ug_m3,
                pm25_hours_measured,
                pm10_avg_ug_m3,
                pm10_hours_measured,
                aqi_source_file,
                pm25_source_file,
                pm10_source_file,
                aqi_record_present,
                pm25_record_present,
                pm10_record_present
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
        """

        # 6. Convert rows into MySQL-compatible tuples
        records = []

        for _, row in df.iterrows():

            city_id = city_mapping[row["city_name"]]

            record = (
                city_id,
                row["date"].date(),
                clean_value(row["aqi"]),
                clean_value(row["aqi_category"]),
                clean_value(row["main_pollutant"]),
                clean_value(row["stations_reporting"]),
                clean_value(row["stations_reporting_count"]),
                clean_value(row["stations_total"]),
                clean_value(row["stations_reporting_status"]),
                clean_value(row["pm25_avg_ug_m3"]),
                clean_value(row["pm25_hours_measured"]),
                clean_value(row["pm10_avg_ug_m3"]),
                clean_value(row["pm10_hours_measured"]),
                clean_value(row["aqi_source_file"]),
                clean_value(row["pm25_source_file"]),
                clean_value(row["pm10_source_file"]),
                int(row["aqi_record_present"]),
                int(row["pm25_record_present"]),
                int(row["pm10_record_present"])
            )

            records.append(record)

        # 7. Insert in batches
        print("\nStarting database insertion...")

        inserted_records = 0

        for start in range(0, len(records), BATCH_SIZE):

            batch = records[start:start + BATCH_SIZE]

            cursor.executemany(
                insert_query,
                batch
            )

            inserted_records += len(batch)

            print(
                f"Inserted {inserted_records} "
                f"/ {len(records)} records"
            )

        # 8. Commit transaction
        connection.commit()

        print("\nHistorical data loaded successfully!")
        print("Total inserted records:", inserted_records)

    except Exception as error:

        if connection and connection.is_connected():
            connection.rollback()

        print("\nHistorical data loading failed.")
        print("Error:", error)
        print("Transaction rolled back.")

        raise

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

            print("MySQL connection closed.")


if __name__ == "__main__":
    load_historical_data()
