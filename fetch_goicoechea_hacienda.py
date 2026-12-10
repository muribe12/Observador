"""
Goicoechea partial extractor — Ministerio de Hacienda open data (datos.go.cr).

SICOP's open-data portal is down, but Hacienda republishes several SICOP
datasets as XLSX on the national portal (datos.go.cr). This script downloads
the datasets the dashboard can use (detalle_pliego, ofertas), filters them to
Municipalidad de Goicoechea (cedula 3014042051), maps the Hacienda column names
to the dashboard's expected schema, and writes parquet files directly into
streamlit_app/data/ so the Streamlit app can display partial data.

NOTE: Hacienda does NOT publish adjudicaciones/contratos/ordenes_pedido, so the
dashboard's adjudication analysis stays empty until SICOP recovers (handled by
the SICOP_Goicoechea_Retry scheduled task, which loads the full set).

Usage:
    python fetch_goicoechea_hacienda.py
"""
import io
import sys
import logging
from pathlib import Path

import requests
import pandas as pd

CEDULA = "3014042051"
BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "streamlit_app" / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)

log_dir = BASE_DIR / "logs"
log_dir.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_dir / "fetch_goicoechea_hacienda.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# Hacienda XLSX resource URLs (from datos.go.cr CKAN API).
DETALLE_PLIEGO_URL = (
    "https://datos.go.cr/dataset/59be358e-c837-47b8-afd3-64294c63d086/resource/"
    "b4b5c794-33fe-44f1-8afb-19f0093f0b57/download/"
    "2-detalle-pliego-de-condiciones-glinny-mondragon.xlsx"
)
OFERTAS_URLS = [
    "https://datos.go.cr/dataset/d5a218f7-fbf2-4274-b02d-76aa253b7b80/resource/"
    "ff745b26-be6e-4a78-a599-d89cf12b3ebb/download/5.1-ofertas-2022-glinny-mondragon.xlsx",
    "https://datos.go.cr/dataset/2590c99b-1bab-438e-b45f-53b8b3581803/resource/"
    "064a0373-cebd-40e4-8b6b-782bc47bebbd/download/5.2-ofertas-2023-glinny-mondragon.xlsx",
    "https://datos.go.cr/dataset/b403553b-bee2-4764-8189-c675ee4fe355/resource/"
    "66dbb02f-b3b9-4d50-9788-01e97e7df665/download/5.3-ofertas-2024-glinny-mondragon.xlsx",
]

# Hacienda (uppercase) -> dashboard (lowercase, accented) column names.
DETALLE_PLIEGO_MAP = {
    "CEDULA_INSTITUCION": "cédula institución",
    "NRO_PROCEDIMIENTO": "número procedimiento",
    "COD_UNIDAD_COMPRA": "cod unidad compra",
    "NOMBRE_UNIDAD_COMPRA": "nombre unidad compra",
    "TIPO_PROCEDIMIENTO": "tipo procedimiento",
    "MODALIDAD_PROCEDIMIENTO": "modalidad procedimiento",
    "EXCEPCION_CD": "excepción cd",
    "DESCRIPCION": "descripción",
    "PAGO_ADELANTADO_PYMES": "pago adelantado pymes",
    "FECHA_INVITACION": "fecha invitación",
    "FECHA_INICIO_RECEPCION": "fecha inicio recepción",
    "FECHA_CIERRE_RECEPCION": "fecha cierre recepción",
    "FECHA_APERTURA": "fecha apertura",
}

OFERTAS_MAP = {
    "NRO_PROCEDIMIENTO": "número de procedimiento",
    "NUMERO_PROCEDIMIENTO": "número de procedimiento",
    "CEDULA_PROVEEDOR": "cédula proveedor",
    "FECHA_PRESENTA_OFERTA": "fecha presenta oferta",
    "FECHA_PRESENTACION_OFERTA": "fecha presenta oferta",
    "TIPO_OFERTA": "tipo oferta",
    "ID_CONSORCIO": "id consorcio",
    "ELEGIBLE": "elegible",
    "ESTADO": "estado",
    "IDENTIFICADOR": "identificador",
}


def download_xlsx(url: str) -> pd.DataFrame:
    log.info("Downloading %s ...", url.rsplit("/", 1)[-1])
    resp = requests.get(url, timeout=600)
    resp.raise_for_status()
    log.info("  %.1f MB downloaded; parsing XLSX (may be slow)...", len(resp.content) / 1e6)
    df = pd.read_excel(io.BytesIO(resp.content), dtype=str)
    log.info("  parsed: %d rows, %d cols", len(df), len(df.columns))
    return df


def find_cedula_col(df: pd.DataFrame) -> str | None:
    for c in df.columns:
        cl = str(c).upper()
        if "CEDULA" in cl and ("INSTITU" in cl or cl == "CEDULA_INSTITUCION"):
            return c
    # fallback: any column that contains the target cedula
    for c in df.columns:
        try:
            if (df[c].astype(str).str.replace("-", "", regex=False).str.strip() == CEDULA).any():
                return c
        except Exception:
            pass
    return None


def filter_goicoechea(df: pd.DataFrame) -> pd.DataFrame:
    col = find_cedula_col(df)
    if col is None:
        log.warning("  no institution-cedula column found; returning empty")
        return df.iloc[0:0]
    mask = df[col].astype(str).str.replace("-", "", regex=False).str.strip() == CEDULA
    out = df[mask].copy()
    log.info("  filtered Goicoechea: %d rows (via column '%s')", len(out), col)
    return out


def apply_mapping(df: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    rename = {c: mapping[str(c).upper()] for c in df.columns if str(c).upper() in mapping}
    df = df.rename(columns=rename)
    unmapped = [c for c in df.columns if c not in mapping.values()]
    if unmapped:
        log.info("  unmapped columns kept as-is: %s", unmapped)
    return df


def main() -> int:
    log.info("=" * 70)
    log.info("GOICOECHEA partial extractor via Hacienda (datos.go.cr)")
    log.info("=" * 70)

    # ── detalle_pliego ──
    try:
        dp = download_xlsx(DETALLE_PLIEGO_URL)
        dp = filter_goicoechea(dp)
        dp = apply_mapping(dp, DETALLE_PLIEGO_MAP)
        if "fecha publicación" not in dp.columns and "fecha invitación" in dp.columns:
            dp["fecha publicación"] = dp["fecha invitación"]
        out = OUT_DIR / f"{CEDULA}_detalle_pliego.parquet"
        dp.to_parquet(out, index=False)
        log.info("SAVED %s: %d rows", out.name, len(dp))
    except Exception as exc:  # noqa: BLE001
        log.error("detalle_pliego failed: %s", exc)

    # ── ofertas (multi-year) ──
    try:
        frames = []
        for url in OFERTAS_URLS:
            try:
                of = download_xlsx(url)
                of = filter_goicoechea(of)
                frames.append(of)
            except Exception as exc:  # noqa: BLE001
                log.warning("  ofertas year failed (%s): %s", url.rsplit("/", 1)[-1], exc)
        if frames:
            ofertas = pd.concat(frames, ignore_index=True)
            ofertas = apply_mapping(ofertas, OFERTAS_MAP)
            out = OUT_DIR / f"{CEDULA}_ofertas.parquet"
            ofertas.to_parquet(out, index=False)
            log.info("SAVED %s: %d rows", out.name, len(ofertas))
        else:
            log.warning("ofertas: no data")
    except Exception as exc:  # noqa: BLE001
        log.error("ofertas failed: %s", exc)

    log.info("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
