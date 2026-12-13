
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

FILE_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "ncr_historical_air_quality.csv"
)


def main():

    df = pd.read_csv(FILE_PATH)

    print("\nCITYPULSE - FINAL DATA QUALITY AUDIT")
    print("=" * 60)

    # 1. Total records
    print("\nTotal records:", len(df))

    # 2. Unique cities
    print("Unique cities:", df["city_name"].nunique())

    # 3. Duplicate city/date records
    duplicates = df.duplicated(
        subset=["city_name", "date"]
    ).sum()

    print("Duplicate city/date records:", duplicates)

    # 4. Missing measurement counts
    measurement_columns = [
        "aqi",
        "pm25_avg_ug_m3",
        "pm10_avg_ug_m3"
    ]

    print("\nMissing measurements:")

    for column in measurement_columns:
        print(
            column,
            ":",
            df[column].isna().sum()
        )

    # 5. Source record availability
    print("\nSource record availability:")

    for column in [
        "aqi_record_present",
        "pm25_record_present",
        "pm10_record_present"
    ]:
        print(column, ":", df[column].sum())

    # 6. Malformed station reporting
    malformed = df[
        df["stations_reporting_status"] == "malformed"
    ]

    print("\nMalformed station reporting records:")
    print(len(malformed))

    if not malformed.empty:
        print(
            malformed[
                [
                    "city_name",
                    "date",
                    "stations_reporting"
                ]
            ].to_string(index=False)
        )

    # 7. Date range by city
    print("\nDate ranges:")

    print(
        df.groupby("city_name")["date"]
        .agg(["min", "max"])
    )

    # 8. City-wise record count
    print("\nRecords by city:")

    print(df.groupby("city_name").size())

    # 9. Final validation
    print("\nFINAL VALIDATION:")

    if duplicates == 0 and len(df) > 0:
        print("PASS: No duplicate city/date records.")
    else:
        print("FAIL: Duplicate or empty dataset detected.")

    print("\nAudit completed.")


if __name__ == "__main__":
    main()
