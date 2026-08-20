"""Portfolio Summary PDF (Sprint 5, Day 35).

One page per company, alphabetical by ticker. Top 6 KPIs with trend arrows
(up if improved YoY, down if declined, right if flat within 2%).
"""
from __future__ import annotations
import sys
import sqlite3
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"

NAVY = colors.HexColor("#1F4E78")
LIGHT_BG = colors.HexColor("#EAF1F8")
GREEN = colors.HexColor("#2E7D32")
RED = colors.HexColor("#C62828")
GREY = colors.HexColor("#757575")

styles = getSampleStyleSheet()
tile_label = ParagraphStyle("tl", parent=styles["Normal"], fontSize=9, textColor=colors.grey)
tile_value = ParagraphStyle("tv", parent=styles["Normal"], fontSize=16, textColor=NAVY, leading=18)

KPI_COLS = [
    ("return_on_equity_pct", "ROE %"), ("return_on_capital_employed_pct", "ROCE %"),
    ("net_profit_margin_pct", "NPM %"), ("debt_to_equity", "D/E"),
    ("revenue_cagr_5yr", "Rev CAGR 5yr %"), ("free_cash_flow_cr", "FCF (Cr)"),
]


def _trend_arrow(curr, prev, lower_is_better=False):
    if pd.isna(curr) or pd.isna(prev) or prev == 0:
        return ("\u2192", GREY)
    pct_change = (curr - prev) / abs(prev) * 100
    improved = (pct_change < 0) if lower_is_better else (pct_change > 0)
    if abs(pct_change) <= 2:
        return ("\u2192", GREY)
    return ("\u2191", GREEN) if improved else ("\u2193", RED)


def build_portfolio_summary(out_path: Path):
    conn = sqlite3.connect(DB_PATH)
    ratios = pd.read_sql("SELECT * FROM financial_ratios ORDER BY company_id, year", conn)
    companies = pd.read_sql("SELECT id AS company_id, company_name FROM companies", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    conn.close()

    sector_map = dict(zip(sectors["company_id"], sectors["broad_sector"]))
    company_map = dict(zip(companies["company_id"], companies["company_name"]))

    doc = SimpleDocTemplate(str(out_path), pagesize=A4,
                             topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                             leftMargin=2 * cm, rightMargin=2 * cm)
    story = []

    all_ids = sorted(companies["company_id"].tolist())
    written = 0

    for i, cid in enumerate(all_ids):
        hist = ratios[ratios["company_id"] == cid].sort_values("year")
        if hist.empty:
            continue
        latest = hist.iloc[-1]
        prev = hist.iloc[-2] if len(hist) >= 2 else None

        title_style = ParagraphStyle("t", parent=styles["Title"], textColor=colors.white, fontSize=16)
        sub_style = ParagraphStyle("s", parent=styles["Normal"], textColor=colors.white, fontSize=10)
        header = Table([[Paragraph(f"{company_map.get(cid, cid)}", title_style)],
                         [Paragraph(f"{cid}  |  {sector_map.get(cid, 'N/A')}  |  FY {latest['year']}", sub_style)]],
                        colWidths=[16 * cm])
        header.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 14),
                                     ("TOPPADDING", (0, 0), (0, 0), 10),
                                     ("BOTTOMPADDING", (1, 0), (1, 0), 10)]))
        story.append(header)
        story.append(Spacer(1, 14))

        tiles = []
        for col, label in KPI_COLS:
            curr_v = latest.get(col)
            prev_v = prev.get(col) if prev is not None else None
            lower_better = col == "debt_to_equity"
            arrow, color = _trend_arrow(curr_v, prev_v, lower_is_better=lower_better)
            value_text = "N/A" if pd.isna(curr_v) else f"{curr_v:.1f}"
            hexval = "#%02x%02x%02x" % (int(color.red * 255), int(color.green * 255), int(color.blue * 255))
            cell_content = [
                Paragraph(label, tile_label),
                Paragraph(f'{value_text} <font color="{hexval}">{arrow}</font>', tile_value),
            ]
            tiles.append(cell_content)

        row1, row2 = tiles[:3], tiles[3:]
        tile_table = Table([row1, row2], colWidths=[5.2 * cm] * 3, rowHeights=[2.1 * cm] * 2)
        tile_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.white),
            ("INNERGRID", (0, 0), (-1, -1), 3, colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(tile_table)
        story.append(Spacer(1, 10))
        story.append(Paragraph(
            "Trend arrows compare the latest year to the prior year "
            "(up = improved, down = declined, flat = within 2%). Lower D/E counts as improvement.",
            ParagraphStyle("note", parent=styles["Normal"], fontSize=7, textColor=colors.grey)))

        written += 1
        if i < len(all_ids) - 1:
            story.append(PageBreak())

    doc.build(story)
    return written


if __name__ == "__main__":
    out_dir = ROOT / "reports" / "portfolio"
    out_dir.mkdir(parents=True, exist_ok=True)
    n = build_portfolio_summary(out_dir / "portfolio_summary.pdf")
    print(f"Portfolio summary built: {n} company pages")
