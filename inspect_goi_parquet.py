import pandas as pd
import os

DATA = os.path.join("streamlit_app", "data")
for name in ["3014042051_detalle_pliego.parquet", "3014042051_ofertas.parquet"]:
    p = os.path.join(DATA, name)
    df = pd.read_parquet(p)
    print(f"\n== {name} == rows={len(df)}")
    print(list(df.columns))
    print(df.head(3).to_string())
