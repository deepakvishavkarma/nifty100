"""Cash Flow Intelligence orchestrator (Sprint 5, Day 31).

Classifies every company by CFO quality, CapEx intensity, distress/
deleveraging signals, and produces output/cashflow_intelligence.xlsx +
output/distress_alerts.csv. Reuses the pure formula functions defined in
src/analytics/cashflow_kpis.py (Sprint 2, Day 11) rather than redefining them.
"""
from __future__ import annotations
import sys
import sqlite3
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from src.analytics.cagr import cagr_over_window
from src.analytics.cashflow_kpis import cfo_quality_label, capex_category as capex_label

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"
OUT_DIR = ROOT / "output"

RED = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
GREEN = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF")
BODY_FONT = Font(name="Arial", size=10)


def build_intelligence_table() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    cf = pd.read_sql("SELECT * FROM cashflow ORDER BY company_id, year", conn)
    pl = pd.read_sql("SELECT company_id, year, net_profit, sales, operating_profit FROM profitandloss "
                      "ORDER BY company_id, year", conn)
    bs = pd.read_sql("SELECT company_id, year, borrowings FROM balancesheet ORDER BY company_id, year", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    alloc_path = OUT_DIR / "capital_allocation.csv"
    alloc = pd.read_csv(alloc_path) if alloc_path.exists() else None
    conn.close()

    sector_map = dict(zip(sectors["company_id"], sectors["broad_sector"]))
    rows = []

    for cid, cdf in cf.groupby("company_id"):
        cdf = cdf.sort_values("year").reset_index(drop=True)
        pdf = pl[pl["company_id"] == cid].sort_values("year").reset_index(drop=True)
        bdf = bs[bs["company_id"] == cid].sort_values("year").reset_index(drop=True)
        merged = cdf.merge(pdf, on=["company_id", "year"], how="left").merge(bdf, on=["company_id", "year"], how="left")
        if merged.empty:
            continue

        merged["fcf"] = merged["operating_activity"] + merged["investing_activity"]
        merged["cfo_pat"] = merged.apply(
            lambda r: r["operating_activity"] / r["net_profit"]
            if pd.notna(r["net_profit"]) and r["net_profit"] != 0 and pd.notna(r["operating_activity"])
            else None, axis=1)

        last5_ratio = merged["cfo_pat"].tail(5).dropna()
        cfo_score = last5_ratio.mean() if len(last5_ratio) else None

        latest = merged.iloc[-1]
        capex_int = (abs(latest["investing_activity"]) / latest["sales"] * 100
                     if pd.notna(latest["investing_activity"]) and pd.notna(latest["sales"]) and latest["sales"]
                     else None)

        fcf_series = list(zip(merged["year"], merged["fcf"]))
        fcf_cagr_5yr, _ = cagr_over_window(fcf_series, 5)

        fcf_conv = (latest["fcf"] / latest["operating_profit"] * 100
                    if pd.notna(latest["fcf"]) and pd.notna(latest["operating_profit"]) and latest["operating_profit"]
                    else None)

        # Distress: CFO < 0 AND CFF > 0 in latest year
        distress = bool(pd.notna(latest["operating_activity"]) and pd.notna(latest["financing_activity"])
                         and latest["operating_activity"] < 0 and latest["financing_activity"] > 0)

        # Deleveraging: CFF < 0 AND borrowings declining YoY
        deleveraging = False
        if len(merged) >= 2:
            prev, curr = merged.iloc[-2], merged.iloc[-1]
            if pd.notna(curr["financing_activity"]) and curr["financing_activity"] < 0 \
                    and pd.notna(prev["borrowings"]) and pd.notna(curr["borrowings"]) \
                    and curr["borrowings"] < prev["borrowings"]:
                deleveraging = True

        pattern_label = None
        if alloc is not None:
            arow = alloc[(alloc["company_id"] == cid) & (alloc["year"] == latest["year"])]
            if len(arow):
                pattern_label = arow["pattern_label"].iloc[0]

        rows.append({
            "company_id": cid, "sector": sector_map.get(cid),
            "cfo_quality_score": round(cfo_score, 2) if cfo_score is not None else None,
            "cfo_quality_label": cfo_quality_label(cfo_score),
            "capex_intensity_pct": round(capex_int, 2) if capex_int is not None else None,
            "capex_label": capex_label(capex_int),
            "fcf_cagr_5yr": round(fcf_cagr_5yr, 2) if fcf_cagr_5yr is not None else None,
            "fcf_conversion_pct": round(fcf_conv, 2) if fcf_conv is not None else None,
            "distress_flag": distress,
            "deleveraging_flag": deleveraging,
            "capital_allocation_label": pattern_label,
            "_latest_cfo": latest["operating_activity"], "_latest_cff": latest["financing_activity"],
            "_latest_net_profit": latest["net_profit"], "_latest_year": latest["year"],
        })

    return pd.DataFrame(rows)


def export_xlsx(df: pd.DataFrame, out_path: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Cash Flow Intelligence"

    display_cols = ["company_id", "sector", "cfo_quality_score", "cfo_quality_label",
                     "capex_intensity_pct", "capex_label", "fcf_cagr_5yr", "fcf_conversion_pct",
                     "distress_flag", "deleveraging_flag", "capital_allocation_label"]
    labels = {"company_id": "Ticker", "sector": "Sector", "cfo_quality_score": "CFO/PAT Score",
              "cfo_quality_label": "CFO Quality", "capex_intensity_pct": "CapEx Intensity %",
              "capex_label": "CapEx Category", "fcf_cagr_5yr": "FCF CAGR 5yr %",
              "fcf_conversion_pct": "FCF Conversion %", "distress_flag": "Distress?",
              "deleveraging_flag": "Deleveraging?", "capital_allocation_label": "Capital Allocation"}

    for c, col in enumerate(display_cols, start=1):
        cell = ws.cell(row=1, column=c, value=labels[col])
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")

    for r, (_, row) in enumerate(df.sort_values("company_id").iterrows(), start=2):
        for c, col in enumerate(display_cols, start=1):
            value = row.get(col)
            if isinstance(value, bool):
                value = "Yes" if value else "No"
            elif isinstance(value, float) and pd.isna(value):
                value = None
            cell = ws.cell(row=r, column=c, value=value)
            cell.font = BODY_FONT
            if col == "distress_flag" and value == "Yes":
                cell.fill = RED
            if col == "deleveraging_flag" and value == "Yes":
                cell.fill = GREEN

    for c, col in enumerate(display_cols, start=1):
        ws.column_dimensions[get_column_letter(c)].width = max(len(labels[col]) + 2, 14)
    ws.freeze_panes = "A2"
    wb.save(out_path)


def export_distress_alerts(df: pd.DataFrame, out_path: Path):
    alerts = df[df["distress_flag"] == True].copy()  # noqa: E712
    alerts_export = alerts[["company_id", "sector", "_latest_year", "_latest_cfo", "_latest_cff", "_latest_net_profit"]]
    alerts_export = alerts_export.rename(columns={
        "_latest_year": "year", "_latest_cfo": "cfo", "_latest_cff": "cff", "_latest_net_profit": "net_profit",
    })
    alerts_export.to_csv(out_path, index=False)
    return alerts_export


def main():
    OUT_DIR.mkdir(exist_ok=True)
    df = build_intelligence_table()
    export_xlsx(df, OUT_DIR / "cashflow_intelligence.xlsx")
    alerts = export_distress_alerts(df, OUT_DIR / "distress_alerts.csv")
    print(f"cashflow_intelligence.xlsx: {len(df)} rows")
    print(f"distress_alerts.csv: {len(alerts)} rows")
    print(df["cfo_quality_label"].value_counts())
    print(df["capex_label"].value_counts())
    return df


if __name__ == "__main__":
    main()
