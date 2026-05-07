# NYC Hospitality Summit Engine

A workflow for turning a CRM export and a vendor list into a curated 30-company invite list for the NYC Hospitality Summit, with personalized invitation drafts ready for the AE team to action.

Built as a take-home for 7shifts.

## What's here

- **Two Salesforce-ready CSVs** — customers and prospects on separate sheets, mapped to the RevOps spec
- **A static HTML UI mockup** showing the data shape, scoring rationale, and draft output side-by-side
- **A stakeholder summary doc** for GTM leadership covering the business opportunity, what was built, and where to take it next
- **A full audit trail** — every rejected company and every unmatched CRM row is logged with its reason

## Quick start

```bash
# 1. Build the SQLite database from the source spreadsheets
python src/build_db.py

# 2. Run the selection pipeline (filter, match, segment, score)
python src/pipeline.py

# 3. Generate invitation drafts
python src/invitations.py

# 4. Export the Salesforce-ready CSVs
python src/export.py
```

The static UI mockup lives at `docs/ui_mockup.html` — open it directly in a browser.

## Repo layout

```
.
├── README.md
├── requirements.txt
├── data/                              # source spreadsheets and built SQLite db
│   ├── companies.xlsx
│   ├── crm_accounts.xlsx
│   ├── locations.xlsx
│   └── 7shifts_nyc_data.db
├── src/                               # production pipeline
│   ├── build_db.py                    # spreadsheets -> SQLite
│   ├── pipeline.py                    # filter, match, segment, score
│   ├── invitations.py                 # draft generator (3 segment templates)
│   └── export.py                      # Salesforce-ready CSVs
├── exploration/                       # working notebooks used during data discovery
│   ├── 01_data_audit.py
│   ├── 02_field_distributions.py
│   ├── 03_franchise_analysis.py
│   └── 04_crm_join_testing.py
├── output/
│   ├── salesforce_customers.csv       # final invite list, customers (18 rows)
│   ├── salesforce_prospects.csv       # final invite list, prospects (12 rows)
│   ├── nyc_summit_invite_list.xlsx    # combined workbook
│   ├── master_enriched.csv            # full eligible pool with all features
│   ├── invite_shortlist_with_drafts.csv
│   └── audit/
│       ├── rejected_companies.csv     # 283 dropped, with rejection reasons
│       └── crm_unmatched.csv          # CRM rows that couldn't be tied to vendor list
└── docs/
    ├── STAKEHOLDER_SUMMARY.pdf        # one-pager for GTM leadership
    ├── ui_mockup.html                 # static UI mockup
    └── screenshots/
        └── 00_mockup.png              # rendered mockup screenshot
```

## How the pipeline thinks

### Eligibility filter (1,159 → 876)

Five layers, each producing an audit trail. A company is eligible only if it passes all five.

| Filter | Rule | Drops |
| --- | --- | --- |
| Too large | `num_locations > 100` (chain or franchise scale) | 195 |
| Too small | `num_locations < 2` (multi-unit ICP) | 6 |
| Known franchise | name in curated franchise blocklist | 38 |
| Not a restaurant | <50% of locations are restaurant business types | 108 |
| Low rating | average rating < 3.5 stars | 71 |

Rejections are written to `output/audit/rejected_companies.csv` with the specific filter that caught each one.

### CRM matching (60 CRM accounts → 35 matched)

Four-tier match, in priority order:

1. **Domain match** — normalize lowercase, drop protocol and www, drop path. Highest precision. Catches 22.
2. **Exact normalized name** — strip suffixes (Inc, LLC, Group, Hospitality), strip non-ASCII so "Xi'an Famous Foods 西安名吃" matches "Xian Famous Foods NYC", strip punctuation. Catches 9.
3. **Compact name match** — same as above with whitespace removed. Handles "Bare Burger" ↔ "Bareburger". Catches 3.
4. **Token-coverage fuzzy match** — accept the top candidate only if it covers ≥80% of CRM tokens AND beats the runner-up by 30 points. Conservative on purpose. Catches 1.

The 25 unmatched CRM accounts are mostly genuinely-not-in-the-vendor-list (single-unit operators captured with only one location, or names not in the source data). They're written to `output/audit/crm_unmatched.csv` for manual reconciliation.

### Segmentation framework

Three buckets that map to the mix request in the brief:

- **Acquire** — net-new prospects fitting the independent multi-unit ICP. Score weights: NYC scale 25, rating 25, review volume 15, competitive POS 20, multi-unit signal 15.
- **Expand** — existing customers with growth headroom (NYC locations not yet on the platform). Score weights: headroom 35, rating 20, NYC scale 20, plan upsell potential 15, tenure 10.
- **Advocate** — Premium-tier, long-tenured, high-rating customers who lend credibility. Score weights: tenure 30, rating 30, deployed locations 25, plan tier 15.

Final mix: 12 / 12 / 6, totaling 30.

### Invitation draft generation

Three templates, one per segment, each pulling real fields from the company row:

- **Acquire** — opens with NYC scale and rating, frames the room as exclusive, hints at competitive POS as the operator type wanted in the room
- **Expand** — opens with the partnership history, surfaces the headroom signal as the upsell story, frames the room as peer learning
- **Advocate** — opens with respect for what the operator has built, frames the room as needing their voice for credibility

The summit date is parameterized as `[Summit Date]` so any change to the calendar is a single find-replace, not a regeneration. Contact names are left as `[Ops Director]` and `[AE Name]` per the brief.

## Design choices worth flagging

- **All locations in the data are NY state already**, so no geographic filter was needed.
- **`instagram_url`, `facebook_url`, `email`, and `phone` are 100% null** in the locations table, despite the brief suggesting Instagram presence as a personalization signal. The drafts use rating, review volume, cuisine, and POS instead.
- **The vendor list is heavily contaminated.** Walgreens, CVS, Home Depot, GNC, Target, plus dozens of major franchises (Subway, McDonald's, Starbucks, Chipotle, Chick-fil-A, etc.). The non-restaurant filter and franchise blocklist together drop 146 companies that should never have been in scope.
- **Quality over coverage.** Where the matcher is uncertain it abstains. A smaller list that's right beats a larger one that's noisy.

## Where this could go next

See `docs/STAKEHOLDER_SUMMARY.pdf` for the full recommendation. Short version:

- **Pre-summit (this week):** verify Advocate picks with the AE team, add a website-scrape layer for franchise detection, push CRM domain enrichment to RevOps
- **This quarter:** productionize the pipeline (Snowflake + scheduled refresh + Salesforce surfacing), extend logic to Chicago, Miami, LA
- **Beyond events:** the same engine drives outbound prioritization, AM expansion plays, competitive POS intel, and customer-marketing source lists
