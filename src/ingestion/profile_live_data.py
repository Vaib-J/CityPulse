
import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FOLDER = PROJECT_ROOT / "data" / "raw" / "live_api"


def main():

    # Find the latest saved API response
    files = sorted(RAW_FOLDER.glob("cpcb_live_*.json"))

    if not files:
        raise FileNotFoundError(
            "No saved live API JSON files found."
        )

    input_file = files[-1]

    with open(input_file, "r", encoding="utf-8") as file:
        records = json.load(file)

    df = pd.DataFrame(records)

    print("\nCITYPULSE - LIVE DATA QUALITY PROFILE")
    print("=" * 60)

    print("Source file:", input_file.name)
    print("Total records:", len(df))

    # 1. Inspect columns
    print("\nAvailable columns:")
    print(df.columns.tolist())

    # 2. Unique cities
    print("\nRecords by city:")
    print(df.groupby("city").size())

    # 3. Unique stations
    print("\nUnique stations:")
    print(df["station"].nunique())

    print("\nStations by city:")
    print(
        df.groupby("city")["station"]
        .nunique()
    )

    # 4. Pollutant distribution
    print("\nPollutant distribution:")
    print(df["pollutant_id"].value_counts(dropna=False))

    # 5. Timestamp validation
    df["last_update_parsed"] = pd.to_datetime(
        df["last_update"],
        format="%d-%m-%Y %H:%M:%S",
        errors="coerce"
    )

    print(
        "\nInvalid timestamps:",
        df["last_update_parsed"].isna().sum()
    )

    # 6. Numeric value validation
    numeric_columns = [
        "min_value",
        "max_value",
        "avg_value",
        "latitude",
        "longitude"
    ]

    print("\nNumeric field validation:")

    for column in numeric_columns:

        converted = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        invalid = (
            df[column].notna()
            & df[column].astype(str).str.strip().ne("")
            & converted.isna()
        )

        print(
            f"{column}: invalid={invalid.sum()}, "
            f"missing={converted.isna().sum()}"
        )

    # 7. Duplicate observation check
    duplicate_columns = [
        "station",
        "pollutant_id",
        "last_update"
    ]

    duplicates = df.duplicated(
        subset=duplicate_columns
    ).sum()

    print("\nDuplicate station-pollutant-time records:", duplicates)

    # 8. Sample records
    print("\nSample observations:")
    print(
        df[
            [
                "city",
                "station",
                "pollutant_id",
                "last_update",
                "avg_value"
            ]
        ].head(10).to_string(index=False)
    )
    # 9. Inspect records with unavailable numeric measurements

    measurement_columns = [
        "min_value",
        "max_value",
        "avg_value"
    ]

    numeric_data = df[measurement_columns].apply(
        pd.to_numeric,
        errors="coerce"
    )

    invalid_mask = (
        df[measurement_columns]
        .apply(lambda col: col.astype(str).str.strip().ne(""))
        & numeric_data.isna()
    ).any(axis=1)

    invalid_records = df[invalid_mask]

    print("\nRecords with invalid numeric measurements:")
    print("Total affected records:", len(invalid_records))

    if not invalid_records.empty:

        print(
            invalid_records[
                [
                    "city",
                    "station",
                    "pollutant_id",
                    "last_update",
                    "min_value",
                    "max_value",
                    "avg_value"
                ]
            ].to_string(index=False)
        )
    print("\nLive data profiling completed.")


if __name__ == "__main__":
    main()
