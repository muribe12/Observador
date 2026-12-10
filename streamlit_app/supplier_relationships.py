"""Identifier-based procurement relationships; raw files are never modified."""

from functools import lru_cache
import logging
from numbers import Real
import re

import pandas as pd

from display_values import normalize_scalar
from procurement_status import parse_sicop_dates
from data_availability import DataAvailability, DataValue, data_value, log_status

logger = logging.getLogger(__name__)
UNRESOLVED = "No fue posible relacionar el proveedor"
PROC = "número de procedimiento"
ID = "cédula proveedor"
NAME = "nombre proveedor"
KEYS = {
    "adjudicaciones": (PROC, "no sicop"),
    "adjudicatarios": (PROC, "no sicop"),
    "contratos": ("nro procedimiento", "nro sicop"),
    "detalle_pliego": ("número procedimiento", "número sicop"),
    "estados_concurso": ("número procedimiento", "número sicop"),
    "ordenes_pedido": ("número procedimiento", None),
    "ofertas": (PROC, "no sicop"),
}
TRACE_COLUMNS = [
    PROC, "Fuente", "Procedimiento original", "Cartel original", "Contrato",
    "Identificador", "Secuencia", "Acto adjudicación", "Identificación original",
    "Identificación normalizada", "Nombre publicado", "Razón",
]


def key(value):
    value = normalize_scalar(value, field="clave relación")
    if value is None:
        return None
    if isinstance(value, Real) and not isinstance(value, bool):
        return str(int(value)) if value == int(value) else None
    return re.sub(r"\s+", "", str(value)).upper() or None


def supplier_key(value):
    """Keep leading zeroes; never pad a truncated ID or infer a legal-person type."""
    text = key(value)
    if text is None:
        return None
    text = re.sub(r"[-\u2010-\u2015]", "", text)
    if not re.fullmatch(r"[A-Z0-9]{9,20}", text) or not re.search(r"\d", text):
        return None
    return text if text.strip("0") else None


@lru_cache(maxsize=256)
def _issue(reason, count):
    # Identifiers remain in the evidence frame, not in application logs.
    logger.warning("Supplier relationship: reason=%s count=%d", reason, count)
    log_status(DataAvailability.RELATIONSHIP_NOT_RESOLVED, source="SICOP relationships",
               field=ID, error_type=reason, logger=logger)


def supplier_value(name, identifier, *, reason=None, query_error=False) -> DataValue:
    cleaned = normalize_scalar(name, field=NAME)
    if cleaned == UNRESOLVED:
        cleaned = None
    identifiers = normalize_scalar(identifier, field=ID)
    if identifiers is None or not any(supplier_key(part) for part in str(identifiers).split("|")):
        cleaned = None
    state = (
        DataAvailability.NOT_AVAILABLE_AT_SOURCE if reason == "supplier_name_not_in_sources" else
        DataAvailability.RELATIONSHIP_NOT_RESOLVED
    )
    return data_value(cleaned, missing_state=state, query_error=query_error)


def registry_index(frame):
    """One canonical registry row per stable ID, taking the first available field."""
    out = frame.copy()
    if ID not in out:
        out[ID] = out.index if out.index.name == ID or not isinstance(out.index, pd.RangeIndex) else None
    out = out.reset_index(drop=True)
    out[ID] = out[ID].map(supplier_key)
    out = out.dropna(subset=[ID])
    for column in out:
        if column != ID and pd.api.types.is_string_dtype(out[column]):
            out[column] = out[column].map(normalize_scalar)
    return out.groupby(ID, sort=False).first()


def normalize_tables(tables):
    out = {name: frame.copy() for name, frame in tables.items()}
    for name, (procedure, cartel) in KEYS.items():
        frame = out.setdefault(name, pd.DataFrame())
        for column in (procedure, cartel, "nro contrato", "no contrato", "identificador"):
            if column and column in frame:
                frame[column] = frame[column].map(key)
        if ID in frame:
            frame["identificación proveedor original"] = frame[ID]
            frame[ID] = frame[ID].map(supplier_key)
        if name in {"contratos", "ordenes_pedido"}:
            out[name] = frame.drop_duplicates()
    return out


def latest_awards(frame):
    """Analysis has one row per procedure; original acts remain in source/evidence tables."""
    out = frame.copy()
    if PROC not in out:
        return out
    missing = out[PROC].isna()
    if missing.any():
        _issue("missing_procedure_key", int(missing.sum()))
    out = out.loc[~missing].copy()
    dates = out.get("fecha adj firme", pd.Series(None, index=out.index))
    out["_relation_award_date"] = parse_sicop_dates(dates)
    out["_relation_award_act"] = pd.to_numeric(
        out.get("no acto", pd.Series(None, index=out.index)), errors="coerce",
    )
    return (
        out.sort_values(["_relation_award_date", "_relation_award_act"],
                        kind="stable", na_position="first")
        .drop_duplicates(PROC, keep="last")
        .drop(columns=["_relation_award_date", "_relation_award_act"])
    )


def integrate_tables(tables, registry=None):
    """One awardee link per procedure/ID, with contract fallback and explicit evidence."""
    if "_supplier_relationships" in tables:
        return tables
    out = normalize_tables(tables)
    catalog = registry_index(
        tables.get("proveedores", pd.DataFrame()) if registry is None else registry
    )
    out["proveedores"] = catalog.reset_index()
    anchors = {}
    procedures = set()
    evidence = []
    for table in ("adjudicaciones", "detalle_pliego", "estados_concurso"):
        procedure, cartel = KEYS[table]
        for row in tables.get(table, pd.DataFrame()).to_dict("records"):
            proc, tender = key(row.get(procedure)), key(row.get(cartel))
            if proc:
                if table == "adjudicaciones":
                    procedures.add(proc)
                    evidence.append({
                        PROC: proc, "Fuente": table, "Procedimiento original": row.get(procedure),
                        "Cartel original": row.get(cartel), "Acto adjudicación": row.get("no acto"),
                        "Razón": "award_anchor",
                    })
                if tender:
                    anchors.setdefault(tender, set()).add(proc)

    normalized_contracts = []
    candidates = {"adjudicatarios": [], "contratos": []}
    for table in candidates:
        procedure, cartel = KEYS[table]
        originals = tables.get(table, pd.DataFrame()).to_dict("records")
        # Iterate original rows so normalization and exact deduplication cannot erase provenance.
        for original in originals:
            row = original.copy()
            proc, tender = key(row.get(procedure)), key(row.get(cartel))
            reason = None
            known = anchors.get(tender, set())
            if proc is not None and known and proc not in known:
                reason = "conflicting_procedure_tender"
            elif proc is None:
                if len(known) == 1:
                    proc = next(iter(known))
                else:
                    reason = "ambiguous_tender" if known else "missing_procedure_key"
            identifier = supplier_key(row.get(ID))
            trace = {
                PROC: proc, "Fuente": table, "Procedimiento original": row.get(procedure),
                "Cartel original": row.get(cartel), "Contrato": row.get("nro contrato"),
                "Identificador": row.get("identificador"), "Secuencia": row.get("secuencia"),
                "Identificación original": row.get(ID), "Identificación normalizada": identifier,
                "Nombre publicado": row.get(NAME),
                "Razón": reason or ("missing_or_incomplete_supplier_id" if identifier is None else "stable_identifier"),
            }
            evidence.append(trace)
            if reason:
                continue
            row.update({PROC: proc, ID: identifier, "no sicop": tender,
                        "fuente relación": table, "_trace": trace})
            candidates[table].append(row)
            if table == "contratos":
                contract_row = original.copy()
                contract_row.update({
                    "nro procedimiento": proc, ID: identifier,
                    "nro contrato": key(original.get("nro contrato")),
                    "identificador": key(original.get("identificador")),
                    "identificación proveedor original": original.get(ID),
                })
                normalized_contracts.append(contract_row)
            procedures.add(proc)

    contract_columns = list(dict.fromkeys([
        *out["contratos"].columns, "nro procedimiento", "nro contrato", "identificador", ID,
        "identificación proveedor original",
    ]))
    contract_source_attrs = out["contratos"].attrs.copy()
    out["contratos"] = pd.DataFrame(normalized_contracts, columns=contract_columns).drop_duplicates()
    out["contratos"].attrs.update(contract_source_attrs)
    awarded = {}
    contracted = {}
    for target, table in ((awarded, "adjudicatarios"), (contracted, "contratos")):
        for row in candidates[table]:
            target.setdefault(row[PROC], []).append(row)

    links = []
    for proc in sorted(procedures):
        source = awarded.get(proc, [])
        if not any(row[ID] is not None for row in source):
            fallback = contracted.get(proc, [])
            if any(row[ID] is not None for row in fallback):
                source = fallback
        grouped = {}
        for row in source:
            grouped.setdefault(row[ID], []).append(row)
        if not grouped:
            grouped[None] = []
        for identifier, rows in grouped.items():
            published = [
                normalize_scalar(row.get(NAME), field=NAME) for row in rows
                if identifier is not None
            ]
            name = next((name for name in published if name is not None), None)
            origin = rows[0]["fuente relación"] if rows else "sin relación"
            if name is None and identifier in catalog.index and NAME in catalog:
                name = normalize_scalar(catalog.at[identifier, NAME], field=NAME)
                if name is not None:
                    origin += " / registro proveedores"
            amounts = pd.to_numeric(pd.Series([
                row.get("monto adjudicado crc") for row in rows
                if row["fuente relación"] == "adjudicatarios"
            ], dtype="object"), errors="coerce").dropna().unique()
            reason = (
                "missing_or_incomplete_supplier_id" if identifier is None else
                "supplier_name_not_in_sources" if name is None else "resolved"
            )
            if len(amounts) > 1:
                _issue("conflicting_award_subtotals", 1)
            links.append({
                PROC: proc, ID: identifier, NAME: name or UNRESOLVED,
                "no sicop": next((row["no sicop"] for row in rows if row.get("no sicop")), None),
                "monto adjudicado crc": amounts[0] if len(amounts) == 1 else None,
                "fuente relación": origin, "motivo relación": reason,
            })
    columns = [PROC, ID, NAME, "no sicop", "monto adjudicado crc", "fuente relación", "motivo relación"]
    out["adjudicatarios"] = pd.DataFrame(links, columns=columns)
    out["_source_adjudicatarios"] = tables.get("adjudicatarios", pd.DataFrame()).copy()
    out["_supplier_relationships"] = out["adjudicatarios"]
    out["_supplier_trace"] = pd.DataFrame(evidence, columns=TRACE_COLUMNS)
    for reason, count in out["_supplier_trace"]["Razón"].value_counts().items():
        if reason not in {"stable_identifier", "award_anchor"}:
            _issue(reason, int(count))
    for reason, count in out["adjudicatarios"]["motivo relación"].value_counts().items():
        if reason != "resolved":
            _issue(reason, int(count))
    return out


def link_orders(orders, contracts, registry):
    """A many-to-one lookup: never multiply an order line or choose an ambiguous party."""
    out = orders.copy()
    catalog = registry_index(registry)
    indexed = {}
    for row in contracts.to_dict("records"):
        proc, contract = key(row.get("nro procedimiento")), key(row.get("nro contrato"))
        if proc and contract:
            indexed.setdefault((proc, contract), []).append(row)

    def sequence(value):
        value = key(value)
        return str(int(value)) if value and value.isdigit() else value

    @lru_cache(maxsize=None)
    def lookup(proc, contract, identifier, seq):
        candidates = indexed.get((proc, contract), [])
        if not candidates:
            return None, "contract_not_found"
        identified = [row for row in candidates if key(row.get("identificador"))]
        if identifier and identified:
            candidates = [row for row in identified if key(row.get("identificador")) == identifier]
            if not candidates:
                return None, "conflicting_contract_identifier"
        exact = [row for row in candidates if seq is not None and sequence(row.get("secuencia")) == seq]
        if exact:
            candidates = exact
        identifiers = {supplier_key(row.get(ID)) for row in candidates}
        if len(identifiers) == 1 and None not in identifiers:
            return next(iter(identifiers)), "resolved"
        return None, "ambiguous_contract_supplier"

    matches = [
        lookup(key(row.get("número procedimiento")), key(row.get("no contrato")),
               key(row.get("identificador")), sequence(row.get("secuencia")))
        for row in out.to_dict("records")
    ]
    out[ID] = [match[0] for match in matches]
    out["motivo relación"] = [match[1] for match in matches]
    for column in (NAME, "tipo proveedor", "tamaño proveedor", "provincia"):
        out[column] = out[ID].map(catalog[column]) if column in catalog else None
    out[NAME] = out[NAME].fillna(UNRESOLVED)
    for reason, count in out["motivo relación"].value_counts().items():
        if reason != "resolved":
            _issue(reason, int(count))
    return out
