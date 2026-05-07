"""
NYC Summit Engine — selection pipeline.

Loads the three source tables, aggregates location-level signals to the
company level, filters out franchises and non-restaurants, matches CRM
customers back to the vendor list, segments the eligible pool into Acquire
/ Expand / Advocate buckets, and scores within each segment.

SQL handles the joins and aggregation. Python handles the fuzzy matching,
franchise heuristics, and scoring math. Each filter writes its rejected
rows to output/audit/ so any disagreement is traceable.
"""
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "7shifts_nyc_data.db"
OUT = ROOT / "output"
AUDIT = OUT / "audit"
AUDIT.mkdir(parents=True, exist_ok=True)


# Tunable thresholds — adjust these without touching pipeline logic.
CONFIG = {
    "max_locations_for_independent": 100,    # >100 locations = chain/franchise
    "min_pct_restaurant_locations": 0.50,    # at least half of locations must be food
    "min_avg_rating": 3.5,
    "min_locations_for_multi_unit": 2,
    "competitive_pos": ["Toast", "Square", "Clover", "SpotOn", "TouchBistro",
                        "Lightspeed POS", "Revel Systems", "Aloha"],
    "target_total_invites": 30,
    "target_mix": {"acquire": 12, "expand": 12, "advocate": 6},
}

# Business types we consider "restaurant" for the non-restaurant filter.
RESTAURANT_BUSINESS_TYPES = {
    "Restaurant", "Coffee Shop", "Dessert & Bakery", "Juice Bar",
    "Bar", "Wholesale Food", "Grocery & Specialty Food",
}

# Known franchise/chain names. Move to a config table once this is productionized.
KNOWN_FRANCHISES = {
    "subway", "mcdonald s", "starbucks", "dunkin", "taco bell", "domino s pizza",
    "burger king", "pizza hut", "wendy s", "chipotle mexican grill", "kfc",
    "jersey mike s subs", "popeyes louisiana kitchen", "jimmy john s",
    "panda express", "panera bread", "baskin robbins", "five guys",
    "applebee s grill bar", "buffalo wild wings", "denny s", "ihop",
    "tropical smoothie cafe", "sonic drive in", "chick fil a",
    "papa johns pizza", "krispy krunchy chicken", "thighstop", "wingstop",
    "white castle", "carl s jr", "hardee s", "arby s", "checkers", "rally s",
    "el pollo loco", "del taco", "qdoba mexican eats", "moe s southwest grill",
    "auntie anne s", "cinnabon", "krispy kreme", "dairy queen",
    "tim hortons", "pret a manger", "le pain quotidien", "blaze pizza",
    "mod pizza", "marco s pizza", "papa murphy s",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def normalize_domain(d):
    if pd.isna(d):
        return None
    d = str(d).lower().strip()
    d = re.sub(r"^https?://", "", d)
    d = re.sub(r"^www\.", "", d)
    d = d.split("/")[0].rstrip("/")
    return d if d else None


def normalize_name(n):
    """Lowercase, strip non-ASCII, drop common business suffixes, strip punctuation."""
    if pd.isna(n):
        return None
    n = str(n).lower().strip()
    n = re.sub(r"[^\x00-\x7f]+", " ", n)
    n = re.sub(
        r"\b(llc|inc|corp|group|nyc|operations|hospitality|the|co|company|ltd|restaurants?)\b",
        "",
        n,
    )
    n = re.sub(r"[^\w\s]", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    return n if n else None


def parse_business_type(bt):
    """business_type comes in as a JSON-like string e.g. '[\"Restaurant\"]'."""
    if pd.isna(bt):
        return None
    return str(bt).strip("[]\"'")


def parse_pos_vendors(p):
    """pos_vendors stored as JSON-like string '[\"Toast\",\"Square\"]'"""
    if pd.isna(p) or p == "[]":
        return []
    s = str(p).strip("[]")
    return [v.strip().strip("\"'") for v in s.split(",") if v.strip()]


# ---------------------------------------------------------------------------
# Stage 1: load and aggregate to company level
# ---------------------------------------------------------------------------
def load_and_aggregate():
    conn = sqlite3.connect(DB)

    companies = pd.read_sql("SELECT * FROM companies", conn)
    locations = pd.read_sql("SELECT * FROM locations", conn)
    crm = pd.read_sql("SELECT * FROM crm_accounts", conn)
    conn.close()

    # Parse nested fields
    locations["biz_type_clean"] = locations["business_type"].apply(parse_business_type)
    locations["pos_list"] = locations["pos_vendors"].apply(parse_pos_vendors)
    locations["is_restaurant"] = locations["biz_type_clean"].isin(RESTAURANT_BUSINESS_TYPES)
    locations["is_operational"] = locations["operational_status"].str.lower().eq("operational")

    # Aggregate signals to company level
    agg = locations.groupby("account_id").agg(
        nyc_location_count=("location_id", "count"),
        operational_count=("is_operational", "sum"),
        restaurant_count=("is_restaurant", "sum"),
        avg_rating=("review_rating", "mean"),
        median_rating=("review_rating", "median"),
        total_reviews=("num_reviews", "sum"),
        rated_locations=("review_rating", "count"),
    ).reset_index()
    agg["pct_restaurant"] = agg["restaurant_count"] / agg["nyc_location_count"]
    agg["pct_operational"] = agg["operational_count"] / agg["nyc_location_count"]

    # Top cuisine per company (most common at NYC level)
    top_cuisine = (
        locations.dropna(subset=["cuisine_type"])
        .groupby("account_id")["cuisine_type"]
        .agg(lambda s: s.mode().iloc[0] if len(s.mode()) else None)
        .reset_index()
        .rename(columns={"cuisine_type": "primary_cuisine"})
    )

    # Modal price tier
    top_price = (
        locations.dropna(subset=["price_tier"])
        .groupby("account_id")["price_tier"]
        .agg(lambda s: s.mode().iloc[0] if len(s.mode()) else None)
        .reset_index()
        .rename(columns={"price_tier": "primary_price_tier"})
    )

    # POS at location level (since company.pos_vendor is null in many cases)
    def top_pos(group):
        all_pos = [p for sub in group for p in sub]
        if not all_pos:
            return None
        return pd.Series(all_pos).mode().iloc[0]

    pos_agg = (
        locations.groupby("account_id")["pos_list"]
        .apply(top_pos)
        .reset_index()
        .rename(columns={"pos_list": "pos_observed"})
    )

    # Sample neighborhoods (cities, since all are NY state)
    neighborhoods = (
        locations.groupby("account_id")["city"]
        .agg(lambda s: ", ".join(sorted(s.dropna().unique())[:3]))
        .reset_index()
        .rename(columns={"city": "nyc_neighborhoods"})
    )

    # Merge all into companies
    co = companies.merge(agg, on="account_id", how="left")
    co = co.merge(top_cuisine, on="account_id", how="left")
    co = co.merge(top_price, on="account_id", how="left")
    co = co.merge(pos_agg, on="account_id", how="left")
    co = co.merge(neighborhoods, on="account_id", how="left")

    # Fall back to company.pos_vendor when location-level is missing
    co["pos_final"] = co["pos_observed"].fillna(co["pos_vendor"])

    # Normalize keys
    co["domain_norm"] = co["website"].apply(normalize_domain)
    co["name_norm"] = co["company_name"].apply(normalize_name)

    crm["domain_norm"] = crm["domain"].apply(normalize_domain)
    crm["name_norm"] = crm["company_name"].apply(normalize_name)
    crm["customer_since"] = pd.to_datetime(crm["customer_since"])
    crm["customer_tenure_yrs"] = (
        (datetime.now() - crm["customer_since"]).dt.days / 365.25
    ).round(1)

    return co, locations, crm


# ---------------------------------------------------------------------------
# Stage 2: eligibility filter
# ---------------------------------------------------------------------------
def filter_eligibility(co):
    """Tag each filter as a separate column so the audit trail is inspectable."""
    co["fail_too_large"] = co["num_locations"] > CONFIG["max_locations_for_independent"]
    co["fail_too_few_locations"] = co["num_locations"] < CONFIG["min_locations_for_multi_unit"]
    co["fail_known_franchise"] = co["name_norm"].isin(KNOWN_FRANCHISES)
    co["fail_not_restaurant"] = (
        (co["pct_restaurant"].fillna(0) < CONFIG["min_pct_restaurant_locations"])
    )
    # Rating filter only fires when we actually have rating data.
    co["fail_low_rating"] = (
        co["avg_rating"].notna() & (co["avg_rating"] < CONFIG["min_avg_rating"])
    )

    co["is_eligible"] = ~(
        co["fail_too_large"]
        | co["fail_too_few_locations"]
        | co["fail_known_franchise"]
        | co["fail_not_restaurant"]
        | co["fail_low_rating"]
    )

    # Audit: dump rejected with reason
    rejected = co[~co["is_eligible"]].copy()
    rejected["rejection_reasons"] = rejected.apply(
        lambda r: ",".join(
            [
                k.replace("fail_", "")
                for k in [
                    "fail_too_large", "fail_too_few_locations",
                    "fail_known_franchise", "fail_not_restaurant", "fail_low_rating",
                ]
                if r[k]
            ]
        ),
        axis=1,
    )
    rejected[
        ["account_id", "company_name", "num_locations", "pct_restaurant",
         "avg_rating", "rejection_reasons"]
    ].sort_values("num_locations", ascending=False).to_csv(
        AUDIT / "rejected_companies.csv", index=False
    )

    print(f"\n[Filter] {len(co):,} -> {co['is_eligible'].sum():,} eligible companies")
    print(f"  too_large (>{CONFIG['max_locations_for_independent']} locs): {co['fail_too_large'].sum()}")
    print(f"  too_few (<{CONFIG['min_locations_for_multi_unit']} locs): {co['fail_too_few_locations'].sum()}")
    print(f"  known_franchise: {co['fail_known_franchise'].sum()}")
    print(f"  not_restaurant: {co['fail_not_restaurant'].sum()}")
    print(f"  low_rating: {co['fail_low_rating'].sum()}")

    return co


# ---------------------------------------------------------------------------
# Stage 3: match CRM to vendor companies
# ---------------------------------------------------------------------------
def match_crm_to_companies(co, crm):
    """
    Four-tier match in priority order:
      1. domain (highest precision)
      2. exact normalized name
      3. compact name (handles "Bare Burger" <-> "Bareburger")
      4. token-coverage fuzzy match (conservative thresholds)
    """
    crm = crm.copy()
    crm["matched_account_id"] = None
    crm["match_method"] = None

    co_idx_by_domain = (
        co.dropna(subset=["domain_norm"])
        .drop_duplicates(subset=["domain_norm"])
        .set_index("domain_norm")["account_id"]
    )
    co_idx_by_name = (
        co.dropna(subset=["name_norm"])
        .drop_duplicates(subset=["name_norm"])
        .set_index("name_norm")["account_id"]
    )
    co["name_compact"] = co["name_norm"].fillna("").str.replace(" ", "", regex=False)
    co_idx_by_compact = (
        co[co["name_compact"] != ""]
        .drop_duplicates(subset=["name_compact"])
        .set_index("name_compact")["account_id"]
    )

    # Tier 1: domain
    for i, row in crm.iterrows():
        d = row["domain_norm"]
        if d and d in co_idx_by_domain.index:
            crm.at[i, "matched_account_id"] = co_idx_by_domain[d]
            crm.at[i, "match_method"] = "domain"

    # Tier 2: exact normalized name
    for i, row in crm[crm["matched_account_id"].isna()].iterrows():
        n = row["name_norm"]
        if n and n in co_idx_by_name.index:
            crm.at[i, "matched_account_id"] = co_idx_by_name[n]
            crm.at[i, "match_method"] = "name_exact"

    # Tier 3: compact name (whitespace removed)
    for i, row in crm[crm["matched_account_id"].isna()].iterrows():
        n = row["name_norm"]
        if not n:
            continue
        compact = n.replace(" ", "")
        if compact and compact in co_idx_by_compact.index:
            crm.at[i, "matched_account_id"] = co_idx_by_compact[compact]
            crm.at[i, "match_method"] = "name_compact"

    # Tier 4: token-coverage fuzzy. Accept the top candidate only if it covers
    # at least 80% of the CRM-side tokens AND beats the runner-up by 30 points.
    for i, row in crm[crm["matched_account_id"].isna()].iterrows():
        n = row["name_norm"]
        if not n:
            continue
        tokens = [t for t in n.split() if len(t) >= 3]
        if not tokens:
            continue

        candidates = co[
            (co["num_locations"] <= 200) & co["name_norm"].notna()
        ].copy()
        candidates["token_hits"] = 0
        for t in tokens:
            candidates["token_hits"] += candidates["name_norm"].str.contains(
                rf"\b{re.escape(t)}\b", regex=True
            ).astype(int)
        candidates["coverage"] = candidates["token_hits"] / len(tokens)
        candidates = candidates[candidates["coverage"] >= 0.5].sort_values(
            "coverage", ascending=False
        )

        if len(candidates) == 0:
            continue
        top = candidates.iloc[0]
        if top["coverage"] >= 0.8 and (
            len(candidates) == 1
            or top["coverage"] - candidates.iloc[1]["coverage"] >= 0.3
        ):
            crm.at[i, "matched_account_id"] = top["account_id"]
            crm.at[i, "match_method"] = "fuzzy_tokens"

    matched = crm["matched_account_id"].notna().sum()
    print(f"\n[Match] CRM matched: {matched}/{len(crm)}")
    for method in ("domain", "name_exact", "name_compact", "fuzzy_tokens"):
        n = (crm["match_method"] == method).sum()
        print(f"  {method}: {n}")
    print(f"  unmatched: {crm['matched_account_id'].isna().sum()}")

    crm[crm["matched_account_id"].isna()][
        ["company_id", "company_name", "domain", "plan_name", "locations_in_7shifts"]
    ].to_csv(AUDIT / "crm_unmatched.csv", index=False)

    return crm


# ---------------------------------------------------------------------------
# Stage 4: build master, segment, score, select
# ---------------------------------------------------------------------------
def build_master(co, crm):
    """Merge CRM enrichment into the eligible company pool."""
    crm_enrich = crm.dropna(subset=["matched_account_id"])[
        ["matched_account_id", "company_id", "domain", "plan_name",
         "locations_in_7shifts", "customer_since", "customer_tenure_yrs"]
    ].rename(columns={"matched_account_id": "account_id", "domain": "crm_domain"})

    # If the same account somehow matches multiple CRM rows, keep the most recent.
    crm_enrich = crm_enrich.sort_values("customer_since", ascending=False).drop_duplicates(
        subset=["account_id"], keep="first"
    )

    master = co.merge(crm_enrich, on="account_id", how="left")
    master["is_customer"] = master["company_id"].notna()

    # Headroom = NYC locations observed minus locations live on the platform.
    master["customer_headroom"] = (
        master["nyc_location_count"].fillna(0) - master["locations_in_7shifts"].fillna(0)
    )

    return master


def assign_segment(master):
    """
    Three buckets, assigned in priority order so each company lands in exactly one:
      Advocate — Premium-plan customers with 3+ years tenure and 4.0+ rating.
                 The credibility anchors.
      Expand   — Any other existing customer. Likely growth headroom or upsell.
      Acquire  — Net-new prospects fitting the ICP (independent, multi-unit, healthy).
    """
    s = pd.Series([None] * len(master), index=master.index, dtype=object)

    advocate_mask = (
        master["is_customer"]
        & (master["plan_name"] == "Premium")
        & (master["customer_tenure_yrs"] >= 3)
        & (master["avg_rating"] >= 4.0)
    )
    s[advocate_mask] = "Advocate"

    expand_mask = master["is_customer"] & s.isna()
    s[expand_mask] = "Expand"

    acquire_mask = (~master["is_customer"]) & master["is_eligible"]
    s[acquire_mask] = "Acquire"

    master["segment"] = s
    return master


def score_companies(master):
    """
    Per-segment scoring on a 0-100 scale. Weights live in the function body
    so they're easy to audit and adjust.

    Acquire (net-new fit):
        25  NYC scale (capped at 20 locations)
        25  Average rating (3.0 -> 0, 5.0 -> 25)
        15  Review volume (capped at 1,000 reviews)
        20  Competitive POS — Toast/Square/etc means a switch story
        15  Multi-unit signal (3+ locations)

    Expand (existing customer growth):
        35  Platform headroom (NYC locations not yet on 7shifts)
        20  Rating
        20  NYC scale
        15  Plan tier — Essentials/Comp upsells better than Pro
        10  Tenure sweet spot (1-4 years)

    Advocate (credibility):
        30  Tenure
        30  Rating
        25  Deployed locations on 7shifts
        15  Premium plan tier
    """
    def acquire_score(r):
        loc_score = min(r["nyc_location_count"] / 20, 1.0) * 25  # cap at 20 locations
        rating_score = ((r["avg_rating"] or 0) - 3.0) / 2.0 * 25  # 3.0 -> 0, 5.0 -> 25
        rating_score = max(0, min(rating_score, 25))
        review_score = min(((r["total_reviews"] or 0) / 1000), 1.0) * 15
        pos = r["pos_final"] or ""
        pos_score = 20 if pos in CONFIG["competitive_pos"] else 0
        multi_unit = 15 if (r["nyc_location_count"] or 0) >= 3 else 5
        return loc_score + rating_score + review_score + pos_score + multi_unit

    def expand_score(r):
        headroom_score = min((r["customer_headroom"] or 0) / 5, 1.0) * 35
        rating_score = ((r["avg_rating"] or 0) - 3.0) / 2.0 * 20
        rating_score = max(0, min(rating_score, 20))
        scale_score = min((r["nyc_location_count"] or 0) / 10, 1.0) * 20
        plan = r["plan_name"]
        plan_score = 15 if plan in ("Essentials", "Comp") else (8 if plan == "Pro" else 0)
        tenure = r["customer_tenure_yrs"] or 0
        tenure_score = 10 if 1 <= tenure <= 4 else (5 if tenure > 4 else 0)
        return headroom_score + rating_score + scale_score + plan_score + tenure_score

    def advocate_score(r):
        tenure = r["customer_tenure_yrs"] or 0
        tenure_score = min(tenure / 5, 1.0) * 30
        rating_score = ((r["avg_rating"] or 0) - 3.5) / 1.5 * 30
        rating_score = max(0, min(rating_score, 30))
        deployed = r["locations_in_7shifts"] or 0
        deployed_score = min(deployed / 8, 1.0) * 25
        plan_score = 15 if r["plan_name"] == "Premium" else 0
        return tenure_score + rating_score + deployed_score + plan_score

    scores = []
    for _, r in master.iterrows():
        seg = r["segment"]
        if seg == "Acquire":
            scores.append(round(acquire_score(r), 1))
        elif seg == "Expand":
            scores.append(round(expand_score(r), 1))
        elif seg == "Advocate":
            scores.append(round(advocate_score(r), 1))
        else:
            scores.append(None)

    master["fit_score"] = scores
    return master


def select_invite_list(master, mix=None):
    """
    Apply target mix to pull top N from each segment.
    """
    mix = mix or CONFIG["target_mix"]
    out = []
    for segment, n in mix.items():
        seg_label = segment.capitalize()
        pool = master[master["segment"] == seg_label].sort_values(
            "fit_score", ascending=False
        )
        out.append(pool.head(n))
    invite = pd.concat(out).reset_index(drop=True)
    invite = invite.sort_values(["segment", "fit_score"], ascending=[True, False])
    return invite


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def run():
    print("Stage 1: load and aggregate")
    co, locations, crm = load_and_aggregate()

    print("\nStage 2: eligibility filter")
    co = filter_eligibility(co)

    print("\nStage 3: CRM match")
    crm = match_crm_to_companies(co, crm)

    print("\nStage 4: segment and score")
    master = build_master(co, crm)
    master = assign_segment(master)
    master = score_companies(master)

    print("\n  Segment distribution:")
    print(master["segment"].value_counts())

    invite = select_invite_list(master)
    print(f"\n  Final invite list: {len(invite)} companies")
    print(invite["segment"].value_counts())

    master.to_csv(OUT / "master_enriched.csv", index=False)
    invite.to_csv(OUT / "invite_shortlist_raw.csv", index=False)
    crm.to_csv(OUT / "crm_with_matches.csv", index=False)
    co.to_csv(OUT / "companies_eligible.csv", index=False)

    print(f"\nArtifacts written to {OUT}")
    return master, invite, crm


if __name__ == "__main__":
    run()
