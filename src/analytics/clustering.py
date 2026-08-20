"""KMeans clustering module (Sprint 6, Day 36).

Clusters all 92 companies into 5 archetypes based on ROE, D/E, Revenue CAGR
5yr, FCF CAGR 5yr, and OPM, using sector-median imputation + StandardScaler.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"
OUT_DIR = ROOT / "output"
REPORTS_DIR = ROOT / "reports"

FEATURES = [
    "return_on_equity_pct",
    "debt_to_equity",
    "revenue_cagr_5yr",
    "fcf_cagr_5yr",
    "operating_profit_margin_pct",
]

CLUSTER_NAME_RULES = [
    # (name, condition function on cluster median row) — evaluated in order, first match wins.
    # Checked first: a cluster whose *median* ROE is still extreme (>200%) is being driven
    # by companies with an unusually small equity base (e.g. defense PSUs with historic bonus
    # issues), not genuine "quality" in the usual sense - name it for what it structurally is.
    ("Capital-Light Outliers (Extreme ROE)", lambda m: m["return_on_equity_pct"] > 200),
    (
        "High-Quality Compounders",
        lambda m: m["return_on_equity_pct"] > 20
        and m["debt_to_equity"] < 1
        and m["revenue_cagr_5yr"] > 10,
    ),
    (
        "Defensive Dividend Payers",
        lambda m: m["revenue_cagr_5yr"] < 10
        and m["debt_to_equity"] < 1
        and m["return_on_equity_pct"] > 10,
    ),
    (
        "Distressed or Turnaround",
        lambda m: m["return_on_equity_pct"] < 8 or m["fcf_cagr_5yr"] < -10,
    ),
    ("Value Cyclicals", lambda m: m["debt_to_equity"] > 1.5),
    ("Emerging Growth", lambda m: m["revenue_cagr_5yr"] > 15),
]


def _latest_common_year(df: pd.DataFrame) -> str:
    counts = df["year"].value_counts()
    return counts[counts >= counts.max() * 0.5].index.max()


def build_feature_table() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    ratios = pd.read_sql("SELECT * FROM financial_ratios", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)
    conn.close()

    ref_year = _latest_common_year(ratios)

    # Use each company's own most recent available year rather than a single
    # global calendar label - companies with a non-March fiscal year-end
    # (e.g. SIEMENS closes in September) would otherwise be silently dropped
    # from clustering entirely.
    latest_per_company = ratios.sort_values("year").groupby("company_id").tail(1)
    df = latest_per_company.merge(sectors, on="company_id", how="left")

    cfi_path = OUT_DIR / "cashflow_intelligence.xlsx"
    if cfi_path.exists():
        cfi = pd.read_excel(cfi_path)
        cfi = cfi.rename(
            columns={"Ticker": "company_id", "FCF CAGR 5yr %": "fcf_cagr_5yr"}
        )
        df = df.merge(cfi[["company_id", "fcf_cagr_5yr"]], on="company_id", how="left")
    else:
        df["fcf_cagr_5yr"] = None

    df = df[["company_id", "broad_sector"] + FEATURES].copy()

    # Impute missing values with sector median, fall back to universe median
    for col in FEATURES:
        sector_median = df.groupby("broad_sector")[col].transform("median")
        df[col] = df[col].fillna(sector_median)
        df[col] = df[col].fillna(df[col].median())

    return df, ref_year


def run_elbow_analysis(X_scaled: np.ndarray) -> list[float]:
    inertias = []
    for k in range(2, 11):
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        km.fit(X_scaled)
        inertias.append(km.inertia_)

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(range(2, 11), inertias, marker="o", color="#1F4E78")
    ax.axvline(5, color="#C62828", linestyle="--", label="k=5 (chosen)")
    ax.set_xlabel("Number of clusters (k)")
    ax.set_ylabel("Inertia")
    ax.set_title("KMeans Elbow Plot")
    ax.legend()
    fig.tight_layout()
    REPORTS_DIR.mkdir(exist_ok=True)
    fig.savefig(REPORTS_DIR / "elbow_plot.png", dpi=130)
    plt.close(fig)
    return inertias


def name_clusters(df: pd.DataFrame, labels: np.ndarray) -> dict[int, str]:
    """Auto-suggest names from median thresholds, then apply a manual review
    pass against actual cluster composition (Day 37: "Review cluster names
    with team lead — adjust based on which actual companies are in each
    cluster"). Financial-services companies have structurally different cash
    flow statements (loan-book growth counts as "investing activity"), which
    can make FCF CAGR look deeply negative for perfectly healthy banks and
    insurers — that pattern is checked for explicitly rather than trusting
    the generic threshold rules blindly and mislabeling them as distressed.
    """
    df = df.copy()
    df["cluster_id"] = labels
    cluster_medians = df.groupby("cluster_id")[FEATURES].median()
    cluster_members = df.groupby("cluster_id")["company_id"].apply(list)

    conn = sqlite3.connect(DB_PATH)
    sector_map = dict(
        pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn).values
    )
    conn.close()

    # Identify clusters that are majority-Financials with a non-terrible ROE -
    # these get pulled out and named accurately before the generic threshold
    # rules run, since a negative FCF CAGR for a bank/insurer is a statement-
    # structure artifact, not genuine financial distress.
    overrides: dict[int, str] = {}
    for cid, members in cluster_members.items():
        financials_share = sum(
            1 for m in members if sector_map.get(m) == "Financials"
        ) / len(members)
        median_roe = cluster_medians.loc[cid, "return_on_equity_pct"]
        if financials_share >= 0.6 and median_roe >= 8:
            overrides[cid] = "Lending Institutions (Banks & NBFCs)"
        elif financials_share >= 0.4 and median_roe >= 8:
            overrides[cid] = "Diversified / Insurance-Financial Mix (Volatile FCF)"

    names: dict[int, str] = dict(overrides)
    for name, condition in CLUSTER_NAME_RULES:
        if name in names.values():
            continue
        for cid, row in cluster_medians.iterrows():
            if cid in names:
                continue
            if condition(row):
                names[cid] = name
                break

    unused_names = [n for n, _ in CLUSTER_NAME_RULES if n not in names.values()]
    for cid in cluster_medians.index:
        if cid not in names:
            names[cid] = unused_names.pop(0) if unused_names else f"Cluster {cid}"

    return names


def main():
    OUT_DIR.mkdir(exist_ok=True)
    df, ref_year = build_feature_table()

    X = df[FEATURES].values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    inertias = run_elbow_analysis(X_scaled)

    km = KMeans(n_clusters=5, random_state=42, n_init=10)
    labels = km.fit_predict(X_scaled)
    distances = np.linalg.norm(X_scaled - km.cluster_centers_[labels], axis=1)

    cluster_names = name_clusters(df, labels)

    result = pd.DataFrame(
        {
            "company_id": df["company_id"],
            "cluster_id": labels,
            "cluster_name": [cluster_names[c] for c in labels],
            "distance_from_centroid": distances.round(3),
        }
    ).sort_values("company_id")

    result.to_csv(OUT_DIR / "cluster_labels.csv", index=False)

    print(
        f"cluster_labels.csv: {len(result)} companies assigned, {result['cluster_id'].nunique()} clusters"
    )
    print(f"Reference year: {ref_year}")
    print("\nCluster distribution:")
    print(result["cluster_name"].value_counts())
    print(f"\nElbow inertias (k=2..10): {[round(i) for i in inertias]}")

    return result


if __name__ == "__main__":
    main()
