"""
Invitation draft generator.

Three templates, one per segment. Each draft pulls real fields from the
company row — location count, cuisine, rating, POS, tenure, headroom — so
the AE has something specific to say without having to write it themselves.

Tone: executive with a warm hook. Open with what we know about their
operation, pivot to the room as a peer-led, exclusive event, close with a
clear ask.

The summit date is parameterized as [Summit Date] so any change to the
event calendar is a single find-replace, not a regeneration.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"

SUMMIT_DATE = "[Summit Date]"


def _format_rating(rating, review_count):
    if pd.isna(rating) or rating is None:
        return None
    base = f"{rating:.1f}-star"
    if pd.notna(review_count) and review_count and review_count >= 500:
        return f"{base} reputation across thousands of reviews"
    return f"{base} reputation"


def _location_phrase(count, cuisine):
    """e.g. '23-location coffee operation'."""
    if pd.isna(count) or count is None:
        return "NYC operation"
    cuisine_phrase = ""
    if pd.notna(cuisine) and cuisine:
        c = str(cuisine).replace(" Restaurant", "").replace(" Shop", "").strip()
        cuisine_phrase = f" {c.lower()}"
    return f"{int(count)}-location{cuisine_phrase} operation"


def _competitive_pos_hook(pos):
    if pd.notna(pos) and pos in ("Toast", "Square", "Clover", "SpotOn", "TouchBistro"):
        return f"Operators on systems like {pos} are exactly who this room is for"
    return None


def draft_acquire(row):
    company = row["company_name"]
    loc_phrase = _location_phrase(row.get("nyc_location_count"), row.get("primary_cuisine"))
    rating_phrase = _format_rating(row.get("avg_rating"), row.get("total_reviews"))

    hook = f"Your {loc_phrase}"
    if rating_phrase:
        hook += f" with a {rating_phrase}"
    hook += " is exactly the kind of growth story we want in the room."

    pos_hint = _competitive_pos_hook(row.get("pos_final"))
    middle = (
        f"On {SUMMIT_DATE}, 7shifts is hosting a closed-door NYC Hospitality Summit. "
        "30 of the city's top independent operators, no vendors selling on stage, "
        "real conversations on labor, scheduling, and unit economics across multi-location growth."
    )
    if pos_hint:
        middle += f" {pos_hint}."

    close = f"I'd love to hold a seat for {company}. Worth a quick call to share details?"

    return f"""Hi [Ops Director],

{hook}

{middle}

{close}

Best,
[AE Name]
7shifts | NYC Team"""


def draft_expand(row):
    company = row["company_name"]
    tenure = row.get("customer_tenure_yrs")
    deployed = row.get("locations_in_7shifts")
    headroom = row.get("customer_headroom")
    loc_phrase = _location_phrase(row.get("nyc_location_count"), row.get("primary_cuisine"))

    if pd.notna(tenure) and tenure >= 1:
        tenure_text = f"It's been a strong {int(tenure)}+ years partnering with {company}."
    else:
        tenure_text = f"It's great having {company} on the platform."

    headroom_text = ""
    if pd.notna(headroom) and headroom and headroom >= 5:
        headroom_text = (
            f" With {int(deployed)} of your {int(row['nyc_location_count'])} NYC locations "
            "live on 7shifts today, there's still real room to grow together."
        )

    middle = (
        f"On {SUMMIT_DATE}, we're hosting an invite-only NYC Hospitality Summit. "
        "30 of the city's top operators trading notes on labor, multi-unit scaling, "
        "and the operational playbooks that actually work. No pitches, just peers."
    )

    close = (
        "I'd love to have you in the room and grab 15 minutes to walk through "
        "what's coming on the platform that's relevant for where you're heading. "
        "Can I hold a seat?"
    )

    return f"""Hi [Ops Director],

{tenure_text} Given your {loc_phrase}, this one is squarely for you.{headroom_text}

{middle}

{close}

Best,
[AE Name]
7shifts | NYC Team"""


def draft_advocate(row):
    company = row["company_name"]
    tenure = row.get("customer_tenure_yrs")
    loc_phrase = _location_phrase(row.get("nyc_location_count"), row.get("primary_cuisine"))
    rating_phrase = _format_rating(row.get("avg_rating"), row.get("total_reviews"))

    tenure_text = ""
    if pd.notna(tenure) and tenure >= 3:
        tenure_text = f"after {int(tenure)}+ years of partnership"

    hook = f"What {company} has built across its {loc_phrase}"
    if rating_phrase:
        hook += f", with a {rating_phrase}"
    hook += ", is exactly the kind of operator the rest of NYC hospitality wants to learn from."

    middle = (
        f"On {SUMMIT_DATE} we're hosting an invite-only Hospitality Summit in NYC. "
        "30 of the city's top operators, and we'd love to have your voice at the table. "
        "Not a pitch event. A real conversation between peers on what scaling looks like in this market."
    )

    close_lead = (
        f"Your perspective {tenure_text} would carry real weight in the room."
        if tenure_text
        else "Your perspective would carry real weight in the room."
    )
    close = f"{close_lead} Can I hold a seat for you?"

    return f"""Hi [Ops Director],

{hook}

{middle}

{close}

Best,
[AE Name]
7shifts | NYC Team"""


def generate_drafts(invite_df):
    drafts = []
    for _, row in invite_df.iterrows():
        seg = row["segment"]
        if seg == "Acquire":
            drafts.append(draft_acquire(row))
        elif seg == "Expand":
            drafts.append(draft_expand(row))
        elif seg == "Advocate":
            drafts.append(draft_advocate(row))
        else:
            drafts.append("")
    invite_df = invite_df.copy()
    invite_df["invitation_draft"] = drafts
    return invite_df


def main():
    invite = pd.read_csv(OUT / "invite_shortlist_raw.csv")
    invite = generate_drafts(invite)
    invite.to_csv(OUT / "invite_shortlist_with_drafts.csv", index=False)

    print(f"Generated {len(invite)} drafts.")
    for seg in ("Acquire", "Expand", "Advocate"):
        sample = invite[invite["segment"] == seg].iloc[0]
        print(f"\n--- {seg}: {sample['company_name']} ---")
        print(sample["invitation_draft"])


if __name__ == "__main__":
    main()
