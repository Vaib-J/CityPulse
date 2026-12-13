
import json
import re
from pathlib import Path

import pandas as pd


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FOLDER = PROJECT_ROOT / "data" / "raw" / "live_api"

PROCESSED_FOLDER = PROJECT_ROOT / "data" / "processed"

VALID_CITIES = {
    "Delhi",
    "Noida",
    "Ghaziabad",
    "Gurugram",
    "Faridabad"
}

VALID_POLLUTANTS = {
    "PM2.5",
    "PM10",
    "NO2",
    "SO2",
    "CO",
    "O3",
    "NH3",
    "Pb"
}


# ==================================================
# 2. FIND AND READ LATEST API RESPONSE
# ==================================================

def read_latest_json():

    files = sorted(RAW_FOLDER.glob("cpcb_live_*.json"))

    if not files:
        raise FileNotFoundError(
            "No raw live API JSON files found."
        )

    input_file = files[-1]

    with open(input_file, "r", encoding="utf-8") as file:
        records = json.load(file)

    if not records:
        raise ValueError("The API response contains no records.")

    print("Reading source file:", input_file.name)

    return pd.DataFrame(records)


# ==================================================
# 3. CLEAN NUMERIC VALUES
# ==================================================

def clean_numeric(series):

    cleaned = series.astype("string").str.strip()

    cleaned = cleaned.replace(
        ["", "NA", "N/A", "null", "None"],
        pd.NA
    )

    return pd.to_numeric(
        cleaned,
        errors="coerce"
    )


# ==================================================
# 4. EXTRACT AGENCY FROM STATION NAME
# ==================================================

def extract_agency(station_name):

    """
    Extract a recognizable trailing agency suffix.

    The original station name remains unchanged.
    Agency extraction is only a best-effort rule.
    """

    match = re.search(
        r"\s*-\s*(DPCC|UPPCB|HSPCB|CPCB|IITM)\s*$",
        str(station_name),
        flags=re.IGNORECASE
    )

    if match:
        return match.group(1).upper()

    return None


# ==================================================
# 5. TRANSFORM LIVE API DATA
# ==================================================

def transform_live_data(df):

    print("\nStarting live data transformation...")

    required_columns = [
        "country",
        "state",
        "city",
        "station",
        "last_update",
        "latitude",
        "longitude",
        "pollutant_id",
        "min_value",
        "max_value",
        "avg_value"
    ]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing API columns: {missing_columns}"
        )

    df = df.copy()

    # Standardize text fields
    text_columns = [
        "country",
        "state",
        "city",
        "station",
        "pollutant_id"
    ]

    for column in text_columns:
        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
        )

    # Validate cities
    unknown_cities = (
        set(df["city"].dropna().unique())
        - VALID_CITIES
    )

    if unknown_cities:
        raise ValueError(
            f"Unknown cities found: {unknown_cities}"
        )

    # Validate pollutants
     # ==========================================
    # STANDARDIZE AND VALIDATE POLLUTANTS
    # ==========================================

    pollutant_mapping = {
        "OZONE": "O3",
        "NH3": "NH3",
        "PM2.5": "PM2.5",
        "PM10": "PM10",
        "NO2": "NO2",
        "SO2": "SO2",
        "CO": "CO",
        "O3": "O3",
        "PB": "Pb"
    }

    df["pollutant_code"] = (
        df["pollutant_id"]
        .str.strip()
        .str.upper()
        .map(pollutant_mapping)
    )

    VALID_POLLUTANTS = {
        "PM2.5", "PM10", "NO2", "SO2",
        "CO", "O3", "NH3", "Pb"
    }

    unknown_pollutants = set(
        df.loc[
            df["pollutant_code"].isna(),
            "pollutant_id"
        ].dropna().unique()
    )

    if unknown_pollutants:
        raise ValueError(
            f"Unknown pollutants found: {unknown_pollutants}"
        )

    if df["pollutant_code"].isna().any():
        raise ValueError(
            "Missing pollutant identifiers detected."
        )

    print("\nPollutant normalization:")
    print(
        df[["pollutant_id", "pollutant_code"]]
        .drop_duplicates()
        .to_string(index=False)
    )

    # ==========================================
    # CONVERT OBSERVATION TIMESTAMP
    # ==========================================

    df["observed_at"] = pd.to_datetime(
        df["last_update"],
        format="%d-%m-%Y %H:%M:%S",
        errors="coerce"
    )

    invalid_timestamps = df["observed_at"].isna().sum()

    if invalid_timestamps > 0:
        raise ValueError(
            f"{invalid_timestamps} invalid timestamps found."
        )

    print(
        "\nInvalid timestamps:",
        invalid_timestamps
    )
    # Convert measurements and coordinates
    numeric_columns = [
        "min_value",
        "max_value",
        "avg_value",
        "latitude",
        "longitude"
    ]

    for column in numeric_columns:
        df[column] = clean_numeric(df[column])

    # Validate coordinates
    invalid_coordinates = (
        df["latitude"].isna()
        | df["longitude"].isna()
        | ~df["latitude"].between(-90, 90)
        | ~df["longitude"].between(-180, 180)
    )

    if invalid_coordinates.any():
        raise ValueError(
            "Invalid or missing station coordinates detected."
        )

    # Preserve original station name
    df["station_name"] = df["station"]

    # Extract agency where recognizable
    df["agency"] = df["station_name"].apply(
        extract_agency
    )

    # Remove exact duplicate observations, if any
    duplicate_columns = [
        "city",
        "station_name",
        "pollutant_code",
        "observed_at"
    ]

    duplicates = df.duplicated(
        subset=duplicate_columns
    ).sum()

    if duplicates > 0:
        raise ValueError(
            f"{duplicates} duplicate observations detected."
        )

    # ==================================================
    # 6. BUILD STATION DATASET
    # ==================================================

    stations_df = (
        df[
            [
                "city",
                "station_name",
                "agency",
                "latitude",
                "longitude"
            ]
        ]
        .drop_duplicates(
            subset=["city", "station_name"]
        )
        .reset_index(drop=True)
    )

    # ==================================================
    # 7. BUILD POLLUTANT OBSERVATION DATASET
    # ==================================================

    observations_df = df[
        [
            "city",
            "station_name",
            "pollutant_code",
            "observed_at",
            "min_value",
            "max_value",
            "avg_value"
        ]
    ].copy()

    return stations_df, observations_df


# ==================================================
# 8. SAVE TRANSFORMED DATA
# ==================================================

def main():

    PROCESSED_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    raw_df = read_latest_json()

    stations_df, observations_df = transform_live_data(
        raw_df
    )

    # Save stations
    stations_path = (
        PROCESSED_FOLDER / "live_stations.csv"
    )

    stations_df.to_csv(
        stations_path,
        index=False
    )

    # Save observations
    observations_path = (
        PROCESSED_FOLDER / "live_observations.csv"
    )

    observations_df.to_csv(
        observations_path,
        index=False
    )

    print("\n" + "=" * 60)
    print("LIVE DATA TRANSFORMATION COMPLETED")
    print("=" * 60)

    print("Raw observations:", len(raw_df))
    print("Unique stations:", len(stations_df))
    print("Transformed observations:", len(observations_df))

    print(
        "Observations with missing average values:",
        observations_df["avg_value"].isna().sum()
    )

    print("\nStations by city:")
    print(stations_df.groupby("city").size())

    print("\nPollutant distribution:")
    print(observations_df["pollutant_code"].value_counts())

    print("\nGenerated files:")
    print(stations_path)
    print(observations_path)


if __name__ == "__main__":
    main()
