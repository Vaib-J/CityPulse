
import os
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv
import json
from datetime import datetime

# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load environment variables from project root
load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("DATA_GOV_API_KEY")
RESOURCE_ID = os.getenv("DATA_GOV_RESOURCE_ID")

BASE_URL = (
    f"https://api.data.gov.in/resource/{RESOURCE_ID}"
)

# Keep limit at 10 during testing
REQUEST_LIMIT = 10

CITIES = [
    "Delhi",
    "Noida",
    "Ghaziabad",
    "Gurugram",
    "Faridabad"
]


# ==================================================
# 2. CONFIGURE HTTP SESSION AND RETRIES
# ==================================================

def create_session():

    retry_strategy = Retry(
        total=3,
        connect=3,
        read=3,
        status=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True
    )

    adapter = HTTPAdapter(
        max_retries=retry_strategy
    )

    session = requests.Session()

    session.mount("https://", adapter)
    session.mount("http://", adapter)

    session.headers.update({
        "User-Agent": "CityPulse-AirQuality-Analytics/1.0",
        "Accept": "application/json"
    })

    return session


session = create_session()


# ==================================================
# 3. VALIDATE API CONFIGURATION
# ==================================================

def validate_configuration():

    if not API_KEY:
        raise ValueError(
            "DATA_GOV_API_KEY is missing from .env"
        )

    if not RESOURCE_ID:
        raise ValueError(
            "DATA_GOV_RESOURCE_ID is missing from .env"
        )

    if API_KEY == RESOURCE_ID:
        raise ValueError(
            "API key and resource ID must be different."
        )


# ==================================================
# 4. FETCH DATA FOR ONE CITY
# ==================================================

def fetch_city_data(city):

    params = {
        "api-key": API_KEY,
        "format": "json",
        "limit": REQUEST_LIMIT,
        "filters[city]": city
    }

    print(f"\nFetching data for {city}...")

    try:

        response = session.get(
            BASE_URL,
            params=params,
            timeout=(10, 60)
        )

        # Avoid printing response URLs because they
        # contain the API key.
        if response.status_code != 200:
            raise RuntimeError(
                f"API returned HTTP {response.status_code}"
            )

        try:
            data = response.json()

        except requests.exceptions.JSONDecodeError:
            raise RuntimeError(
                "API returned an invalid JSON response."
            )

        records = data.get("records", [])

        if not isinstance(records, list):
            raise RuntimeError(
                "Unexpected API response structure."
            )

        print("Records fetched:", len(records))

        return records

    except requests.exceptions.Timeout:
        print(f"Request timed out for {city}.")

    except requests.exceptions.ConnectionError:
        print(f"Connection failed for {city}.")

    except requests.exceptions.RequestException:
        print(f"HTTP request failed for {city}.")

    except RuntimeError as error:
        print(f"API error for {city}: {error}")

    return []


# ==================================================
# 5. EXTRACT DATA FROM ALL FIVE CITIES
# ==================================================

def main():

    validate_configuration()

    all_records = []

    successful_cities = 0
    failed_cities = 0

    print("=" * 55)
    print("CITYPULSE - LIVE AIR QUALITY DATA EXTRACTION")
    print("=" * 55)

    for city in CITIES:

        records = fetch_city_data(city)

        if records:
            all_records.extend(records)
            successful_cities += 1

        else:
            failed_cities += 1

        # Pause between city requests
        time.sleep(2)
    # Save original API response
    RAW_OUTPUT_FOLDER = (
        PROJECT_ROOT / "data" / "raw" / "live_api"
    )

    RAW_OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = (
        RAW_OUTPUT_FOLDER
        / f"cpcb_live_{timestamp}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(
            all_records,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nRaw API data saved:", output_file)
    # ==================================================
    # 6. EXTRACTION SUMMARY
    # ==================================================

    print("\n" + "=" * 55)
    print("LIVE API EXTRACTION SUMMARY")
    print("=" * 55)

    print("Cities processed:", len(CITIES))
    print("Successful cities:", successful_cities)
    print("Failed or empty cities:", failed_cities)
    print("Total records fetched:", len(all_records))

    if all_records:

        print("\nSample API record:")

        sample = all_records[0]

        for key, value in sample.items():
            print(f"{key}: {value}")

    else:
        print("\nNo records were retrieved.")

    print("\nExtraction process completed.")


# ==================================================
# 7. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":

    try:
        main()

    finally:
        session.close()
