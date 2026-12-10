"""Download full detalle_pliego to build NÚMERO PROCEDIMIENTO → DESCRIPCIÓN mapping"""
import os
import requests
import zipfile
import io
import pandas as pd
import psycopg2
import time
from datetime import datetime, timedelta
import calendar

session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})
session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_DC_CONTROLLER_CSV.java"

def quarterly_chunks(start, end):
    chunks = []
    cur = start
    while cur < end:
        month = cur.month + 2
        year = cur.year + (month - 1) // 12
        month = ((month - 1) % 12) + 1
        day = calendar.monthrange(year, month)[1]
        quarter_end = datetime(year, month, day)
        chunk_end = min(quarter_end, end)
        chunks.append((cur.strftime('%d%m%Y'), chunk_end.strftime('%d%m%Y')))
        cur = chunk_end + timedelta(days=1)
    return chunks

chunks = quarterly_chunks(datetime(2020, 1, 1), datetime(2026, 5, 29))
print(f"Total chunks: {len(chunks)}")

all_frames = []
for i, (start, end) in enumerate(chunks):
    print(f"  Chunk {i+1}/{len(chunks)}: {start} - {end}", end=" ")
    
    try:
        resp = session.post(URL, data={
            'cmd': 'create',
            'bgnYmdDC': start, 'endYmdDC': end,
            'instNmDC': '', 'instCdDC': '3014042058',
            'instCartelNoDC': '', 'proceTypeDC': '',
        }, timeout=300)
        zip_name = resp.text.strip()
        
        if not zip_name.endswith('.zip'):
            print(f"-> no zip: {zip_name[:100]}")
            continue
        
        resp2 = session.get(URL, params={'cmd': 'download', 'fileZipName': zip_name}, timeout=300)
        
        if resp2.status_code == 200 and len(resp2.content) > 100:
            zf = zipfile.ZipFile(io.BytesIO(resp2.content))
            for fname in zf.namelist():
                with zf.open(fname) as f:
                    content = f.read().decode('utf-8', errors='replace')
                    lines = content.split('\n')
                    if len(lines) > 2:
                        # Parse CSV (semicolon delimited, skip title row)
                        from io import StringIO
                        csv_content = '\n'.join(lines[1:])  # skip title row
                        df = pd.read_csv(StringIO(csv_content), sep=';', quotechar='"',
                                        on_bad_lines='skip')
                        if not df.empty:
                            all_frames.append(df)
                            print(f"-> {len(df)} rows")
                        else:
                            print("-> empty")
                    else:
                        print("-> no data")
        else:
            print(f"-> download failed ({resp2.status_code})")
    except Exception as e:
        print(f"-> ERROR: {e}")
    
    if i < len(chunks) - 1:
        time.sleep(3)

if all_frames:
    combined = pd.concat(all_frames, ignore_index=True)
    # Remove duplicates
    combined = combined.drop_duplicates()
    print(f"\nTotal detalle_pliego records: {len(combined)}")
    print(f"Columns: {list(combined.columns)}")
    
    # Save to CSV
    combined.to_csv("data/detalle_pliego_full.csv", index=False)
    print("Saved to data/detalle_pliego_full.csv")
    
    # Show description column
    desc_col = [c for c in combined.columns if 'descripci' in c.lower()]
    proc_col = [c for c in combined.columns if 'procedimiento' in c.lower()]
    print(f"\nDescription column: {desc_col}")
    print(f"Procedure column: {proc_col}")
    
    if desc_col and proc_col:
        lookup = combined[[proc_col[0], desc_col[0]]].drop_duplicates()
        print(f"Unique procedure→description mappings: {len(lookup)}")
        print("\nSample mappings:")
        for _, row in lookup.head(10).iterrows():
            print(f"  {row[proc_col[0]]}: {row[desc_col[0]][:80]}")
    
    # Load into database
    print("\nLoading into sicop_3014042058.detalle_pliego...")
    conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                            user='postgres', password=os.environ['DB_PASSWORD'])
    conn.autocommit = True
    cur = conn.cursor()
    
    # Create table
    cols_sql = ', '.join(f'"{c}" TEXT' for c in combined.columns)
    cur.execute(f'DROP TABLE IF EXISTS sicop_3014042058.detalle_pliego')
    cur.execute(f'CREATE TABLE sicop_3014042058.detalle_pliego ({cols_sql})')
    
    # Load data using COPY
    from io import StringIO
    buf = StringIO()
    combined.to_csv(buf, index=False, header=False, sep='\t', na_rep='')
    buf.seek(0)
    cols_list = ', '.join(f'"{c}"' for c in combined.columns)
    cur.copy_expert(f"COPY sicop_3014042058.detalle_pliego ({cols_list}) FROM STDIN WITH (FORMAT CSV, DELIMITER E'\\t')", buf)
    
    cur.execute("SELECT COUNT(*) FROM sicop_3014042058.detalle_pliego")
    print(f"Loaded {cur.fetchone()[0]} rows into sicop_3014042058.detalle_pliego")
    
    # Create index on procedure number
    if proc_col:
        cur.execute(f'CREATE INDEX idx_detalle_pliego_proc ON sicop_3014042058.detalle_pliego ("{proc_col[0]}")')
        print(f"Index created on {proc_col[0]}")
    
    conn.close()
else:
    print("\nNo data downloaded!")
