import os
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()
cur.execute("""
    SELECT table_schema, table_name
    FROM information_schema.tables
    WHERE table_schema = 'sicop_3014042058' AND table_type = 'BASE TABLE'
    ORDER BY table_name
""")
tables = cur.fetchall()
for schema, tbl in tables:
    cur.execute(f'SELECT COUNT(*) FROM {schema}."{tbl}"')
    cnt = cur.fetchone()[0]
    print(f'{schema}.{tbl}: {cnt} rows')
conn.close()
