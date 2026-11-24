import argparse
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from rx.config import API_URL, BASE_URL, CATALOG_URL, RAW_DIR, SOURCE_TITLE

PAGE_SIZE = 8_000


def get_download_url(source: str, year: str, import_type: str):
    """
    Retrieves URL to download CSV from catalog at data.medicaid.gov/data.json

    Args:
        source:         target data source (sdud, nadac)
        year:           target data time period
        import_type:    csv, api

    Returns:
        url:    URL to download target data CSV

    Raises:
        ValueError: if no dataset was found by title
        ValueError: if url is None
    """
    title = SOURCE_TITLE[source] + f" {year}"  # e.g. "State Drug Utilization Data 2025"
    with httpx.Client(base_url=BASE_URL) as client:
        catalog_response = client.get(CATALOG_URL).raise_for_status().json()["dataset"]

    # CSV import
    if import_type == "csv":
        # Find dataset for source and year
        dataset = next((d for d in catalog_response if d["title"] == title), None)
        if dataset is None:
            raise ValueError(f"No dataset found for {title}")

        # Get CSV download URL for dataset
        url = next(
            (
                d["downloadURL"]
                for d in dataset["distribution"]
                if d.get("format") == "csv"
            ),
            None,
        )
        if url is None:
            raise ValueError(f"No download URL found, or no CSV exists for {title}")

    # API import
    elif import_type == "api":
        # Find identifier for source/year dataset
        identifier = next(
            (d["identifier"] for d in catalog_response if d["title"] == title), None
        )
        if identifier is None:
            raise ValueError(f"No dataset found for {title}")

        # Build full API URL
        url = f"{BASE_URL}{API_URL}/{identifier}/0"

    else:
        raise ValueError(
            f"{import_type.upper} is an invalid import type. Required: CSV or API."
        )

    print(f"{source.upper()} dataset found at: {url}")
    print(f"Downloading by {import_type.upper()}.")
    return url


def download_csv(source: str, year: str):
    """
    Retrieves and saves CSV at CSV download URL.

    Args:
        source: target data source (sdud, nadac)
        year:   target data time period

    Returns:
        out_path: filepath to saved CSV

    Raises:
        HTTPError: if GET request fails
    """
    url = get_download_url(source, year, "csv")
    today = datetime.now(timezone.utc).date().isoformat()
    out_path = RAW_DIR / source / f"download_on={today}" / f"{source}_{year}.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".csv.tmp")
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=None) as r:
            r.raise_for_status()
            with tmp_path.open("wb") as f:
                for chunk in r.iter_bytes():
                    f.write(chunk)
        tmp_path.replace(out_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    return out_path


def download_api(
    source: str,
    year: str,
    as_of_date: str | None = None,
    quarter: str | None = None,
):
    """
    Requests API and retrieves dataset at API URL.
    Gets data for a certain quarter (sdud) or as_of_date (nadac) instead of the entire dataset

    Args:
        source:     data source (sdud, nadac)
        year:       data time period
        as_of_date: NADAC dataset as of date
        quarter:    data time period

    Return:
        yields response rows
    """

    # Build queries
    if source == "nadac":
        if as_of_date is None:
            raise ValueError("as_of_date is required for NADAC API.")
        conditions = {"property": "as_of_date", "value": as_of_date, "operator": ">="}
        filename = f"{source}_{year}_asof_{as_of_date}.jsonl.gz"
    elif source == "sdud":
        if quarter is None:
            raise ValueError("quarter is required for SDUD API.")
        conditions = {"property": "quarter", "value": quarter, "operator": "="}
        filename = f"{source}_{year}_q{quarter}.jsonl.gz"
    else:
        raise ValueError(f"Source {source} is invalid. Required: sdud or nadac")

    offset = 0
    total_rows = 0
    query = {
        "limit": PAGE_SIZE,
        "offset": offset,
        "conditions": [conditions],
        "schema": False,
        "query": False,
    }

    # Settings
    url = get_download_url(source, year, "api")
    today = datetime.now(timezone.utc).date().isoformat()
    out_path = RAW_DIR / source / f"download_on={today}" / filename
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f"{out_path.name}.tmp")

    # Request API
    try:
        with (
            httpx.Client(timeout=60.0) as client,
            gzip.open(tmp_path, "wt", encoding="utf-8") as f,
        ):
            while True:
                query["offset"] = offset
                data = client.post(url, json=query).raise_for_status().json()
                rows = data["results"]

                if not rows:
                    break

                for row in rows:
                    f.write(json.dumps(row) + "\n")

                total_rows += len(rows)
                offset += len(rows)
                if offset >= data["count"]:
                    break

        if total_rows == 0:
            print(f"No rows returned for {source.upper()} {year}; skipping file write.")
            return None

        tmp_path.replace(out_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    return out_path


def get_args():
    """
    Parse and validate command-line arguments for raw data import

    Returns:
        argparse.Namespace: source, import_type, year, asofdate, quarter

    Raises:
        SystemExit: if arguments are missing or invalid
    """
    parser = argparse.ArgumentParser(description="Import raw data from CSV or API")
    parser.add_argument("source", type=str.lower)
    parser.add_argument("import_type", choices=["csv", "api"], type=str.lower)
    parser.add_argument("year")
    parser.add_argument("-a", "--asofdate")
    parser.add_argument("-q", "--quarter", choices=["1", "2", "3", "4"])

    args = parser.parse_args()

    # Validate arguments
    if args.import_type == "csv" and args.year is None:
        parser.error("year is required when importing CSV")
    elif args.import_type == "api":
        if args.year is None:
            parser.error("year is required when importing via API")
        if args.source == "sdud" and args.quarter is None:
            parser.error("quarter is required when importing SDUD via API")
        if args.source == "nadac" and args.asofdate is None:
            parser.error("as_of_date is required when importing NADAC via API")

    return args


def main():
    args = get_args()
    if args.import_type == "csv":
        download_csv(args.source, args.year)
    elif args.import_type == "api":
        download_api(
            args.source,
            args.year,
            as_of_date=args.asofdate,
            quarter=args.quarter,
        )


if __name__ == "__main__":
    main()
