
import pandas as pd
from pathlib import Path

from connection import get_db_connection


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_FOLDER = PROJECT_ROOT / "data" / "processed"

STATIONS_FILE = PROCESSED_FOLDER / "live_stations.csv"

OBSERVATIONS_FILE = PROCESSED_FOLDER / "live_observations.csv"

BATCH_SIZE = 500

PIPELINE_NAME = "CPCB_LIVE_AIR_QUALITY_INGESTION"


# ==================================================
# 2. HELPER FUNCTIONS
# ==================================================

def clean_value(value):

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    return value


def load_csv_files():

    if not STATIONS_FILE.exists():
        raise FileNotFoundError(
            f"Station file not found: {STATIONS_FILE}"
        )

    if not OBSERVATIONS_FILE.exists():
        raise FileNotFoundError(
            f"Observation file not found: {OBSERVATIONS_FILE}"
        )

    stations_df = pd.read_csv(STATIONS_FILE)

    observations_df = pd.read_csv(OBSERVATIONS_FILE)

    observations_df["observed_at"] = pd.to_datetime(
        observations_df["observed_at"],
        errors="raise"
    )

    return stations_df, observations_df


# ==================================================
# 3. LOAD CITY AND POLLUTANT MAPPINGS
# ==================================================

def get_reference_mappings(cursor):

    cursor.execute(
        "SELECT city_id, city_name FROM dim_city"
    )

    city_mapping = {
        name: city_id
        for city_id, name in cursor.fetchall()
    }

    cursor.execute(
        "SELECT pollutant_id, pollutant_code FROM dim_pollutant"
    )

    pollutant_mapping = {
        code: pollutant_id
        for pollutant_id, code in cursor.fetchall()
    }

    return city_mapping, pollutant_mapping


# ==================================================
# 4. INSERT OR REUSE STATIONS
# ==================================================

def load_stations(cursor, stations_df, city_mapping):

    station_mapping = {}

    station_insert_query = """
        INSERT INTO dim_station (
            city_id,
            station_name,
            agency,
            latitude,
            longitude
        )
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            station_id = LAST_INSERT_ID(station_id),
            agency = COALESCE(VALUES(agency), agency),
            latitude = COALESCE(VALUES(latitude), latitude),
            longitude = COALESCE(VALUES(longitude), longitude)
    """

    station_select_query = """
        SELECT station_id
        FROM dim_station
        WHERE city_id = %s
          AND station_name = %s
    """

    for _, row in stations_df.iterrows():

        city_name = row["city"]

        if city_name not in city_mapping:
            raise ValueError(
                f"Unknown city: {city_name}"
            )

        city_id = city_mapping[city_name]

        station_name = row["station_name"]

        values = (
            city_id,
            station_name,
            clean_value(row["agency"]),
            clean_value(row["latitude"]),
            clean_value(row["longitude"])
        )

        cursor.execute(
            station_insert_query,
            values
        )

        cursor.execute(
            station_select_query,
            (city_id, station_name)
        )

        result = cursor.fetchone()

        if result is None:
            raise RuntimeError(
                f"Could not retrieve station ID: {station_name}"
            )

        station_mapping[
            (city_name, station_name)
        ] = result[0]

    print("Stations processed:", len(station_mapping))

    return station_mapping


# ==================================================
# 5. PREPARE OBSERVATION RECORDS
# ==================================================

def prepare_observations(
    observations_df,
    station_mapping,
    pollutant_mapping
):

    records = []

    for _, row in observations_df.iterrows():

        city_name = row["city"]
        station_name = row["station_name"]
        pollutant_code = row["pollutant_code"]

        station_key = (city_name, station_name)

        if station_key not in station_mapping:
            raise ValueError(
                f"Station mapping not found: {station_key}"
            )

        if pollutant_code not in pollutant_mapping:
            raise ValueError(
                f"Unknown pollutant: {pollutant_code}"
            )

        station_id = station_mapping[station_key]

        pollutant_id = pollutant_mapping[pollutant_code]

        record = (
            station_id,
            pollutant_id,
            row["observed_at"].to_pydatetime(),
            clean_value(row["min_value"]),
            clean_value(row["max_value"]),
            clean_value(row["avg_value"])
        )

        records.append(record)

    return records


# ==================================================
# 6. CHECK EXISTING OBSERVATIONS
# ==================================================

def get_existing_observations(cursor, records):

    existing_keys = set()

    # Each key is station + pollutant + timestamp.
    # Query in batches to avoid excessively large SQL statements.

    for start in range(0, len(records), BATCH_SIZE):

        batch = records[start:start + BATCH_SIZE]

        conditions = []
        parameters = []

        for record in batch:

            conditions.append(
                "(station_id = %s AND pollutant_id = %s "
                "AND observed_at = %s)"
            )

            parameters.extend(record[:3])

        if not conditions:
            continue

        query = """
            SELECT station_id, pollutant_id, observed_at
            FROM fact_live_pollutant_observations
            WHERE
        """ + " OR ".join(conditions)

        cursor.execute(query, tuple(parameters))

        for station_id, pollutant_id, observed_at in cursor.fetchall():

            existing_keys.add(
                (station_id, pollutant_id, observed_at)
            )

    return existing_keys


# ==================================================
# 7. INSERT OR UPDATE LIVE OBSERVATIONS
# ==================================================

def load_observations(cursor, records):

    existing_keys = get_existing_observations(
        cursor,
        records
    )

    insert_query = """
        INSERT INTO fact_live_pollutant_observations (
            station_id,
            pollutant_id,
            observed_at,
            min_value,
            max_value,
            avg_value,
            source_name
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)

        ON DUPLICATE KEY UPDATE
            min_value = VALUES(min_value),
            max_value = VALUES(max_value),
            avg_value = VALUES(avg_value)
    """

    inserted = 0
    updated = 0

    for start in range(0, len(records), BATCH_SIZE):

        batch = records[start:start + BATCH_SIZE]

        batch_with_source = [
            record + ("CPCB_DATA_GOV_IN",)
            for record in batch
        ]

        cursor.executemany(
            insert_query,
            batch_with_source
        )

        for record in batch:

            observation_key = record[:3]

            if observation_key in existing_keys:
                updated += 1
            else:
                inserted += 1

    return inserted, updated


# ==================================================
# 8. ETL PIPELINE LOGGING
# ==================================================

def create_pipeline_run(cursor):

    query = """
        INSERT INTO etl_pipeline_runs (
            pipeline_name,
            status,
            records_fetched
        )
        VALUES (%s, 'RUNNING', %s)
    """

    cursor.execute(
        query,
        (PIPELINE_NAME, 0)
    )

    return cursor.lastrowid


def finish_pipeline_run(
    cursor,
    run_id,
    status,
    fetched,
    inserted,
    updated,
    rejected,
    error_message=None
):

    query = """
        UPDATE etl_pipeline_runs
        SET
            finished_at = NOW(),
            status = %s,
            records_fetched = %s,
            records_inserted = %s,
            records_updated = %s,
            records_rejected = %s,
            error_message = %s
        WHERE run_id = %s
    """

    cursor.execute(
        query,
        (
            status,
            fetched,
            inserted,
            updated,
            rejected,
            error_message,
            run_id
        )
    )


# ==================================================
# 9. MAIN LOADING PROCESS
# ==================================================

def main():

    connection = None
    cursor = None

    run_id = None

    records_fetched = 0
    records_inserted = 0
    records_updated = 0

    try:

        print("=" * 60)
        print("CITYPULSE - LIVE DATA MYSQL LOADER")
        print("=" * 60)

        # Read transformed files
        stations_df, observations_df = load_csv_files()

        records_fetched = len(observations_df)

        print("Stations in CSV:", len(stations_df))
        print("Observations in CSV:", records_fetched)

        # Connect to MySQL
        connection = get_db_connection()
        cursor = connection.cursor()

        # Start transaction
        connection.start_transaction()

        # Create ETL execution log
        run_id = create_pipeline_run(cursor)

        # Reference mappings
        city_mapping, pollutant_mapping = (
            get_reference_mappings(cursor)
        )

        # Load stations
        station_mapping = load_stations(
            cursor,
            stations_df,
            city_mapping
        )

        # Prepare observations
        records = prepare_observations(
            observations_df,
            station_mapping,
            pollutant_mapping
        )

        # Load observations
        records_inserted, records_updated = load_observations(
            cursor,
            records
        )

        # Complete ETL log
        finish_pipeline_run(
            cursor,
            run_id,
            "SUCCESS",
            records_fetched,
            records_inserted,
            records_updated,
            0
        )

        # Commit transaction
        connection.commit()

        print("\n" + "=" * 60)
        print("LIVE DATA LOADING COMPLETED")
        print("=" * 60)

        print("Records fetched:", records_fetched)
        print("Stations processed:", len(station_mapping))
        print("Observations inserted:", records_inserted)
        print("Observations updated:", records_updated)
        print("Rejected records: 0")
        print("Pipeline run ID:", run_id)

    except Exception as error:

        if connection and connection.is_connected():

            connection.rollback()

            # Log the failed run separately so that the failure
            # record survives the rollback of the data transaction.
            try:

                cursor.execute(
                    """
                    INSERT INTO etl_pipeline_runs (
                        pipeline_name,
                        started_at,
                        finished_at,
                        status,
                        records_fetched,
                        records_inserted,
                        records_updated,
                        records_rejected,
                        error_message
                    )
                    VALUES (
                        %s, NOW(), NOW(), 'FAILED',
                        %s, 0, 0, %s, %s
                    )
                    """,
                    (
                        PIPELINE_NAME,
                        records_fetched,
                        records_fetched,
                        str(error)[:5000]
                    )
                )

                connection.commit()

            except Exception:
                connection.rollback()

        print("\nLIVE DATA LOADING FAILED.")
        print("Error:", error)
        print("Data transaction rolled back.")

        raise

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

            print("\nMySQL connection closed.")


if __name__ == "__main__":
    main()
