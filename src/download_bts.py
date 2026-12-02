"""Download BTS Reporting Carrier On-Time Performance data, one month at a time.

For each month from January 2024 to September 2026:
  1. download the BTS pre-zipped monthly file,
  2. extract the CSV,
  3. keep the study columns (all carriers) and write data/raw/ontime_YYYY_MM.parquet with DuckDB,
  4. delete the zip and CSV.

Months whose Parquet file already exists are skipped. If a download fails, the script
stops rather than trying other URLs.

Usage:  .venv/bin/python src/download_bts.py
"""

import csv
import shutil
import sys
import time
import zipfile
from pathlib import Path

import duckdb
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
TMP_DIR = RAW_DIR / "_tmp"

URL = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"
)

START = (2024, 1)
END = (2026, 9)

COLUMNS = [
    "FlightDate", "Reporting_Airline", "Tail_Number", "Origin", "Dest",
    "CRSDepTime", "DepTime", "DepDelay", "CRSArrTime", "ArrTime", "ArrDelay",
    "Cancelled", "Diverted", "CRSElapsedTime", "CarrierDelay", "WeatherDelay",
    "NASDelay", "LateAircraftDelay", "SecurityDelay",
]


def months(start, end):
    year, month = start
    while (year, month) <= end:
        yield year, month
        month += 1
        if month > 12:
            year, month = year + 1, 1


def download(url: str, dest: Path, attempts: int = 3) -> None:
    """Download url to dest. Network errors (timeouts, dropped connections) are retried
    on the same URL; an HTTP error status stops immediately."""
    part = dest.with_suffix(".part")
    for attempt in range(1, attempts + 1):
        try:
            with requests.get(url, stream=True, timeout=300) as r:
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code} for {url}")
                with open(part, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
            part.rename(dest)
            return
        except requests.RequestException as exc:
            part.unlink(missing_ok=True)
            if attempt == attempts:
                raise
            print(f"  network error ({exc}); retrying ({attempt}/{attempts - 1})")
            time.sleep(10 * attempt)


def extract_csv(zip_path: Path, dest: Path) -> None:
    """Extract the single data CSV from the zip to a fixed path (never trusts member paths)."""
    with zipfile.ZipFile(zip_path) as zf:
        members = [m for m in zf.namelist() if m.lower().endswith(".csv")]
        if len(members) != 1:
            raise RuntimeError(f"Expected 1 CSV in {zip_path.name}, found {members}")
        with zf.open(members[0]) as src, open(dest, "wb") as out:
            shutil.copyfileobj(src, out)


def match_columns(csv_path: Path) -> dict[str, str]:
    """Map each requested column to its exact name in the file header.

    Exact matches are used as-is. A name that matches only ignoring case is used
    and reported. A missing column stops the script.
    """
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
    by_lower = {h.strip().lower(): h for h in header}
    mapping, problems = {}, []
    for col in COLUMNS:
        if col in header:
            mapping[col] = col
        elif col.lower() in by_lower:
            mapping[col] = by_lower[col.lower()]
            print(f"  NOTE: column '{col}' is named '{mapping[col]}' in the file")
        else:
            problems.append(col)
    if problems:
        raise RuntimeError(f"Columns not found in header: {problems}")
    return mapping


def to_parquet(csv_path: Path, mapping: dict[str, str], out_path: Path) -> int:
    select = ", ".join(f'"{src}" AS "{col}"' for col, src in mapping.items())
    tmp_out = out_path.with_suffix(".parquet.tmp")
    con = duckdb.connect()
    con.execute(
        f"""
        COPY (
            SELECT {select}
            FROM read_csv(?, header = true, sample_size = -1)
        ) TO '{tmp_out.as_posix()}' (FORMAT parquet, COMPRESSION zstd)
        """,
        [str(csv_path)],
    )
    n = con.execute("SELECT count(*) FROM read_parquet(?)", [str(tmp_out)]).fetchone()[0]
    con.close()
    tmp_out.rename(out_path)
    return n


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    for year, month in months(START, END):
        out_path = RAW_DIR / f"ontime_{year}_{month:02d}.parquet"
        if out_path.exists():
            print(f"{year}-{month:02d}: already downloaded, skipping")
            continue

        url = URL.format(year=year, month=month)
        zip_path = TMP_DIR / f"{year}_{month:02d}.zip"
        csv_path = TMP_DIR / f"{year}_{month:02d}.csv"
        print(f"{year}-{month:02d}: downloading {url}")
        try:
            download(url, zip_path)
            extract_csv(zip_path, csv_path)
            mapping = match_columns(csv_path)
            n = to_parquet(csv_path, mapping, out_path)
            print(f"{year}-{month:02d}: wrote {out_path.name} ({n:,} rows)")
        except Exception as exc:  # stop on the first failure, as specified
            print(f"\nSTOPPED at {year}-{month:02d}: {exc}", file=sys.stderr)
            return 1
        finally:
            for p in (zip_path, zip_path.with_suffix(".part"), csv_path):
                p.unlink(missing_ok=True)

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
