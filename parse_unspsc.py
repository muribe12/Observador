"""Parse UNGM UNSPSC catalog and match to our product codes"""
import pandas as pd
import psycopg2

# Load the UNSPSC catalog
df = pd.read_excel("data/unspsc_catalog.xlsx")
print(f"UNSPSC catalog: {len(df)} rows")
print(f"Columns: {list(df.columns)}")
print(f"\nSample rows:")
print(df.head(10).to_string())

# Check how the codes are structured
print(f"\nCode column dtype: {df.iloc[:, 0].dtype}")
print(f"Sample codes: {df.iloc[:5, 0].tolist()}")
