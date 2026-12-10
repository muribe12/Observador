"""Extract institution-level SICOP tender details and bids from Hacienda XLSX data."""

import argparse
import io
import logging
from pathlib import Path

import pandas as pd
import requests


DATA_DIR = Path(__file__).parent / "data"
DETAIL_URL = (
    "https://datos.go.cr/dataset/59be358e-c837-47b8-afd3-64294c63d086/resource/"
    "b4b5c794-33fe-44f1-8afb-19f0093f0b57/download/"
    "2-detalle-pliego-de-condiciones-glinny-mondragon.xlsx"
)
OFFER_URLS = [
    "https://datos.go.cr/dataset/d5a218f7-fbf2-4274-b02d-76aa253b7b80/resource/"
    "ff745b26-be6e-4a78-a599-d89cf12b3ebb/download/5.1-ofertas-2022-glinny-mondragon.xlsx",
    "https://datos.go.cr/dataset/2590c99b-1bab-438e-b45f-53b8b3581803/resource/"
    "064a0373-cebd-40e4-8b6b-782bc47bebbd/download/5.2-ofertas-2023-glinny-mondragon.xlsx",
    "https://datos.go.cr/dataset/b403553b-bee2-4764-8189-c675ee4fe355/resource/"
    "66dbb02f-b3b9-4d50-9788-01e97e7df665/download/5.3-ofertas-2024-glinny-mondragon.xlsx",
]
DETAIL_MAP = {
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
OFFER_MAP = {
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)


def download_xlsx(url: str) -> pd.DataFrame:
    log.info("Downloading %s", url.rsplit("/", 1)[-1])
    response = requests.get(url, timeout=600)
    response.raise_for_status()
    log.info("Downloaded %.1f MB; parsing", len(response.content) / 1e6)
    return pd.read_excel(io.BytesIO(response.content), dtype=str)


def filter_institution(frame: pd.DataFrame, cedula: str) -> pd.DataFrame:
    institution_column = next(
        (column for column in frame.columns if "CEDULA" in str(column).upper()
         and "INSTITU" in str(column).upper()),
        None,
    )
    if institution_column is None:
        raise ValueError("Hacienda dataset has no institution ID column")
    normalized = frame[institution_column].astype(str).str.replace("-", "", regex=False).str.strip()
    filtered = frame[normalized == cedula].copy()
    log.info("Filtered %d rows for institution %s", len(filtered), cedula)
    return filtered


def apply_mapping(frame: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    rename = {
        column: mapping[str(column).upper()]
        for column in frame.columns
        if str(column).upper() in mapping
    }
    return frame.rename(columns=rename)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cedula", required=True)
    args = parser.parse_args()
    cedula = args.cedula.replace("-", "").strip()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    detail = apply_mapping(filter_institution(download_xlsx(DETAIL_URL), cedula), DETAIL_MAP)
    if "fecha publicación" not in detail.columns and "fecha invitación" in detail.columns:
        detail["fecha publicación"] = detail["fecha invitación"]
    detail_path = DATA_DIR / f"{cedula}_detalle_pliego.parquet"
    detail.to_parquet(detail_path, index=False)
    log.info("Saved %s with %d rows", detail_path.name, len(detail))

    offer_frames = [filter_institution(download_xlsx(url), cedula) for url in OFFER_URLS]
    offers = apply_mapping(pd.concat(offer_frames, ignore_index=True), OFFER_MAP)
    offers = offers.drop_duplicates()
    offers_path = DATA_DIR / f"{cedula}_ofertas.parquet"
    offers.to_parquet(offers_path, index=False)
    log.info("Saved %s with %d rows", offers_path.name, len(offers))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())