"""
Field-level distributions. Looking at value counts and coverage on the
fields that matter for the pipeline: business_type, cuisine_type, state,
ratings, price_tier, POS, plan_name. Used to confirm what signals are
actually usable before designing the eligibility filter and segmentation.
"""
import pandas as pd
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
companies = pd.read_excel(DATA / "companies.xlsx")
locations = pd.read_excel(DATA / "locations.xlsx")
crm = pd.read_excel(DATA / "crm_accounts.xlsx")

print("=" * 70)
print("LOCATIONS: business_type distribution (looking for non-restaurants)")
print("=" * 70)
print(locations['business_type'].value_counts().head(30))

print("\n" + "=" * 70)
print("LOCATIONS: cuisine_type distribution")
print("=" * 70)
print(locations['cuisine_type'].value_counts().head(30))

print("\n" + "=" * 70)
print("LOCATIONS: NYC presence (state = NY)")
print("=" * 70)
print(locations['state'].value_counts().head(15))
print(f"\nNY locations: {(locations['state'] == 'NY').sum()}")
print(f"Unique companies with NY locations: {locations[locations['state']=='NY']['account_id'].nunique()}")

print("\n" + "=" * 70)
print("LOCATIONS: NYC city values")
print("=" * 70)
ny = locations[locations['state'] == 'NY']
print(ny['city'].value_counts().head(20))

print("\n" + "=" * 70)
print("LOCATIONS: Instagram, FB, email, phone — confirm 100% null?")
print("=" * 70)
for col in ['instagram_url', 'facebook_url', 'email', 'phone', 'google_place_url']:
    non_null = locations[col].notna().sum()
    print(f"  {col}: {non_null} non-null / {len(locations)}")

print("\n" + "=" * 70)
print("LOCATIONS: review_rating + price_tier coverage")
print("=" * 70)
print(f"  review_rating non-null: {locations['review_rating'].notna().sum()} / {len(locations)}")
print(f"  price_tier non-null: {locations['price_tier'].notna().sum()} / {len(locations)}")
print(f"  rating distribution:\n{locations['review_rating'].describe()}")
print(f"  price_tier values:\n{locations['price_tier'].value_counts(dropna=False)}")

print("\n" + "=" * 70)
print("LOCATIONS: pos_vendors values (sample)")
print("=" * 70)
print(locations['pos_vendors'].value_counts().head(20))

print("\n" + "=" * 70)
print("COMPANIES: pos_vendor values")
print("=" * 70)
print(companies['pos_vendor'].value_counts(dropna=False).head(20))

print("\n" + "=" * 70)
print("COMPANIES: city distribution")
print("=" * 70)
print(companies['city'].value_counts().head(15))

print("\n" + "=" * 70)
print("COMPANIES: num_locations distribution")
print("=" * 70)
print(companies['num_locations'].describe())
print(f"\nLocation count buckets:")
print(f"  1 location: {(companies['num_locations'] == 1).sum()}")
print(f"  2-5: {((companies['num_locations'] >= 2) & (companies['num_locations'] <= 5)).sum()}")
print(f"  6-20: {((companies['num_locations'] >= 6) & (companies['num_locations'] <= 20)).sum()}")
print(f"  21-100: {((companies['num_locations'] >= 21) & (companies['num_locations'] <= 100)).sum()}")
print(f"  100+: {(companies['num_locations'] > 100).sum()}")

print("\n" + "=" * 70)
print("CRM: plan_name distribution")
print("=" * 70)
print(crm['plan_name'].value_counts())

print("\n" + "=" * 70)
print("CRM: locations_in_7shifts distribution")
print("=" * 70)
print(crm['locations_in_7shifts'].describe())

print("\n" + "=" * 70)
print("CRM sample rows (full)")
print("=" * 70)
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)
print(crm.head(10))
