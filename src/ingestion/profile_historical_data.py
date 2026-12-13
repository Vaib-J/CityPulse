
from pathlib import Path
import pandas as pd


# Locate the project root and historical data folder
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FOLDER = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "ncr_area_aqi_data"
)


def read_aqi_file(file_path):
    """
    Read an AQI CSV file.

    The first line contains metadata.
    The second line contains the column headers.
    Data rows contain five fields, including stations_reporting.
    """

    columns = [
        "date",
        "aqi",
        "category",
        "main_pollutant",
        "stations_reporting"
    ]

    df = pd.read_csv(
        file_path,
        skiprows=2,
        header=None,
        names=columns,
        dtype=str,
        keep_default_na=False
    )

    return df


def read_pollutant_file(file_path):
    """
    Read PM2.5 or PM10 CSV files.
    """

    df = pd.read_csv(
        file_path,
        skiprows=1,
        dtype=str,
        keep_default_na=False
    )

    return df


def profile_dataset(file_path, dataset_type):
    """
    Generate basic data quality statistics.
    """

    if dataset_type == "AQI":
        df = read_aqi_file(file_path)
        measurement_column = "aqi"

    else:
        df = read_pollutant_file(file_path)

        measurement_column = next(
            column for column in df.columns
            if column.startswith(dataset_type + "_")
        )

    # Parse dates for validation
    parsed_dates = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    invalid_dates = parsed_dates.isna().sum()
    duplicate_dates = parsed_dates.duplicated().sum()

    valid_dates = parsed_dates.dropna()

    if not valid_dates.empty:
        start_date = valid_dates.min().date()
        end_date = valid_dates.max().date()
    else:
        start_date = None
        end_date = None

    missing_measurements = (
        df[measurement_column].str.strip().eq("").sum()
    )

    print("\n" + "=" * 65)
    print(f"FILE: {file_path.name}")
    print("=" * 65)

    print("Dataset type:", dataset_type)
    print("Total records:", len(df))
    print("Missing measurements:", missing_measurements)
    print("Invalid dates:", invalid_dates)
    print("Duplicate dates:", duplicate_dates)
    print("Start date:", start_date)
    print("End date:", end_date)

    if dataset_type == "AQI":

        station_values = (
            df["stations_reporting"]
            .str.strip()
        )

        non_empty = station_values[
            station_values != ""
        ]

        print(
            "Missing station reporting values:",
            (station_values == "").sum()
        )

        print(
            "Non-empty station reporting values:",
            len(non_empty)
        )

        print(
            "First 10 non-empty values:",
            non_empty.head(10).tolist()
        )

        print(
            "Last 10 non-empty values:",
            non_empty.tail(10).tolist()
        )

        print(
            "Unique reporting formats:",
            non_empty.unique()[:15].tolist()
        )

    print("Columns:", df.columns.tolist())


def main():
    """
    Profile all historical CSV files.
    """

    if not DATA_FOLDER.exists():
        raise FileNotFoundError(
            f"Historical data folder not found: {DATA_FOLDER}"
        )

    csv_files = sorted(DATA_FOLDER.glob("*.csv"))

    if not csv_files:
        raise FileNotFoundError(
            "No CSV files found in the historical data folder."
        )

    print("CITYPULSE - HISTORICAL DATA PROFILING")
    print("Data folder:", DATA_FOLDER)
    print("Total CSV files found:", len(csv_files))

    for file_path in csv_files:

        filename = file_path.name.lower()

        if filename.endswith("-daily-aqi.csv"):
            dataset_type = "AQI"

        elif "pm2.5" in filename:
            dataset_type = "PM2.5"

        elif "pm10" in filename:
            dataset_type = "PM10"

        else:
            print("Skipping unknown file:", file_path.name)
            continue

        profile_dataset(file_path, dataset_type)


if __name__ == "__main__":
    main()
