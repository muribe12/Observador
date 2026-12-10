"""Export DB tables to parquet files for Streamlit Cloud deployment."""
import os
import pandas as pd
from sqlalchemy import create_engine
from pathlib import Path

DB_URL = os.environ['DB_URL']
OUT = Path("streamlit_app/data")
OUT.mkdir(parents=True, exist_ok=True)

engine = create_engine(DB_URL)

SCHEMAS = {
    "sicop_2100042002": "2100042002",
    "sicop_3014042058": "3014042058",
    "sicop_3014042053": "3014042053",
}

TABLES = ["adjudicaciones", "contratos", "ordenes_pedido", "detalle_pliego", "proveedores", "ofertas"]

for schema, cedula in SCHEMAS.items():
    for tbl in TABLES:
        df = pd.read_sql(f'SELECT * FROM {schema}."{tbl}"', engine)
        df.columns = [c.lower().strip() for c in df.columns]
        out_path = OUT / f"{cedula}_{tbl}.parquet"
        df.to_parquet(out_path, index=False)
        print(f"  {out_path.name}: {len(df):,} rows, {out_path.stat().st_size/1024:.0f} KB")

engine.dispose()
print("\nDone.")
