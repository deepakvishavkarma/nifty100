"""Analysis text parser (Sprint 5, Day 29).

Parses the free-text growth-metric fields in analysis.xlsx (loaded into the
`analysis` table in Sprint 1) using the spec's regex, and cross-validates
against the Ratio Engine's own computed CAGR values.
"""
from __future__ import annotations
import re
import sys
import sqlite3
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"
OUT_DIR = ROOT / "output"

PATTERN = re.compile(r"(\d+)\s*Years?:?\s*([\d.]+)%")

FIELD_METRIC_MAP = {
    "compounded_sales_growth": "revenue_cagr",
    "compounded_profit_growth": "pat_cagr",
    "stock_price_cagr": "stock_price_cagr",
    "roe": "roe",
}

# Maps a parsed period to the closest Ratio-Engine CAGR window for cross-validation
PERIOD_TO_WINDOW = {3: 3, 5: 5, 10: 10}
METRIC_TO_RATIO_COLUMN = {
    "revenue_cagr": "revenue_cagr_{w}yr",
    "pat_cagr": "pat_cagr_{w}yr",
}


def parse_analysis_text(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (parsed_df, failures_df)."""
    parsed_rows = []
    failure_rows = []

    for _, row in df.iterrows():
        cid = row["company_id"]
        for field, metric_type in FIELD_METRIC_MAP.items():
            raw_text = row.get(field)
            if pd.isna(raw_text) or not str(raw_text).strip():
                continue
            match = PATTERN.search(str(raw_text))
            if match:
                period, value = int(match.group(1)), float(match.group(2))
                parsed_rows.append({
                    "company_id": cid, "metric_type": metric_type,
                    "period_years": period, "value_pct": value,
                })
            else:
                failure_rows.append({
                    "company_id": cid, "field": field, "raw_text": str(raw_text).strip(),
                })

    return pd.DataFrame(parsed_rows), pd.DataFrame(failure_rows)


def cross_validate(parsed_df: pd.DataFrame, conn) -> pd.DataFrame:
    """Compare parsed analysis.xlsx CAGR vs Ratio Engine computed CAGR.
    Flags divergence > 5 percentage points."""
    if parsed_df.empty:
        return pd.DataFrame(columns=["company_id", "metric_type", "period_years",
                                      "parsed_value", "engine_value", "diff_pp", "flag"])

    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    latest_by_company = ratios.sort_values("year").groupby("company_id").tail(1).set_index("company_id")

    rows = []
    for _, prow in parsed_df.iterrows():
        metric, period = prow["metric_type"], prow["period_years"]
        if metric not in METRIC_TO_RATIO_COLUMN or period not in PERIOD_TO_WINDOW:
            continue
        col = METRIC_TO_RATIO_COLUMN[metric].format(w=PERIOD_TO_WINDOW[period])
        cid = prow["company_id"]
        if cid not in latest_by_company.index or col not in latest_by_company.columns:
            continue
        engine_value = latest_by_company.loc[cid, col]
        if pd.isna(engine_value):
            continue
        diff = abs(prow["value_pct"] - engine_value)
        rows.append({
            "company_id": cid, "metric_type": metric, "period_years": period,
            "parsed_value": prow["value_pct"], "engine_value": round(float(engine_value), 2),
            "diff_pp": round(diff, 2), "flag": "DIVERGENT" if diff > 5 else "OK",
        })
    return pd.DataFrame(rows)


def main():
    OUT_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    analysis = pd.read_sql("SELECT * FROM analysis", conn)

    parsed_df, failures_df = parse_analysis_text(analysis)
    parsed_df.to_csv(OUT_DIR / "analysis_parsed.csv", index=False)
    failures_df.to_csv(OUT_DIR / "parse_failures.csv", index=False)

    cross_val = cross_validate(parsed_df, conn)
    cross_val.to_csv(OUT_DIR / "cross_validation.csv", index=False)

    conn.close()
    print(f"analysis_parsed.csv: {len(parsed_df)} rows")
    print(f"parse_failures.csv: {len(failures_df)} rows")
    print(f"cross_validation.csv: {len(cross_val)} rows, "
          f"{(cross_val['flag'] == 'DIVERGENT').sum() if len(cross_val) else 0} divergent")


if __name__ == "__main__":
    main()
