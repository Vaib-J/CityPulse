
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FOLDER = (
    PROJECT_ROOT / "data" / "raw" / "ncr_area_aqi_data"
)

cities = [
    "delhi",
    "noida",
    "ghaziabad",
    "gurugram",
    "faridabad"
]

for city in cities:

    file_path = DATA_FOLDER / f"{city}-daily-aqi.csv"

    df = pd.read_csv(
        file_path,
        skiprows=2,
        header=None,
        names=[
            "date",
            "aqi",
            "category",
            "main_pollutant",
            "stations_reporting"
        ],
        dtype=str,
        keep_default_na=False
    )

    values = df["stations_reporting"].str.strip()

    malformed = df[
        values.str.contains(r"[\r\n]", regex=True)
    ]

    print(f"\n{'=' * 60}")
    print(f"CITY: {city.upper()}")
    print("Malformed records:", len(malformed))

    for _, row in malformed.iterrows():

        print(
            "Date:", row["date"],
            "| Raw value:", repr(row["stations_reporting"])
        )
