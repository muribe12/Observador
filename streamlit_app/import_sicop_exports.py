"""Import verified ZIP exports from the current SICOP open-data portal."""

import argparse
import io
import json
import os
import shutil
import zipfile
from pathlib import Path

import pandas as pd

import data_manifest
from procurement_status import valid_procedure_numbers


DATA_DIR = Path(__file__).parent / "data"
DETAIL_MEMBER = "Detalle de pliegos de condiciones.csv"
DETAIL_COLUMNS = {
    "número sicop": "número sicop",
    "cédula": "cédula institución",
    "fecha publicación": "fecha publicación",
    "numero de procedimiento": "número procedimiento",
    "cod unidad compra": "cod unidad compra",
    "nombre unidad compra": "nombre unidad compra",
    "tipo de procedimiento": "tipo procedimiento",
    "modalidad procedimiento": "modalidad procedimiento",
    "excepción cd": "excepción cd",
    "descripción": "descripción",
    "pago adelantado pymes": "pago adelantado pymes",
    "fecha invitación": "fecha invitación",
    "fecha inicio recepción": "fecha inicio recepción",
    "fecha cierre recepción": "fecha cierre recepción",
    "fecha apertura": "fecha apertura",
}
OFFER_COLUMNS = {
    "número sicop": "no sicop",
    "numero de procedimiento": "número de procedimiento",
    "identificador": "identificador",
    "cédula empresa proveedora": "cédula proveedor",
    "fecha presenta oferta": "fecha presenta oferta",
    "tipo oferta": "tipo oferta",
    "id consorcio": "id consorcio",
    "elegible": "elegible",
    "estado": "estado",
}
ORDER_COLUMNS = {
    "identificador": "identificador",
    "nro contrato": "no contrato",
    "numero de procedimiento": "número procedimiento",
    "secuencia": "secuencia",
    "número de orden": "no orden",
    "número de orden de pedido": "no orden pedido",
    "linea orden pedido": "linea orden pedido",
    "código producto": "codigo producto",
    "cantidad": "cantidad contratada",
    "precio unitario": "precio unitario",
    "moneda": "tipo moneda",
    "descuento": "descuento",
    "iva": "iva",
    "otros impuestos": "otros impuestos",
    "acarreos": "acarreos",
    "monto orden pedido": "monto orden pedido",
    "tipo cambio crc": "tipo cambio crc",
}


def read_export_member(path: Path, member: str, columns: dict[str, str]) -> pd.DataFrame:
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            if member not in archive.namelist():
                raise ValueError(f"Missing official report member: {member}")
            content = archive.read(member)
    else:
        content = path.read_bytes()
    frame = pd.read_csv(
        io.BytesIO(content), sep=";", dtype=str, encoding="utf-8-sig",
    )
    frame.columns = [column.strip().lower() for column in frame.columns]
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing official export columns: {sorted(missing)}")
    frame = frame.rename(columns=columns)
    if frame.empty:
        raise ValueError("SICOP export is empty")
    for column in frame:
        if column.startswith("fecha "):
            values = frame[column]
            present = values.notna() & values.str.strip().ne("")
            parsed = pd.to_datetime(values[present], format="%d/%m/%Y %H:%M:%S", errors="raise")
            frame.loc[present, column] = parsed.dt.strftime("%Y-%m-%d %H:%M:%S")
    return frame


def read_tender_details(path: Path, institution: str) -> pd.DataFrame:
    frame = read_export_member(path, DETAIL_MEMBER, DETAIL_COLUMNS)
    if not frame["cédula institución"].eq(institution).all():
        raise ValueError("SICOP report contains another institution")
    if not valid_procedure_numbers(frame["número procedimiento"]).all():
        raise ValueError("SICOP report contains invalid procedure numbers")
    if frame["número sicop"].isna().any():
        raise ValueError("SICOP report contains missing tender identifiers")
    return frame


def read_offers(path: Path, institution: str) -> pd.DataFrame:
    frame = read_export_member(path, "Ofertas.csv", OFFER_COLUMNS)
    known = known_tenders(institution)
    if not frame["no sicop"].isin(known).all():
        raise ValueError("Offer export includes tenders not verified for this institution")
    if not valid_procedure_numbers(frame["número de procedimiento"]).all():
        raise ValueError("SICOP offers contain invalid procedure numbers")
    if frame["identificador"].isna().any():
        raise ValueError("SICOP offers contain missing identifiers")
    return frame


def known_tenders(institution: str) -> set[str]:
    known = set()
    for table, column in [
        ("estados_concurso", "número sicop"), ("detalle_pliego", "número sicop"),
        ("adjudicaciones", "no sicop"), ("ofertas", "no sicop"),
    ]:
        source = DATA_DIR / f"{institution}_{table}.parquet"
        known.update(pd.read_parquet(source)[column].dropna().astype(str))
    return known


def read_awardees(path: Path, institution: str) -> pd.DataFrame:
    columns = {
        "número sicop": "no sicop",
        "numero de procedimiento": "número de procedimiento",
        "cédula empresa proveedora": "cédula proveedor",
    }
    frame = read_export_member(path, "Det Proveedores Adj.csv", columns).drop_duplicates()
    if not frame["no sicop"].isin(known_tenders(institution)).all():
        raise ValueError("Awardee export includes unverified institution tenders")
    if not valid_procedure_numbers(frame["número de procedimiento"]).all():
        raise ValueError("Awardee export contains invalid procedure numbers")
    if frame["cédula proveedor"].isna().any():
        raise ValueError("Awardee export contains missing supplier IDs")
    suppliers = pd.read_parquet(DATA_DIR / f"{institution}_proveedores.parquet")
    names = suppliers[["cédula proveedor", "nombre proveedor"]].drop_duplicates()
    if names["cédula proveedor"].duplicated().any():
        raise ValueError("Supplier catalog has conflicting names for the same ID")
    frame = frame.merge(names, on="cédula proveedor", how="left", validate="many_to_one")
    for column in ["monto adjudicado", "moneda", "monto adjudicado crc"]:
        frame[column] = pd.NA
    frame["monto consultado"] = False
    return frame


def read_orders(path: Path, institution: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = read_export_member(path, "", ORDER_COLUMNS).drop_duplicates()
    if not valid_procedure_numbers(frame["número procedimiento"]).all():
        raise ValueError("Order export contains invalid procedure numbers")
    known = set()
    for table, key in [
        ("estados_concurso", "número procedimiento"),
        ("detalle_pliego", "número procedimiento"),
        ("adjudicaciones", "número de procedimiento"),
        ("ordenes_pedido", "número procedimiento"),
    ]:
        known.update(pd.read_parquet(DATA_DIR / f"{institution}_{table}.parquet")[key].dropna())
    verified = frame["número procedimiento"].isin(known)
    return frame[verified].copy(), frame[~verified].copy()


def import_verified_export(path: Path, dataset: str, institution: str = "3014042058") -> dict:
    unverified = pd.DataFrame()
    if dataset == "detalle_pliego":
        frame = read_tender_details(path, institution)
        keys = ["número sicop", "número procedimiento"]
        report_type = "SV_CONT_0009"
    elif dataset == "ofertas":
        frame = read_offers(path, institution)
        keys = ["identificador"]
        report_type = "SV_CONT_0012"
    elif dataset == "adjudicatarios":
        frame = read_awardees(path, institution)
        keys = ["número de procedimiento", "no sicop", "cédula proveedor"]
        report_type = "SV_CONT_0013"
    elif dataset == "ordenes_pedido":
        frame, unverified = read_orders(path, institution)
        keys = ["no orden pedido", "linea orden pedido"]
        report_type = "SV_CONT_0015"
    else:
        raise ValueError(f"Unsupported export dataset: {dataset}")
    target = DATA_DIR / f"{institution}_{dataset}.parquet"
    old = pd.read_parquet(target)
    if set(frame.columns) != set(old.columns):
        raise ValueError("Downloaded export schema differs from dashboard schema")
    if frame.duplicated(keys).any():
        raise ValueError("Downloaded export contains duplicate keys")
    if frame.empty:
        raise ValueError("No verified rows available to import")
    if dataset == "adjudicatarios":
        # A supplier link is not evidence that monetary subtotals were consulted.
        original_keys = pd.MultiIndex.from_frame(old[keys])
        additions = frame[~pd.MultiIndex.from_frame(frame[keys]).isin(original_keys)]
        combined = pd.concat([old, additions], ignore_index=True)
    else:
        combined = pd.concat([old, frame], ignore_index=True).drop_duplicates(keys, keep="last")
    backup = DATA_DIR.parent.parent / "data" / "backups" / (
        "san_jose_exports_" + data_manifest.now().strftime("%Y%m%d_%H%M%S_%f")
    )
    backup.mkdir(parents=True)
    coverage_path = DATA_DIR / f"{institution}_historical_coverage.json"
    for source in [target, DATA_DIR / data_manifest.MANIFEST_FILE, coverage_path]:
        if source.exists():
            shutil.copy2(source, backup / source.name)
    temporary = target.with_suffix(".tmp.parquet")
    combined.to_parquet(temporary, index=False)
    saved = pd.read_parquet(temporary)
    if len(saved) != len(combined):
        raise RuntimeError("Persisted export row count differs")
    expected = set(map(tuple, old[keys].itertuples(index=False, name=None)))
    actual = set(map(tuple, saved[keys].itertuples(index=False, name=None)))
    if not expected.issubset(actual):
        raise RuntimeError("Export import would lose original keys")
    quarantine_path = None
    if not unverified.empty:
        quarantine_path = backup / f"{dataset}_unverified_institution.csv"
        unverified.to_csv(quarantine_path, index=False, encoding="utf-8-sig")
    os.replace(temporary, target)
    data_manifest.stamp(target)
    result = {
        "source": "https://www.sicop.go.cr/app/module/pcont/public/ce-open-data",
        "report_type": report_type,
        "archive": str(path.resolve()),
        "downloaded_rows": len(frame),
        "rows_before": len(old),
        "rows_after": len(saved),
        "unverified_rows_not_imported": len(unverified),
        "quarantine": str(quarantine_path) if quarantine_path else None,
        "backup": str(backup),
        "date_ranges": {
            column: {"first": frame[column].min(), "last": frame[column].max()}
            for column in frame if column.startswith("fecha ") and frame[column].notna().all()
        },
        "imported_at": data_manifest.now().isoformat(),
        "status": "partial",
        "limitation": "Only this verified export was integrated; earlier years are not yet revalidated.",
    }
    if dataset == "adjudicatarios":
        result["limitation"] += (
            " New supplier links do not include verified amounts; existing monetary "
            "values were preserved and new monetary values remain missing."
        )
    coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
    coverage.setdefault("new_portal_exports", {}).setdefault(dataset, []).append(result)
    coverage_path.write_text(json.dumps(coverage, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--detalle-pliego", type=Path)
    selection.add_argument("--ofertas", type=Path)
    selection.add_argument("--ordenes-pedido", type=Path)
    selection.add_argument("--adjudicatarios", type=Path)
    args = parser.parse_args()
    dataset, source = next(
        (name, value) for name, value in vars(args).items() if value is not None
    )
    print(json.dumps(import_verified_export(
        source, dataset
    ), ensure_ascii=False, indent=2))
