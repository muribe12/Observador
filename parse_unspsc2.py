"""Parse UNSPSC catalog and find matching product codes"""
import pandas as pd
import psycopg2

df = pd.read_excel("data/unspsc_catalog.xlsx")
print(f"Total rows: {len(df)}")
print(f"\nCode value types and ranges:")
print(df['Code'].dtype)

# Show all entries where Code looks like our UNSPSC codes (8+ digits)
# The Code column might be numeric - let's check
print(f"\nMin Code: {df['Code'].min()}, Max Code: {df['Code'].max()}")
print(f"\nSample of numeric codes > 10000000:")
big_codes = df[df['Code'] > 10000000]
print(f"  Count: {len(big_codes)}")
print(big_codes.head(20).to_string())

# Find segment 92 entries
print(f"\n{'='*60}")
print("Codes starting with 92:")
seg92 = df[(df['Code'] >= 92000000) & (df['Code'] < 93000000)]
print(f"  Count: {len(seg92)}")
print(seg92.head(30).to_string())

# Find segment 90 entries
print(f"\n{'='*60}")
print("Codes starting with 90:")
seg90 = df[(df['Code'] >= 90000000) & (df['Code'] < 91000000)]
print(f"  Count: {len(seg90)}")
print(seg90.head(20).to_string())

# Check all code levels
print(f"\n{'='*60}")
print("Code level distribution:")
df['code_str'] = df['Code'].astype(str)
df['code_len'] = df['code_str'].str.len()
print(df.groupby('code_len').size())
