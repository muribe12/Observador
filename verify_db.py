"""Verify the sicop_3014042058 schema in the database"""
import os
import psycopg2

conn = psycopg2.connect(
    host='localhost', port=5432, database='sicop_open_data',
    user='postgres', password=os.environ['DB_PASSWORD']
)
cur = conn.cursor()

print("=" * 70)
print("  SCHEMA VERIFICATION: sicop_3014042058")
print("  Municipalidad de San Jose")
print("=" * 70)

# Verify schema exists
cur.execute(
    "SELECT EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'sicop_3014042058')"
)
print(f"\nSchema exists: {cur.fetchone()[0]}")

# List all tables and row counts
cur.execute("""
    SELECT table_name
    FROM information_schema.tables
    WHERE table_schema = 'sicop_3014042058'
    ORDER BY table_name
""")
tables = [r[0] for r in cur.fetchall()]
print(f"\nTables ({len(tables)}):")

total = 0
for tbl in tables:
    cur.execute(f'SELECT COUNT(*) FROM sicop_3014042058."{tbl}"')
    count = cur.fetchone()[0]
    total += count
    
    # Get column count
    cur.execute("""
        SELECT COUNT(*) FROM information_schema.columns
        WHERE table_schema = 'sicop_3014042058' AND table_name = %s
    """, (tbl,))
    col_count = cur.fetchone()[0]
    
    print(f"  {tbl:30s} {count:>8,} rows  ({col_count} columns)")

print(f"  {'TOTAL':30s} {total:>8,} rows")

# Show sample columns for main tables
for tbl in ['contratos', 'ofertas', 'adjudicaciones']:
    if tbl in tables:
        cur.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'sicop_3014042058' AND table_name = %s
            ORDER BY ordinal_position
        """, (tbl,))
        cols = [r[0] for r in cur.fetchall()]
        print(f"\n  {tbl} columns: {cols}")

# Check pipeline_runs
if 'pipeline_runs' in tables:
    cur.execute("SELECT * FROM sicop_3014042058.pipeline_runs ORDER BY run_id DESC LIMIT 1")
    row = cur.fetchone()
    if row:
        print(f"\nLatest pipeline run:")
        print(f"  Timestamp: {row[1]}")
        print(f"  Records: {row[5]}")
        print(f"  Status: {row[6]}")
        print(f"  Duration: {row[7]}s")

# Show indexes
cur.execute("""
    SELECT indexname FROM pg_indexes
    WHERE schemaname = 'sicop_3014042058'
    ORDER BY indexname
""")
indexes = [r[0] for r in cur.fetchall()]
print(f"\nIndexes ({len(indexes)}):")
for idx in indexes:
    print(f"  {idx}")

print("\n" + "=" * 70)
print("  VERIFICATION COMPLETE")
print("=" * 70)

conn.close()
