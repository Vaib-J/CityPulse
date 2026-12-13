
import sys
import subprocess
from pathlib import Path
from datetime import datetime


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FOLDER = PROJECT_ROOT / "data" / "raw" / "live_api"

PROCESSED_FOLDER = PROJECT_ROOT / "data" / "processed"

FETCH_SCRIPT = (
    PROJECT_ROOT / "src" / "ingestion" / "fetch_live_data.py"
)

TRANSFORM_SCRIPT = (
    PROJECT_ROOT / "src" / "transformation"
    / "transform_live_data.py"
)

LOAD_SCRIPT = (
    PROJECT_ROOT / "src" / "database" / "load_live_data.py"
)

EXPECTED_CITIES = {
    "Delhi",
    "Noida",
    "Ghaziabad",
    "Gurugram",
    "Faridabad"
}


# ==================================================
# 2. PIPELINE LOGGING
# ==================================================

def log(message):

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    print(f"[{timestamp}] {message}", flush=True)


# ==================================================
# 3. RUN A PIPELINE STAGE
# ==================================================

def run_stage(stage_name, script_path):

    log("=" * 60)
    log(f"STARTING STAGE: {stage_name}")
    log("=" * 60)

    if not script_path.exists():
        raise FileNotFoundError(
            f"Script not found: {script_path}"
        )

    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=PROJECT_ROOT,
        check=False
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{stage_name} failed with exit code "
            f"{result.returncode}"
        )

    log(f"STAGE COMPLETED: {stage_name}")


# ==================================================
# 4. VERIFY FRESH RAW API DATA
# ==================================================

def verify_raw_data(start_time_ns):

    files = list(RAW_FOLDER.glob("cpcb_live_*.json"))

    if not files:
        raise FileNotFoundError(
            "No raw API JSON file was generated."
        )

    latest_file = max(
        files,
        key=lambda file: file.stat().st_mtime_ns
    )

    if latest_file.stat().st_mtime_ns < start_time_ns:
        raise RuntimeError(
            "Extraction did not generate a fresh JSON file. "
            "Stopping to prevent loading stale data."
        )

    import json

    with open(latest_file, "r", encoding="utf-8") as file:
        records = json.load(file)

    if not records:
        raise RuntimeError(
            "The latest API response contains no records."
        )

    actual_cities = {
        record.get("city")
        for record in records
        if record.get("city")
    }

    missing_cities = EXPECTED_CITIES - actual_cities

    if missing_cities:
        raise RuntimeError(
            f"Incomplete city coverage. Missing: "
            f"{sorted(missing_cities)}"
        )

    log(f"Raw records verified: {len(records)}")
    log(f"Cities verified: {len(actual_cities)}")
    log(f"Raw source: {latest_file.name}")


# ==================================================
# 5. VERIFY FRESH TRANSFORMED FILES
# ==================================================

def verify_processed_files(start_time_ns):

    required_files = [
        PROCESSED_FOLDER / "live_stations.csv",
        PROCESSED_FOLDER / "live_observations.csv"
    ]

    for file_path in required_files:

        if not file_path.exists():
            raise FileNotFoundError(
                f"Processed file not generated: {file_path.name}"
            )

        if file_path.stat().st_mtime_ns < start_time_ns:
            raise RuntimeError(
                f"Stale processed file detected: {file_path.name}"
            )

    log("Both processed CSV files are fresh.")


# ==================================================
# 6. MAIN PIPELINE ORCHESTRATION
# ==================================================

def main():

    pipeline_start = datetime.now()

    pipeline_start_ns = (
        Path(__file__).stat().st_mtime_ns
    )

    # Use current system time for freshness checks.
    import time
    pipeline_start_ns = time.time_ns()

    print("\n" + "=" * 60)
    print("CITYPULSE - AUTOMATED LIVE ETL PIPELINE")
    print("=" * 60)

    log(f"Project root: {PROJECT_ROOT}")
    log(f"Pipeline started: {pipeline_start}")

    try:

        # Stage 1: Extract
        run_stage(
            "LIVE DATA EXTRACTION",
            FETCH_SCRIPT
        )

        # Verify newly extracted data
        verify_raw_data(pipeline_start_ns)

        # Stage 2: Transform
        run_stage(
            "LIVE DATA TRANSFORMATION",
            TRANSFORM_SCRIPT
        )

        # Verify newly transformed files
        verify_processed_files(pipeline_start_ns)

        # Stage 3: Load
        run_stage(
            "MYSQL DATA LOADING",
            LOAD_SCRIPT
        )

        # Pipeline success
        pipeline_end = datetime.now()

        duration = (
            pipeline_end - pipeline_start
        ).total_seconds()

        print("\n" + "=" * 60)
        print("CITYPULSE PIPELINE COMPLETED SUCCESSFULLY")
        print("=" * 60)

        log(f"Pipeline finished: {pipeline_end}")
        log(f"Total execution time: {duration:.2f} seconds")

    except Exception as error:

        print("\n" + "=" * 60)
        print("CITYPULSE PIPELINE FAILED")
        print("=" * 60)

        log(f"Error: {error}")
        log("Remaining pipeline stages were skipped.")

        raise


# ==================================================
# 7. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
