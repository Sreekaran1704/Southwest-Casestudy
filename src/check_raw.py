"""Sanity checks on the raw monthly Parquet files in data/raw/.

Usage:  .venv/bin/python src/check_raw.py
"""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
EXPECTED_FILES = 33
CARRIERS = ["WN", "AA", "DL", "UA"]
TOLERANCE = 0.15


def main() -> None:
    files = sorted(RAW_DIR.glob("ontime_*.parquet"))
    print(f"Files: {len(files)} (expected {EXPECTED_FILES})")
    if not files:
        return

    con = duckdb.connect()
    glob = (RAW_DIR / "ontime_*.parquet").as_posix()
    con.execute(
        f"""
        CREATE VIEW raw AS
        SELECT regexp_extract(filename, 'ontime_(\\d{{4}}_\\d{{2}})', 1) AS file_month, *
        FROM read_parquet('{glob}', filename = true, union_by_name = true)
        """
    )

    # Column types should be identical in every file.
    schemas = {}
    for f in files:
        schema = tuple(con.execute(f"DESCRIBE SELECT * FROM '{f.as_posix()}'").fetchall())
        schemas.setdefault(schema, []).append(f.name)
    if len(schemas) == 1:
        print("Schema: identical across all files")
    else:
        print(f"Schema: {len(schemas)} different schemas across files")
        for schema, names in schemas.items():
            print(f"  {len(names)} file(s), e.g. {names[0]}: "
                  + ", ".join(f"{c[0]}:{c[1]}" for c in schema))

    print("\nRows per month (all carriers, and WN / AA / DL / UA)")
    pivot = ", ".join(f"count(*) FILTER (WHERE Reporting_Airline = '{c}') AS {c}" for c in CARRIERS)
    rows = con.execute(
        f"SELECT file_month, count(*) AS total, {pivot} FROM raw GROUP BY 1 ORDER BY 1"
    ).fetchall()
    print(f"{'month':<9}{'all':>11}" + "".join(f"{c:>10}" for c in CARRIERS))
    for r in rows:
        print(f"{r[0]:<9}{r[1]:>11,}" + "".join(f"{v:>10,}" for v in r[2:]))
    total = sum(r[1] for r in rows)
    print(f"{'TOTAL':<9}{total:>11,}" + "".join(
        f"{sum(r[i + 2] for r in rows):>10,}" for i in range(len(CARRIERS))))

    # Months whose FlightDate falls outside the file's month.
    bad_dates = con.execute(
        "SELECT file_month, count(*) FROM raw "
        "WHERE strftime(CAST(FlightDate AS DATE), '%Y_%m') <> file_month GROUP BY 1"
    ).fetchall()
    if bad_dates:
        print("\nWARNING: rows with FlightDate outside their file's month:", bad_dates)

    print(f"\nMonths more than {TOLERANCE:.0%} from the median row count")
    series = {"all": [r[1] for r in rows]}
    series.update({c: [r[i + 2] for r in rows] for i, c in enumerate(CARRIERS)})
    flagged = False
    for name, counts in series.items():
        med = sorted(counts)[len(counts) // 2] if len(counts) % 2 else (
            sum(sorted(counts)[len(counts) // 2 - 1: len(counts) // 2 + 1]) / 2)
        for r, n in zip(rows, counts):
            dev = (n - med) / med if med else 0
            if abs(dev) > TOLERANCE:
                flagged = True
                print(f"  {name:<4} {r[0]}: {n:,} rows vs median {med:,.0f} ({dev:+.1%})")
    if not flagged:
        print("  none")

    print("\nMissing Tail_Number by carrier (NULL or blank)")
    tails = con.execute(
        """
        SELECT Reporting_Airline, count(*) AS n,
               count(*) FILTER (WHERE Tail_Number IS NULL OR trim(Tail_Number) = '') AS missing
        FROM raw GROUP BY 1 ORDER BY 1
        """
    ).fetchall()
    print(f"{'carrier':<9}{'rows':>12}{'missing':>10}{'share':>9}")
    for carrier, n, missing in tails:
        print(f"{carrier:<9}{n:>12,}{missing:>10,}{missing / n:>9.2%}")


if __name__ == "__main__":
    main()
