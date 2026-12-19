#!/usr/bin/env python3
"""Ask Data Formulator one question from the command line and print the events.

Example:
    python scripts/ask.py --csv examples/sales.csv --table sales \
        --model-id global-loyal-loyal \
        --question "Bar chart of total revenue by region, and name the top region"
"""

from __future__ import annotations

import argparse
import json
import sys


import os as _os
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from dflocal.client import DataFormulatorClient, DataFormulatorError


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://127.0.0.1:5567")
    p.add_argument("--csv", required=True, help="CSV file to upload")
    p.add_argument("--table", default=None, help="table name (default: file stem)")
    p.add_argument("--model-id", required=True, help="e.g. global-loyal-loyal")
    p.add_argument("--question", required=True)
    p.add_argument("--workspace", default=None, help="reuse an existing workspace id")
    p.add_argument("--max-iterations", type=int, default=10)
    p.add_argument("--events-out", default=None, help="write raw NDJSON events to this path")
    p.add_argument("--timeout", type=int, default=900)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    client = DataFormulatorClient(args.base_url, workspace=args.workspace, timeout=args.timeout)
    try:
        if client.workspace:
            print(f"workspace: {client.workspace}")
        else:
            print(f"workspace: {client.create_workspace()}")
        up = client.upload_csv(args.csv, args.table)
        table = up.get("table_name", args.table)
        print(f"table: {table} rows={up.get('row_count')} columns={','.join(up.get('columns', []))}")

        out = open(args.events_out, "w", encoding="utf-8") if args.events_out else None
        counts: dict[str, int] = {}
        summary = None
        try:
            for ev in client.ask(args.question, table, args.model_id, args.max_iterations):
                if out:
                    out.write(json.dumps(ev.payload, ensure_ascii=False) + "\n")
                counts[ev.type] = counts.get(ev.type, 0) + 1
                if ev.type == "tool_start":
                    print(f"[tool] {ev.get('tool')}: {(ev.get('code') or ev.get('purpose') or '')[:120]}")
                elif ev.type == "tool_result":
                    status = ev.get("status")
                    print(f"[tool] {ev.get('tool')} -> {status}")
                    if status != "ok":
                        print(f"       {(ev.get('error') or '')[:200]}")
                elif ev.type == "result":
                    result = (ev.get("content") or {}).get("result") or {}
                    print(f"[chart] status={result.get('status')} id={result.get('chart_id')}")
                elif ev.type == "completion":
                    summary = (ev.get("content") or {}).get("summary")
                    print("\n" + (summary or "")[:2000])
                elif ev.type in ("error", "warning", "interact"):
                    print(f"[{ev.type}] {json.dumps(ev.payload, ensure_ascii=False)[:300]}")
        finally:
            if out:
                out.close()
        print("\nevents:", counts)
        return 0 if summary else 1
    except DataFormulatorError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
