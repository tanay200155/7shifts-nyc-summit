"""
Franchise and non-restaurant detection. Walks the largest companies by
location count to identify franchise patterns, and computes per-company
restaurant percentage to spot retail/pharmacy contamination in the vendor list.
"""
import pandas as pd
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
companies = pd.read_excel(DATA / "companies.xlsx")
locations = pd.read_excel(DATA / "locations.xlsx")
crm = pd.read_excel(DATA / "crm_accounts.xlsx")

# Top 50 by location count = likely franchise zone
print("=" * 70)
print("TOP 50 by num_locations (likely franchise heavy)")
print("=" * 70)
top = companies.sort_values('num_locations', ascending=False).head(50)
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)
print(top[['company_name', 'num_locations', 'pos_vendor', 'website']].to_string())

print("\n" + "=" * 70)
print("Companies with 100+ locations: count and sample names")
print("=" * 70)
big = companies[companies['num_locations'] >= 100]
print(f"Total: {len(big)}")

print("\n" + "=" * 70)
print("Non-restaurant business_types in locations")
print("=" * 70)
# What business_types should we exclude?
non_restaurant_keywords = [
    'Health & Beauty Retail', 'Apparel & Shoes', 'General Merchandise',
    'Hobbies', 'Diagnostics', 'Electronics', 'Fitness', 'Sleep & Nutrition',
    'Hair Salon', 'Jewelry', 'Home & Garden', 'Building Materials',
    'Specialty Care', 'Beauty Salon', 'Sports & Outdoors', 'Books & Music',
    'Wholesale Food', 'Installation & Repair', 'Massage & Spa',
    'Gas & Convenience', 'Primary Care', 'Tattoos', 'Auto Repair',
    'Drug Store', 'Department Store', 'Vitamin Supplements'
]

# Find companies that have ANY non-restaurant locations
print("\nLooking at how many companies have non-restaurant locations...")
print("\nDistinct business_types (clean form):")
print(locations['business_type'].str.strip('[]"').value_counts().head(40))

print("\n" + "=" * 70)
print("Restaurant vs non-restaurant by company")
print("=" * 70)
# Which companies are MOSTLY non-restaurant?
restaurant_types = {'Restaurant', 'Coffee Shop', 'Dessert & Bakery', 'Juice Bar', 'Bar'}
locations['biz_type_clean'] = locations['business_type'].str.strip('[]"')
locations['is_restaurant'] = locations['biz_type_clean'].isin(restaurant_types)

co_pct_restaurant = locations.groupby('account_id').agg(
    total_locs=('location_id', 'count'),
    rest_locs=('is_restaurant', 'sum')
).reset_index()
co_pct_restaurant['pct_restaurant'] = co_pct_restaurant['rest_locs'] / co_pct_restaurant['total_locs']

# Companies where <50% locations are restaurants
non_rest_co = co_pct_restaurant[co_pct_restaurant['pct_restaurant'] < 0.5]
print(f"Companies with <50% restaurant locations: {len(non_rest_co)}")

# Merge in names
non_rest_named = non_rest_co.merge(companies[['account_id', 'company_name', 'num_locations']], on='account_id')
print(non_rest_named.sort_values('total_locs', ascending=False).head(30).to_string())
