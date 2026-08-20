"""Capital allocation report (Sprint 5, Day 32).

Verifies capital_allocation.csv coverage, builds the latest-year pattern
distribution, and tracks year-over-year pattern changes per company.
"""
from __future__ import annotations
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = ROOT / "output"


def verify_coverage(alloc: pd.DataFrame, expected_companies: int = 92) -> dict:
    n_companies = alloc["company_id"].nunique()
    return {
        "companies_covered": n_companies,
        "expected": expected_companies,
        "complete": n_companies == expected_companies,
        "total_rows": len(alloc),
    }


def distribution_summary(alloc: pd.DataFrame) -> pd.DataFrame:
    latest_year = alloc["year"].value_counts()
    threshold = latest_year.max() * 0.5
    ref_year = latest_year[latest_year >= threshold].index.max()
    latest = alloc[alloc["year"] == ref_year]
    dist = latest["pattern_label"].value_counts().reset_index()
    dist.columns = ["pattern_label", "company_count"]
    dist["year"] = ref_year
    return dist.sort_values("company_count", ascending=False)


def pattern_changes(alloc: pd.DataFrame) -> pd.DataFrame:
    """For each company, find every year where the pattern differs from the
    prior year's pattern (i.e. an actual regime change, not just repetition)."""
    rows = []
    for cid, cdf in alloc.sort_values("year").groupby("company_id"):
        cdf = cdf.reset_index(drop=True)
        for i in range(1, len(cdf)):
            prev_pattern = cdf.loc[i - 1, "pattern_label"]
            curr_pattern = cdf.loc[i, "pattern_label"]
            if prev_pattern != curr_pattern:
                rows.append({
                    "company_id": cid,
                    "from_year": cdf.loc[i - 1, "year"], "to_year": cdf.loc[i, "year"],
                    "from_pattern": prev_pattern, "to_pattern": curr_pattern,
                })
    return pd.DataFrame(rows)


def main():
    alloc = pd.read_csv(OUT_DIR / "capital_allocation.csv")

    coverage = verify_coverage(alloc)
    print("Coverage check:", coverage)
    assert coverage["complete"], "capital_allocation.csv does not cover all 92 companies"

    dist = distribution_summary(alloc)
    print("\nDistribution (latest common year):")
    print(dist.to_string(index=False))

    changes = pattern_changes(alloc)
    changes.to_csv(OUT_DIR / "pattern_changes.csv", index=False)
    print(f"\npattern_changes.csv: {len(changes)} regime-change events across "
          f"{changes['company_id'].nunique() if len(changes) else 0} companies")

    # Attach latest-year pattern distribution as a reference sheet appended to
    # cashflow_intelligence.xlsx if it already exists (Day 32 asks for the
    # capital allocation column to be present there — already added in Day 31).
    return dist, changes


if __name__ == "__main__":
    main()
