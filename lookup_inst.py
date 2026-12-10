import os
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()
cur.execute("SELECT * FROM sicop_3014042058.instituciones WHERE \"Cédula\" = '3014042053'")
r = cur.fetchone()
print(f"Institution: {r}")
conn.close()
