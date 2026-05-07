"""
CRM-to-vendor join testing. Validates the four-tier match strategy
(domain, exact name, compact name, fuzzy tokens) on the actual data
before promoting it into the production pipeline.
"""
import pandas as pd
from pathlib import Path
import re

DATA = Path(__file__).resolve().parent.parent / "data"
companies = pd.read_excel(DATA / "companies.xlsx")
crm = pd.read_excel(DATA / "crm_accounts.xlsx")

def normalize_domain(d):
    if pd.isna(d):
        return None
    d = str(d).lower().strip()
    d = re.sub(r'^https?://', '', d)
    d = re.sub(r'^www\.', '', d)
    d = d.split('/')[0]
    d = d.rstrip('/')
    return d if d else None

def normalize_name(n):
    if pd.isna(n):
        return None
    n = str(n).lower().strip()
    n = re.sub(r'\b(llc|inc|corp|group|nyc|operations|hospitality|the|co|company)\b', '', n)
    n = re.sub(r'[^\w\s]', ' ', n)
    n = re.sub(r'\s+', ' ', n).strip()
    return n if n else None

crm['domain_norm'] = crm['domain'].apply(normalize_domain)
crm['name_norm'] = crm['company_name'].apply(normalize_name)
companies['domain_norm'] = companies['website'].apply(normalize_domain)
companies['name_norm'] = companies['company_name'].apply(normalize_name)

# Domain match — only join where both are non-null
crm_with_domain = crm[crm['domain_norm'].notna()].copy()
co_lookup = companies[companies['domain_norm'].notna()][['account_id', 'company_name', 'domain_norm', 'num_locations']].copy()

domain_matched = crm_with_domain.merge(co_lookup, on='domain_norm', how='left', suffixes=('_crm', '_co'))
print("Domain match results:")
print(f"  CRM rows with domain: {len(crm_with_domain)}")
print(f"  CRM rows with domain match found: {domain_matched['account_id'].notna().sum()}")
print(domain_matched[['company_name_crm', 'company_name_co', 'domain_norm']].to_string())

print("\n\nName match for unmatched / no-domain CRM rows:")
matched_ids = set(domain_matched[domain_matched['account_id'].notna()]['company_id'])
remaining = crm[~crm['company_id'].isin(matched_ids)].copy()
print(f"  Need name match for: {len(remaining)} CRM rows")

co_name_lookup = companies[['account_id', 'company_name', 'name_norm', 'num_locations']].copy()
name_matched = remaining.merge(co_name_lookup, on='name_norm', how='left', suffixes=('_crm', '_co'))
matched_n = name_matched[name_matched['account_id'].notna()]
print(f"  Direct name matches: {len(matched_n)}")
if len(matched_n) > 0:
    print(matched_n[['company_name_crm', 'company_name_co', 'name_norm']].to_string())

# Still unmatched
all_matched = matched_ids | set(matched_n['company_id'])
still = crm[~crm['company_id'].isin(all_matched)]
print(f"\n\nStill unmatched: {len(still)} CRM rows")
print(still[['company_id', 'company_name', 'domain', 'name_norm']].to_string())

# Try fuzzy match on these
print("\n\n--- Fuzzy match attempt for stragglers ---")
# Search if any company name contains the CRM name
for _, row in still.iterrows():
    nn = row['name_norm']
    if not nn:
        continue
    # tokens that are at least 4 chars
    tokens = [t for t in nn.split() if len(t) >= 4]
    if not tokens:
        continue
    # find companies whose normalized name contains any token
    for t in tokens:
        candidates = companies[companies['name_norm'].str.contains(rf'\b{re.escape(t)}\b', regex=True, na=False)]
        if 0 < len(candidates) <= 5:
            print(f"\nCRM: {row['company_name']}  (token: {t})")
            print(candidates[['account_id', 'company_name', 'name_norm', 'num_locations']].head(5).to_string())
            break
