"""2-page company tearsheet generator (Sprint 5, Day 33).

Page 1: navy header, 6 KPI tiles, 10yr Revenue/Net Profit bars, ROE/ROCE dual-axis line.
Page 2: Balance Sheet composition stacked bar, CF waterfall, Pros/Cons, Capital Allocation badge.
"""
from __future__ import annotations
import io
import sys
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                 Image, PageBreak, KeepTogether)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"

NAVY = colors.HexColor("#1F4E78")
LIGHT_BG = colors.HexColor("#EAF1F8")
GREEN = colors.HexColor("#2E7D32")
RED = colors.HexColor("#C62828")
GOLD = colors.HexColor("#B8860B")

styles = getSampleStyleSheet()
style_normal = ParagraphStyle("wrap", parent=styles["Normal"], fontSize=8, leading=10, wordWrap="CJK")
style_pro = ParagraphStyle("pro", parent=style_normal, textColor=GREEN)
style_con = ParagraphStyle("con", parent=style_normal, textColor=RED)
style_tile_label = ParagraphStyle("tile_label", parent=styles["Normal"], fontSize=8, textColor=colors.grey)
style_tile_value = ParagraphStyle("tile_value", parent=styles["Normal"], fontSize=14, textColor=NAVY, leading=16)


def _load_company_data(cid: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    company = pd.read_sql("SELECT * FROM companies WHERE id=?", conn, params=[cid]).iloc[0]
    sector_row = pd.read_sql("SELECT * FROM sectors WHERE company_id=?", conn, params=[cid])
    sector = sector_row.iloc[0]["broad_sector"] if len(sector_row) else "N/A"
    ratios = pd.read_sql("SELECT * FROM financial_ratios WHERE company_id=? ORDER BY year", conn, params=[cid])
    pl = pd.read_sql("SELECT * FROM profitandloss WHERE company_id=? ORDER BY year", conn, params=[cid])
    bs = pd.read_sql("SELECT * FROM balancesheet WHERE company_id=? ORDER BY year", conn, params=[cid])
    cf = pd.read_sql("SELECT * FROM cashflow WHERE company_id=? ORDER BY year", conn, params=[cid])
    pc = pd.read_csv(ROOT / "output" / "pros_cons_generated.csv")
    pc = pc[pc["company_id"] == cid]
    alloc = pd.read_csv(ROOT / "output" / "capital_allocation.csv")
    alloc_row = alloc[alloc["company_id"] == cid].sort_values("year").tail(1)
    conn.close()
    return {"company": company, "sector": sector, "ratios": ratios, "pl": pl, "bs": bs,
            "cf": cf, "pros_cons": pc, "alloc": alloc_row}


def _fig_to_image(fig, width_cm=17, height_cm=6.5):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width_cm * cm, height=height_cm * cm)


def _revenue_profit_chart(pl: pd.DataFrame):
    d = pl.tail(10)
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    x = range(len(d))
    ax.bar([i - 0.2 for i in x], d["sales"], width=0.4, label="Revenue", color="#1F4E78")
    ax.bar([i + 0.2 for i in x], d["net_profit"], width=0.4, label="Net Profit", color="#5B9BD5")
    ax.set_xticks(list(x))
    ax.set_xticklabels(d["year"], fontsize=7, rotation=45)
    ax.set_title("Revenue & Net Profit (10yr, Cr)", fontsize=9)
    ax.legend(fontsize=7)
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    return _fig_to_image(fig, width_cm=8.3, height_cm=5)


def _roe_roce_chart(ratios: pd.DataFrame):
    d = ratios.tail(10)
    fig, ax1 = plt.subplots(figsize=(8.5, 3.2))
    ax2 = ax1.twinx()
    ax1.plot(d["year"], d["return_on_equity_pct"], color="#1F4E78", marker="o", markersize=3, label="ROE %")
    ax2.plot(d["year"], d["return_on_capital_employed_pct"], color="#C62828", marker="s", markersize=3, label="ROCE %")
    ax1.set_xticks(range(len(d)))
    ax1.set_xticklabels(d["year"], fontsize=7, rotation=45)
    ax1.tick_params(labelsize=7)
    ax2.tick_params(labelsize=7)
    ax1.set_title("ROE vs ROCE (10yr)", fontsize=9)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, fontsize=7, loc="upper left")
    fig.tight_layout()
    return _fig_to_image(fig, width_cm=8.3, height_cm=5)


def _bs_composition_chart(bs: pd.DataFrame):
    d = bs.tail(10)
    fig, ax = plt.subplots(figsize=(17, 4.5))
    ax.bar(d["year"], d["equity_capital"] + d["reserves"], label="Equity + Reserves", color="#1F4E78")
    ax.bar(d["year"], d["borrowings"], bottom=d["equity_capital"] + d["reserves"], label="Borrowings", color="#C62828")
    ax.bar(d["year"], d["other_liabilities"],
           bottom=d["equity_capital"] + d["reserves"] + d["borrowings"], label="Other Liabilities", color="#B8860B")
    ax.set_xticks(range(len(d)))
    ax.set_xticklabels(d["year"], fontsize=8, rotation=45)
    ax.set_title("Balance Sheet Composition (10yr, Cr)", fontsize=10)
    ax.legend(fontsize=8)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    return _fig_to_image(fig, width_cm=17, height_cm=6)


def _cf_waterfall_chart(cf: pd.DataFrame):
    if cf.empty:
        return None
    latest = cf.iloc[-1]
    labels = ["CFO", "CFI", "CFF", "Net Cash Flow"]
    values = [latest["operating_activity"], latest["investing_activity"],
              latest["financing_activity"], latest["net_cash_flow"]]
    colors_list = ["#2E7D32" if v >= 0 else "#C62828" for v in values]
    fig, ax = plt.subplots(figsize=(17, 4))
    ax.bar(labels, values, color=colors_list)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title(f"Cash Flow Waterfall — FY {latest['year']} (Cr)", fontsize=10)
    ax.tick_params(labelsize=9)
    fig.tight_layout()
    return _fig_to_image(fig, width_cm=17, height_cm=5)


def _kpi_tiles(ratios: pd.DataFrame):
    if ratios.empty:
        return Paragraph("No ratio data available.", style_normal)
    latest = ratios.iloc[-1]

    def fmt(v, suffix=""):
        return f"{v:.1f}{suffix}" if pd.notna(v) else "N/A"

    tiles = [
        ("ROE", fmt(latest.get("return_on_equity_pct"), "%")),
        ("ROCE", fmt(latest.get("return_on_capital_employed_pct"), "%")),
        ("Net Profit Margin", fmt(latest.get("net_profit_margin_pct"), "%")),
        ("D/E", fmt(latest.get("debt_to_equity"))),
        ("Revenue CAGR 5yr", fmt(latest.get("revenue_cagr_5yr"), "%")),
        ("FCF (Cr)", fmt(latest.get("free_cash_flow_cr"))),
    ]
    cells = []
    for label, value in tiles:
        cell = [Paragraph(label, style_tile_label), Paragraph(value, style_tile_value)]
        cells.append(cell)

    row1 = cells[:3]
    row2 = cells[3:]
    table = Table([row1, row2], colWidths=[5.6 * cm] * 3, rowHeights=[2.1 * cm] * 2)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.white),
        ("INNERGRID", (0, 0), (-1, -1), 3, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def build_tearsheet(cid: str, out_path: Path) -> bool:
    """Returns True if built, False if skipped (insufficient data)."""
    data = _load_company_data(cid)
    ratios, pl, bs, cf = data["ratios"], data["pl"], data["bs"], data["cf"]

    if len(pl) < 3 or len(ratios) < 3:
        return False

    doc = SimpleDocTemplate(str(out_path), pagesize=A4,
                             topMargin=1.2 * cm, bottomMargin=1.2 * cm,
                             leftMargin=1.5 * cm, rightMargin=1.5 * cm)
    story = []

    # --- Header bar ---
    company = data["company"]
    header_style = ParagraphStyle("header", parent=styles["Title"], textColor=colors.white, fontSize=18)
    sub_style = ParagraphStyle("sub", parent=styles["Normal"], textColor=colors.white, fontSize=10)
    header_table = Table([[Paragraph(f"{company['company_name']}", header_style)],
                           [Paragraph(f"{cid}  |  {data['sector']}", sub_style)]],
                          colWidths=[18 * cm])
    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (0, 0), 10),
        ("BOTTOMPADDING", (1, 0), (1, 0), 10),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 12))

    # --- 6 KPI tiles ---
    story.append(_kpi_tiles(ratios))
    story.append(Spacer(1, 10))

    # --- Revenue/Profit + ROE/ROCE charts, side by side ---
    rev_img = _revenue_profit_chart(pl) if len(pl) >= 2 else Paragraph("Insufficient P&L history.", style_normal)
    roe_img = _roe_roce_chart(ratios) if len(ratios) >= 2 else Paragraph("Insufficient ratio history.", style_normal)
    chart_row = Table([[rev_img, roe_img]], colWidths=[8.6 * cm, 8.6 * cm])
    chart_row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(chart_row)

    story.append(PageBreak())

    # --- Page 2 ---
    if len(bs) >= 2:
        story.append(_bs_composition_chart(bs))
        story.append(Spacer(1, 8))
    if not cf.empty:
        wf = _cf_waterfall_chart(cf)
        if wf:
            story.append(wf)
            story.append(Spacer(1, 8))

    pc = data["pros_cons"]
    pros = pc[pc["type"] == "pro"]["text"].tolist()
    cons = pc[pc["type"] == "con"]["text"].tolist()

    pros_flow = [Paragraph("<b>Pros</b>", styles["Heading4"])] + \
                [Paragraph(f"\u2713 {p}", style_pro) for p in pros] if pros else \
                [Paragraph("<b>Pros</b>", styles["Heading4"]), Paragraph("None identified.", style_normal)]
    cons_flow = [Paragraph("<b>Cons</b>", styles["Heading4"])] + \
                [Paragraph(f"\u2717 {c}", style_con) for c in cons] if cons else \
                [Paragraph("<b>Cons</b>", styles["Heading4"]), Paragraph("None identified.", style_normal)]

    pc_table = Table([[pros_flow, cons_flow]], colWidths=[8.6 * cm, 8.6 * cm])
    pc_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(pc_table)
    story.append(Spacer(1, 10))

    alloc = data["alloc"]
    if len(alloc):
        pattern = alloc.iloc[0]["pattern_label"]
        badge = Table([[Paragraph(f"Capital Allocation: <b>{pattern}</b>", style_normal)]], colWidths=[10 * cm])
        badge.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), GOLD),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(badge)

    doc.build(story)
    return True


if __name__ == "__main__":
    out_dir = ROOT / "reports" / "tearsheets"
    out_dir.mkdir(parents=True, exist_ok=True)
    for cid in ["TCS", "HDFCBANK", "RELIANCE", "SUNPHARMA", "TATASTEEL"]:
        ok = build_tearsheet(cid, out_dir / f"{cid}_tearsheet.pdf")
        print(f"{cid}: {'built' if ok else 'skipped (insufficient data)'}")
