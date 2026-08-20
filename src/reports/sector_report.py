"""Sector report generator (Sprint 5, Day 34).

11 PDFs — one per broad_sector: sector summary page with median KPIs,
followed by a table of all companies in the sector with 8 metrics each.
"""
from __future__ import annotations
import sys
import sqlite3
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"

NAVY = colors.HexColor("#1F4E78")
LIGHT_BG = colors.HexColor("#EAF1F8")

styles = getSampleStyleSheet()
cell_style = ParagraphStyle("cell", parent=styles["Normal"], fontSize=7, leading=9, wordWrap="CJK")
header_cell_style = ParagraphStyle("hcell", parent=styles["Normal"], fontSize=7, leading=9,
                                    textColor=colors.white, wordWrap="CJK")

METRIC_COLS = [
    ("return_on_equity_pct", "ROE %"), ("return_on_capital_employed_pct", "ROCE %"),
    ("net_profit_margin_pct", "NPM %"), ("debt_to_equity", "D/E"),
    ("free_cash_flow_cr", "FCF (Cr)"), ("revenue_cagr_5yr", "Rev CAGR 5yr %"),
    ("pat_cagr_5yr", "PAT CAGR 5yr %"), ("interest_coverage", "ICR"),
]


def _load_sector_universe() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    year_counts = ratios["year"].value_counts()
    ref_year = year_counts[year_counts >= year_counts.max() * 0.5].index.max()
    latest = ratios[ratios["year"] == ref_year]
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)
    conn.close()
    df = latest.merge(sectors, on="company_id", how="left").merge(companies, on="company_id", how="left")
    return df, ref_year


def build_sector_pdf(sector_name: str, sector_df: pd.DataFrame, ref_year: str, out_path: Path):
    doc = SimpleDocTemplate(str(out_path), pagesize=landscape(A4),
                             topMargin=1.2 * cm, bottomMargin=1.2 * cm,
                             leftMargin=1.5 * cm, rightMargin=1.5 * cm)
    story = []

    title_style = ParagraphStyle("title", parent=styles["Title"], textColor=colors.white, fontSize=18)
    sub_style = ParagraphStyle("sub", parent=styles["Normal"], textColor=colors.white, fontSize=10)
    header = Table([[Paragraph(f"{sector_name} — Sector Report", title_style)],
                     [Paragraph(f"{len(sector_df)} companies | FY {ref_year}", sub_style)]],
                    colWidths=[25 * cm])
    header.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 14),
                                 ("TOPPADDING", (0, 0), (0, 0), 10),
                                 ("BOTTOMPADDING", (1, 0), (1, 0), 10)]))
    story.append(header)
    story.append(Spacer(1, 12))

    # Median KPI summary
    story.append(Paragraph("Sector Median KPIs", styles["Heading3"]))
    median_row = ["Median"] + [
        (f"{sector_df[c].median():.2f}" if pd.notna(sector_df[c].median()) else "N/A") for c, _ in METRIC_COLS
    ]
    median_table = Table([["Metric"] + [lbl for _, lbl in METRIC_COLS], median_row],
                          colWidths=[3.5 * cm] + [2.6 * cm] * len(METRIC_COLS))
    median_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, 1), LIGHT_BG),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]))
    story.append(median_table)
    story.append(Spacer(1, 16))

    # Company list with 8 metrics each
    story.append(Paragraph("Companies in Sector", styles["Heading3"]))
    header_row = [Paragraph("Ticker", header_cell_style), Paragraph("Company", header_cell_style)] + \
                 [Paragraph(lbl, header_cell_style) for _, lbl in METRIC_COLS]
    data_rows = [header_row]
    for _, row in sector_df.sort_values("company_id").iterrows():
        cells = [Paragraph(row["company_id"], cell_style), Paragraph(str(row["company_name"])[:28], cell_style)]
        for col, _ in METRIC_COLS:
            v = row.get(col)
            cells.append(Paragraph("N/A" if pd.isna(v) else f"{v:.1f}", cell_style))
        data_rows.append(cells)

    col_widths = [2 * cm, 4 * cm] + [2.3 * cm] * len(METRIC_COLS)
    company_table = Table(data_rows, colWidths=col_widths, repeatRows=1)
    company_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(company_table)

    doc.build(story)


def run_batch_sector_reports():
    out_dir = ROOT / "reports" / "sector"
    out_dir.mkdir(parents=True, exist_ok=True)
    universe, ref_year = _load_sector_universe()

    built = []
    for sector_name, sector_df in universe.groupby("broad_sector"):
        if pd.isna(sector_name):
            continue
        safe_name = str(sector_name).replace("/", "-").replace(" ", "_")
        out_path = out_dir / f"{safe_name}_report.pdf"
        build_sector_pdf(sector_name, sector_df, ref_year, out_path)
        built.append(sector_name)
        print(f"  {sector_name}: {len(sector_df)} companies -> {out_path.name}")

    print(f"\nSector PDFs built: {len(built)} / 11")
    return built


if __name__ == "__main__":
    run_batch_sector_reports()
