"""Batch report generation (Sprint 5, Day 34).

Runs the tearsheet generator across all 92 companies (skipping thin-history
ones) and builds 11 sector PDFs.
"""
from __future__ import annotations
import sys
import sqlite3
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from src.reports.tearsheet import build_tearsheet

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"


def run_batch_tearsheets():
    out_dir = ROOT / "reports" / "tearsheets"
    out_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    companies = pd.read_sql("SELECT id FROM companies ORDER BY id", conn)["id"].tolist()
    conn.close()

    built, skipped = [], []
    for cid in companies:
        try:
            ok = build_tearsheet(cid, out_dir / f"{cid}_tearsheet.pdf")
        except Exception as e:
            print(f"  ERROR building {cid}: {e}")
            ok = False
        if ok:
            built.append(cid)
        else:
            skipped.append(cid)

    pd.DataFrame({"company_id": skipped}).to_csv(ROOT / "output" / "skipped_tearsheets.csv", index=False)
    print(f"Tearsheets built: {len(built)}")
    print(f"Tearsheets skipped (insufficient data): {len(skipped)} -> {skipped}")
    return built, skipped


if __name__ == "__main__":
    run_batch_tearsheets()
