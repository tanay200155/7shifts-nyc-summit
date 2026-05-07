# NYC Hospitality Summit Engine

**Stakeholder summary for GTM leadership**

---

## The opportunity

NYC is 7shifts's top-priority market with $400K committed to events and activation over the next 12 months. The Hospitality Summit is the first activation, with 30 seats to fill. Today, list-building for events like this is fully manual: pulling data, arguing about who's in, reformatting for AEs. It doesn't scale to a second market, to a different team member running it, or to a re-run next quarter.

This engine replaces that manual process with a defensible, repeatable workflow that turns a CRM export and a vendor list into a curated invite list with personalized, ready-to-send drafts. Runs in minutes, every decision is inspectable, and the same logic extends to any new market.

---

## What was built

A four-stage pipeline (SQL plus Python) producing two Salesforce-ready CSVs and a UI mockup of the review tool.

**Eligibility filter** — five auditable layers: known-franchise blocklist, >100-location chain rule, <50% restaurant business types (catches Walgreens, CVS, Home Depot, GNC and similar contamination in the vendor list), <2 locations (single-units don't fit the multi-unit ICP), and a 3.5-star quality floor. 1,159 vendor companies down to 876 eligible, with all 283 rejections logged with reasons.

**CRM-to-vendor matching** — four-tier match (domain → exact name → compact name → token-coverage fuzzy). Connected 35 of 60 CRM accounts. The 25 misses are mostly genuinely-not-in-the-vendor-list and are logged for manual reconciliation.

**Segmentation** — three buckets mapping to the requested mix:

- **Acquire** (12) — net-new prospects fitting the independent multi-unit ICP. Top picks: maman, NAYA, 787 Coffee, Blue Bottle Coffee.
- **Expand** (12) — existing customers with growth headroom (NYC locations not yet on platform). Top picks: DIG (1 of 28 NYC locations on platform), Westville, Bareburger, Luke's Lobster.
- **Advocate** (6) — Premium-tier, long-tenured customers serving as credibility anchors. Picks: USHG, Quality Branded, STARR Restaurant Group, Major Food Group, Jean-Georges, TAO Group.

Each segment has its own scoring model on a 0-100 scale with transparent feature weights.

**Invitation drafts** are generated per segment using each company's actual signals: location count, cuisine, rating, POS, tenure, headroom. Tone is executive with a warm hook. The DIG draft, for example, calls out that 1 of their 28 NYC locations is currently on 7shifts. That's the actual upsell story, not a generic line.

**A static HTML mockup** ships alongside the pipeline, showing the data shape, scoring rationale, and draft output side-by-side as a reviewer-facing UI concept.

---

## What I'd recommend doing next

**Tier 1 — before this summit ships (1-2 weeks).** Re-enrich the vendor list (30% of CRM rows have no domain; fixing this upstream pushes match rate from 58% to north of 90%). Verify the 6 Advocate picks with the AE team. Add a website-scrape layer for franchise detection to catch regional franchises in the 20-100 location range (4-hour build).

**Tier 2 — make this a real GTM system (1 quarter).** Productionize on Snowflake or BigQuery with a nightly refresh, surface the eligible pool in Salesforce as a custom object, and extend the logic to Chicago, Miami, and LA (configuration per market, not a re-build). Add a re-pull cadence (monthly for ratings, quarterly for company-level) so vendor data drift doesn't slowly degrade the engine.

**Tier 3 — where else this targeting intelligence applies.** Same engine drives outbound prioritization (BDRs get a "who to call this week" list with a built-in talk-track), AM expansion plays (every existing customer with platform headroom, surfaced weekly), competitive POS displacement intel (Toast vs Square at the customer level, free with every run), and customer-marketing source lists (the Advocate score is also the answer to "who'd make a great panelist or case study?").

---

## Where this would break if we ran it again next quarter

Worth being honest about the failure modes:

- **Vendor data drift.** Restaurants close, ratings move, POS changes. Without a refresh cadence, the engine slowly degrades.
- **Domain field gaps in CRM.** Forces fuzzy-name matching, which is brittle. RevOps ownership of domain enrichment is the fix.
- **Hardcoded franchise list.** Roughly 50 names today. Regional franchises will leak in until the website-scrape layer ships.
- **Single-location reference operators.** A few flagship NYC names (Balthazar, Momofuku Ko) get filtered by the <2 locations rule because the vendor list captured only one location for them. For Advocate-tier picks, the override should fire when CRM tells us they have multiple locations on platform.
