import os
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Schema 1 - all caps
cur.execute("""SELECT "DESIERTO", COUNT(*) FROM sicop_3014042058.adjudicaciones GROUP BY 1""")
print(f'sicop_3014042058 DESIERTO: {cur.fetchall()}')

# Schema 2 - mixed case
cur.execute("""SELECT "Desierto", COUNT(*) FROM sicop_3014042053.adjudicaciones GROUP BY 1""")
print(f'sicop_3014042053 Desierto: {cur.fetchall()}')

# Check unique procedure count
cur.execute("""SELECT COUNT(DISTINCT "NÚMERO DE PROCEDIMIENTO") FROM sicop_3014042058.adjudicaciones""")
print(f'sicop_3014042058 unique procedures: {cur.fetchone()[0]}')

cur.execute("""SELECT COUNT(DISTINCT "Número de procedimiento") FROM sicop_3014042053.adjudicaciones""")
print(f'sicop_3014042053 unique procedures: {cur.fetchone()[0]}')

conn.close()
