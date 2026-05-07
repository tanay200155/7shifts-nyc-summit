"""
Salesforce-ready exports.

Two separate sheets, mapped to the RevOps spec:
  customers   — company_id, company_name, domain, segment, invitation_draft (+ context)
  prospects   — company_name, website, segment, invitation_draft (+ context)

Also writes a combined .xlsx workbook for a single-file handoff.
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"


def main():
    invite = pd.read_csv(OUT / "invite_shortlist_with_drafts.csv")

    # CUSTOMERS export — required cols first, then context
    # Domain priority: CRM-recorded domain (canonical), then vendor-list website
    customers_out = invite[invite["is_customer"] == True].copy()
    customers_out["domain"] = customers_out["crm_domain"].fillna(customers_out["website"])

    # Normalize domain to clean lowercase form (no protocol, no www, no path)
    def _clean_domain(d):
        if pd.isna(d):
            return d
        d = str(d).lower().strip()
        d = re.sub(r"^https?://", "", d)
        d = re.sub(r"^www\.", "", d)
        d = d.split("/")[0].rstrip("/")
        return d
    customers_out["domain"] = customers_out["domain"].apply(_clean_domain)

    customer_cols = [
        # Required
        "company_id", "company_name", "domain", "segment", "invitation_draft",
        # AE context
        "fit_score", "plan_name", "customer_since", "customer_tenure_yrs",
        "locations_in_7shifts", "nyc_location_count", "customer_headroom",
        "primary_cuisine", "avg_rating", "total_reviews", "pos_final",
        "nyc_neighborhoods",
    ]
    customers_out["pos_final"] = customers_out["pos_final"].fillna("Unknown")
    customers_out = customers_out[customer_cols].rename(
        columns={
            "pos_final": "pos_system",
            "nyc_location_count": "nyc_locations_observed",
        }
    )
    customers_out = customers_out.sort_values(
        ["segment", "fit_score"], ascending=[True, False]
    )

    # PROSPECTS export
    prospects_out = invite[invite["is_customer"] == False].copy()
    prospect_cols = [
        # Required
        "company_name", "website", "segment", "invitation_draft",
        # AE context
        "fit_score", "nyc_location_count", "primary_cuisine",
        "avg_rating", "total_reviews", "pos_final",
        "nyc_neighborhoods", "primary_price_tier",
    ]
    prospects_out["pos_final"] = prospects_out["pos_final"].fillna("Unknown")
    prospects_out = prospects_out[prospect_cols].rename(
        columns={
            "pos_final": "pos_system",
            "nyc_location_count": "nyc_locations_observed",
            "primary_price_tier": "price_tier",
        }
    )
    prospects_out = prospects_out.sort_values("fit_score", ascending=False)

    # Write CSVs
    customers_out.to_csv(OUT / "salesforce_customers.csv", index=False)
    prospects_out.to_csv(OUT / "salesforce_prospects.csv", index=False)

    # Also write a single combined Excel workbook for convenience
    with pd.ExcelWriter(OUT / "nyc_summit_invite_list.xlsx", engine="openpyxl") as w:
        customers_out.to_excel(w, sheet_name="Customers (Existing)", index=False)
        prospects_out.to_excel(w, sheet_name="Prospects (Net-New)", index=False)

    print(f"Customers: {len(customers_out)} rows ({customers_out['segment'].value_counts().to_dict()})")
    print(f"Prospects: {len(prospects_out)} rows ({prospects_out['segment'].value_counts().to_dict()})")
    print(f"\nExports written:")
    print(f"  - salesforce_customers.csv")
    print(f"  - salesforce_prospects.csv")
    print(f"  - nyc_summit_invite_list.xlsx (combined)")


if __name__ == "__main__":
    main()
