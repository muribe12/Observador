import pandas as pd
from pathlib import Path

data = Path("streamlit_app/data")
for tbl in ["detalle_pliego", "ofertas", "adjudicaciones", "contratos", "ordenes_pedido", "proveedores"]:
    p = data / f"3014042053_{tbl}.parquet"
    if p.exists():
        df = pd.read_parquet(p)
        print(f"\n== {tbl} == rows={len(df)}")
        print(list(df.columns))
    else:
        print(f"\n== {tbl} == MISSING")
