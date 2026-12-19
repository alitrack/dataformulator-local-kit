#!/usr/bin/env python3
"""DuckDB aggregation benchmark used in the README numbers.

    python scripts/bench_duckdb.py --rows 20000000

Writes a ZSTD parquet file, then times a grouped aggregation. Numbers depend on
cores and disk; report the host you measured on.
"""

from __future__ import annotations

import argparse
import os
import tempfile
import time


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rows", type=int, default=20_000_000)
    p.add_argument("--path", default=None, help="parquet output path (default: temp dir)")
    p.add_argument("--runs", type=int, default=3)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    import duckdb

    path = args.path or os.path.join(tempfile.mkdtemp(prefix="dflocal-bench-"), "big.parquet")
    con = duckdb.connect()
    started = time.time()
    con.execute(
        f"""COPY (
              SELECT 'R' || (i % 8)::VARCHAR AS region,
                     '2026-' || lpad((i % 12 + 1)::VARCHAR, 2, '0') AS month,
                     (i * 37 % 100000) / 100.0 AS revenue,
                     (i % 500)::INTEGER AS orders,
                     (i % 100000)::BIGINT AS customer_id
              FROM range({args.rows}) t(i)
            ) TO '{path}' (FORMAT PARQUET, COMPRESSION ZSTD)"""
    )
    print(f"write: {time.time() - started:.2f}s file={os.path.getsize(path) / 1e6:.1f}MB rows={args.rows}")

    reader = duckdb.connect()
    for i in range(args.runs):
        started = time.time()
        rows = reader.execute(
            f"SELECT region, sum(revenue) s, count(*) c FROM read_parquet('{path}') GROUP BY region ORDER BY s DESC"
        ).fetchall()
        print(f"group-by run {i}: {time.time() - started:.3f}s rows={len(rows)} top={rows[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
