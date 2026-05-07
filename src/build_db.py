"""
Build the SQLite database used by the rest of the pipeline.

Reads the three source spreadsheets in ./data and writes 7shifts_nyc_data.db.
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB = DATA / "7shifts_nyc_data.db"


def build():
    if DB.exists():
        DB.unlink()

    companies = pd.read_excel(DATA / "companies.xlsx")
    locations = pd.read_excel(DATA / "locations.xlsx")
    crm = pd.read_excel(DATA / "crm_accounts.xlsx")

    crm["customer_since"] = pd.to_datetime(crm["customer_since"]).dt.strftime("%Y-%m-%d")

    conn = sqlite3.connect(DB)
    companies.to_sql("companies", conn, index=False, if_exists="replace")
    locations.to_sql("locations", conn, index=False, if_exists="replace")
    crm.to_sql("crm_accounts", conn, index=False, if_exists="replace")

    conn.execute("CREATE INDEX idx_loc_account ON locations(account_id)")
    conn.execute("CREATE INDEX idx_co_account ON companies(account_id)")
    conn.execute("CREATE INDEX idx_crm_id ON crm_accounts(company_id)")
    conn.commit()

    for table in ("companies", "locations", "crm_accounts"):
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {n:,} rows")

    conn.close()
    print(f"\nDB written to {DB}")


if __name__ == "__main__":
    build()
