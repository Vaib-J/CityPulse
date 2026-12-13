
from pathlib import Path
import re
import pandas as pd


# 1. PROJECT PATHS 

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FOLDER = PROJECT_ROOT / "data" / "raw" / "ncr_area_aqi_data"
PROCESSED_FOLDER = PROJECT_ROOT / "data" / "processed"

CITIES = [
    "delhi",
    "noida",
    "ghaziabad",
    "gurugram",
    "faridabad"
]

# 2. READING SOURCE FILES

def read_aqi_file(file_path):
    """Read historical AQI data, including station reporting."""

    columns = [
        "date",
        "aqi",
        "aqi_category",
        "main_pollutant",
        "stations_reporting"
    ]

    return pd.read_csv(
        file_path,
        skiprows=2,
        header=None,
        names=columns,
        dtype=str,
        keep_default_na=False
    )


def read_pollutant_file(file_path, pollutant):
    """Read PM2.5 or PM10 historical data."""

    df = pd.read_csv(
        file_path,
        skiprows=1,
        dtype=str,
        keep_default_na=False
    )

    measurement_column = next(
        col for col in df.columns
        if col.startswith(pollutant + "_")
    )

    prefix = "pm25" if pollutant == "PM2.5" else "pm10"

    df = df.rename(
        columns={
            measurement_column: f"{prefix}_avg_ug_m3",
            "hours_measured": f"{prefix}_hours_measured"
        }
    )

    return df

# 3. STANDARDIZE DATA TYPES
def clean_numeric(series):
    """Convert numeric strings and blanks into numeric values."""

    cleaned = series.astype(str).str.strip()

    cleaned = cleaned.replace("", pd.NA)

    return pd.to_numeric(cleaned, errors="coerce")


def prepare_dates(df):
    """Convert dates into a consistent datetime format."""

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    if df["date"].isna().any():
        raise ValueError("Invalid dates detected in source data.")

    if df["date"].duplicated().any():
        raise ValueError("Duplicate dates detected in source data.")

    return df


# 4. PARSE STATION REPORTING VALUES

def parse_station_reporting(value):
    """
    Preserve the original value and parse recognized formats.

    Examples:
    1.0 -> count 1, total NULL
    3/4 -> count 3, total 4
    Malformed text -> leading count, flagged malformed
    """

    raw = str(value).strip()

    if not raw:
        return pd.Series({
            "stations_reporting_count": pd.NA,
            "stations_total": pd.NA,
            "stations_reporting_status": "missing"
        })

    # Fraction format: 3/4
    fraction_match = re.fullmatch(
        r"(\d+)\s*/\s*(\d+)",
        raw
    )

    if fraction_match:
        count = int(fraction_match.group(1))
        total = int(fraction_match.group(2))

        if total == 0 or count > total:
            status = "malformed"
            count = pd.NA
            total = pd.NA
        else:
            status = "fraction"

        return pd.Series({
            "stations_reporting_count": count,
            "stations_total": total,
            "stations_reporting_status": status
        })

    # Simple numeric format: 1.0, 3, 5.0
    numeric_match = re.fullmatch(
        r"\d+(?:\.0+)?",
        raw
    )

    if numeric_match:
        count = int(float(raw))

        return pd.Series({
            "stations_reporting_count": count,
            "stations_total": pd.NA,
            "stations_reporting_status": "numeric"
        })

    # Malformed text: retain only a leading integer for
    # provisional count, but explicitly flag the record.
    leading_number = re.match(r"^\s*(\d+)", raw)

    count = (
        int(leading_number.group(1))
        if leading_number
        else pd.NA
    )

    return pd.Series({
        "stations_reporting_count": count,
        "stations_total": pd.NA,
        "stations_reporting_status": "malformed"
    })


# 5. TRANSFORM ONE CITY

def transform_city(city):

    print(f"\nProcessing city: {city.upper()}")

    # Source file paths
    aqi_path = RAW_FOLDER / f"{city}-daily-aqi.csv"
    pm25_path = RAW_FOLDER / f"{city}-PM2.5-daily.csv"
    pm10_path = RAW_FOLDER / f"{city}-PM10-daily.csv"

    # Extract
    aqi_df = read_aqi_file(aqi_path)
    pm25_df = read_pollutant_file(pm25_path, "PM2.5")
    pm10_df = read_pollutant_file(pm10_path, "PM10")

    # Prepare AQI data
    aqi_df = prepare_dates(aqi_df)

    aqi_df["aqi"] = clean_numeric(aqi_df["aqi"])
    aqi_df["aqi_category"] = (
        aqi_df["aqi_category"].str.strip().replace("", pd.NA)
    )
    aqi_df["main_pollutant"] = (
        aqi_df["main_pollutant"].str.strip().replace("", pd.NA)
    )

    # Parse station reporting while preserving raw values
    station_parsed = aqi_df["stations_reporting"].apply(
        parse_station_reporting
    )

    aqi_df = pd.concat(
        [aqi_df, station_parsed],
        axis=1
    )

    # Prepare PM2.5 data
    pm25_df = prepare_dates(pm25_df)

    pm25_df["pm25_avg_ug_m3"] = clean_numeric(
        pm25_df["pm25_avg_ug_m3"]
    )
    pm25_df["pm25_hours_measured"] = clean_numeric(
        pm25_df["pm25_hours_measured"]
    )
    
    # Prepare PM10 data
    pm10_df = prepare_dates(pm10_df)

    pm10_df["pm10_avg_ug_m3"] = clean_numeric(
        pm10_df["pm10_avg_ug_m3"]
    )

    pm10_df["pm10_hours_measured"] = clean_numeric(
        pm10_df["pm10_hours_measured"]
    )

    # Add source-presence flags
    aqi_df["aqi_record_present"] = True
    pm25_df["pm25_record_present"] = True
    pm10_df["pm10_record_present"] = True

    # Retain source filenames
    aqi_df["aqi_source_file"] = aqi_path.name
    pm25_df["pm25_source_file"] = pm25_path.name
    pm10_df["pm10_source_file"] = pm10_path.name

    # Keep only the required columns
    aqi_df = aqi_df[
        [
            "date",
            "aqi",
            "aqi_category",
            "main_pollutant",
            "stations_reporting",
            "stations_reporting_count",
            "stations_total",
            "stations_reporting_status",
            "aqi_record_present",
            "aqi_source_file"
        ]
    ]

    pm25_df = pm25_df[
        [
            "date",
            "pm25_avg_ug_m3",
            "pm25_hours_measured",
            "pm25_record_present",
            "pm25_source_file"
        ]
    ]

    pm10_df = pm10_df[
        [
            "date",
            "pm10_avg_ug_m3",
            "pm10_hours_measured",
            "pm10_record_present",
            "pm10_source_file"
        ]
    ]

    # Merge using OUTER JOIN to preserve all dates
    merged = pd.merge(
        aqi_df,
        pm25_df,
        on="date",
        how="outer",
        validate="one_to_one"
    )

    merged = pd.merge(
        merged,
        pm10_df,
        on="date",
        how="outer",
        validate="one_to_one"
    )

    # Add city information
    merged.insert(0, "city_name", city.title())

    # Missing source-presence flags mean that the source
    # had no record for that date.
    presence_columns = [
        "aqi_record_present",
        "pm25_record_present",
        "pm10_record_present"
    ]

    for column in presence_columns:
        merged[column] = merged[column].fillna(False).astype(bool)

    # Sort chronologically
    merged = merged.sort_values("date").reset_index(drop=True)

    return merged



# 6. PROCESS ALL CITIES

def main():

    PROCESSED_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    all_cities = []

    for city in CITIES:

        city_df = transform_city(city)

        # Validate city/date uniqueness
        if city_df.duplicated(
            subset=["city_name", "date"]
        ).any():
            raise ValueError(
                f"Duplicate city/date records for {city}"
            )

        print("Total merged records:", len(city_df))
        print(
            "AQI records:",
            city_df["aqi_record_present"].sum()
        )
        print(
            "PM2.5 records:",
            city_df["pm25_record_present"].sum()
        )
        print(
            "PM10 records:",
            city_df["pm10_record_present"].sum()
        )

        all_cities.append(city_df)

    # Combine all five cities
    final_df = pd.concat(
        all_cities,
        ignore_index=True
    )

    # Final uniqueness validation
    if final_df.duplicated(
        subset=["city_name", "date"]
    ).any():
        raise ValueError(
            "Duplicate city/date records in final dataset."
        )

    # Save transformed output
    output_path = (
        PROCESSED_FOLDER / "ncr_historical_air_quality.csv"
    )

    final_df.to_csv(
        output_path,
        index=False,
        na_rep=""
    )

    print("\n" + "=" * 60)
    print("HISTORICAL TRANSFORMATION COMPLETED")
    print("=" * 60)

    print("Total final records:", len(final_df))
    print("Total cities:", final_df["city_name"].nunique())
    print("Output file:", output_path)

    print("\nRecords by city:")
    print(
        final_df.groupby("city_name")
        .size()
    )

    print("\nMalformed station reporting records:")
    print(
        final_df[
            final_df["stations_reporting_status"] == "malformed"
        ][
            [
                "city_name",
                "date",
                "stations_reporting"
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
