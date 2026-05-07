"""
Initial data audit. Schema, row counts, dtypes, null distribution.
Run before doing anything else to understand what's in the three source tables.
"""
import pandas as pd
import sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# Load
companies = pd.read_excel(DATA / "companies.xlsx")
locations = pd.read_excel(DATA / "locations.xlsx")
crm = pd.read_excel(DATA / "crm_accounts.xlsx")

print("=" * 70)
print("COMPANIES")
print("=" * 70)
print(f"Rows: {len(companies)}")
print(f"Columns: {list(companies.columns)}")
print(f"\nDtypes:\n{companies.dtypes}")
print(f"\nNulls:\n{companies.isnull().sum()}")
print(f"\nHead:\n{companies.head(3)}")

print("\n" + "=" * 70)
print("LOCATIONS")
print("=" * 70)
print(f"Rows: {len(locations)}")
print(f"Columns: {list(locations.columns)}")
print(f"\nDtypes:\n{locations.dtypes}")
print(f"\nNulls:\n{locations.isnull().sum()}")
print(f"\nHead:\n{locations.head(3)}")

print("\n" + "=" * 70)
print("CRM_ACCOUNTS")
print("=" * 70)
print(f"Rows: {len(crm)}")
print(f"Columns: {list(crm.columns)}")
print(f"\nDtypes:\n{crm.dtypes}")
print(f"\nNulls:\n{crm.isnull().sum()}")
print(f"\nHead:\n{crm.head(3)}")
