"""Supplier identity data: legal-kind mapping, registry loading, filters and profile card.

Single place for how the platform names a supplier's legal nature. The only source field is
SICOP's ``tipo proveedor`` (``data/*_proveedores.parquet``); its codes are translated here and
nowhere else. Nothing is inferred from the supplier's name or identification number, and the
company form (S.A., S.R.L., ...) is not part of the data, so it is never shown.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from dashboard_presentation import fmt_crc
from display_values import display_text, format_number, normalize_scalar, normalize_source_frame
from supplier_relationships import UNRESOLVED, key, registry_index, supplier_key
from supplier_relationships import supplier_value
from data_availability import DataAvailability, MESSAGES, data_value

UNIDENTIFIED = "No identificado"
PLACEHOLDERS = {"", "no disponible", "no identificado", "nan", "none", "<na>"}
REGISTRY_SOURCE = "SICOP (registro de proveedores)"
AWARDS_SOURCE = "SICOP (adjudicatarios)"
CORPORATE_FORM_NOTE = (
    "SICOP no informa la forma societaria (por ejemplo S.A. o S.R.L.); esta plataforma no la "
    "deduce del nombre ni de la cédula."
)
SANCTION_TEXT = (
    MESSAGES[DataAvailability.UNKNOWN] + ": la plataforma no tiene cargada una fuente de sanciones o señalamientos. "
    "Esto no significa que el proveedor no tenga ninguno."
)
LOCATION_NOTE = (
    "SICOP registra provincia, cantón y distrito; las fuentes cargadas no incluyen el país."
)
PROFILE_COLUMNS = ("tipo proveedor", "tamaño proveedor", "provincia", "cantón", "distrito")


@dataclass(frozen=True)
class LegalKind:
    source_value: str
    label: str
    note: str | None = None


# SICOP code → full name. Verified against the values present in data/*_proveedores.parquet.
# "Físico/Jurídico" are read as persona física/jurídica; DIMEX is the DGME migration document.
LEGAL_KINDS = {
    kind.source_value.casefold(): kind
    for kind in (
        LegalKind("Nacional Físico", "Persona física nacional"),
        LegalKind("Nacional Jurídico", "Persona jurídica nacional"),
        LegalKind("Extranjero Físico", "Persona física extranjera"),
        LegalKind("Extranjero Jurídico", "Persona jurídica extranjera"),
        LegalKind(
            "DIMEX", "Persona extranjera con documento migratorio (DIMEX)",
            "DIMEX significa Documento de Identidad Migratorio para Extranjeros.",
        ),
    )
}


def is_missing(value) -> bool:
    cleaned = normalize_scalar(value, field="proveedor")
    return cleaned is None or str(cleaned).casefold() in PLACEHOLDERS


def legal_kind(raw) -> LegalKind | None:
    if is_missing(raw):
        return None
    return LEGAL_KINDS.get(str(raw).strip().casefold())


def legal_kind_label(raw) -> str:
    """Full name for a SICOP code; unknown codes are shown as published, missing ones as 'No identificado'."""
    if is_missing(raw):
        return UNIDENTIFIED
    known = legal_kind(raw)
    return known.label if known else str(raw).strip()


def legal_kind_secondary(raw) -> str | None:
    """Original SICOP value (and abbreviation meaning) kept as secondary information."""
    if is_missing(raw):
        return None
    known = legal_kind(raw)
    original = f"Valor en SICOP: {str(raw).strip()}."
    if known and known.note:
        return f"{original} {known.note}"
    return original


# ── registry ──────────────────────────────────────────────────────────────────

def load_registry(data_dir: Path) -> pd.DataFrame:
    """Union of every municipality's ``*_proveedores.parquet``, one row per cédula, indexed by it."""
    frames = []
    for path in sorted(Path(data_dir).glob("*_proveedores.parquet")):
        frame = normalize_source_frame(pd.read_parquet(path))
        if "cédula proveedor" in frame.columns:
            frames.append(frame)
    columns = ["cédula proveedor", "nombre proveedor", "tipo proveedor", "tamaño proveedor",
               "provincia", "canton", "distrito"]
    if not frames:
        return pd.DataFrame(columns=columns[1:], index=pd.Index([], name="cédula proveedor"))
    registry = pd.concat(frames, ignore_index=True)
    for column in columns:
        if column not in registry.columns:
            registry[column] = pd.NA
    registry = registry_index(registry[columns].rename(columns={"canton": "cantón"}))
    registry["tipo proveedor (SICOP)"] = registry["tipo proveedor"]
    registry["tipo proveedor"] = registry["tipo proveedor"].map(
        lambda raw: None if is_missing(raw) else legal_kind_label(raw)
    )
    return registry


def attach(frame: pd.DataFrame, registry: pd.DataFrame) -> pd.DataFrame:
    """Fill the supplier columns from the registry without changing rows; gaps read 'No identificado'."""
    out = frame.copy()
    registry = registry_index(registry)
    keys = (
        out["cédula proveedor"].map(supplier_key)
        if "cédula proveedor" in out.columns else pd.Series(pd.NA, index=out.index, dtype="string")
    )
    if "cédula proveedor" in out:
        if "identificación proveedor original" not in out:
            out["identificación proveedor original"] = out["cédula proveedor"]
        out["cédula proveedor"] = keys
    if "nombre proveedor" in out and "nombre proveedor" in registry:
        missing_name = out["nombre proveedor"].map(is_missing)
        out.loc[missing_name, "nombre proveedor"] = keys[missing_name].map(
            registry["nombre proveedor"]
        )
    if "nombre proveedor" in out:
        out.loc[keys.isna() | out["nombre proveedor"].map(is_missing), "nombre proveedor"] = UNRESOLVED
    for column in PROFILE_COLUMNS + ("tipo proveedor (SICOP)",):
        found = keys.map(registry[column]) if column in registry.columns else pd.Series(pd.NA, index=out.index)
        out[column] = found.map(lambda v: UNIDENTIFIED if is_missing(v) else str(v).strip())
    return out


def resolve_procedure_names(frame: pd.DataFrame, registry: pd.DataFrame) -> pd.DataFrame:
    """Resolve missing procedure labels by exact supplier IDs, never by similar names."""
    out = frame.copy()
    if not {"proveedores", "cedulas_prov"}.issubset(out) or "nombre proveedor" not in registry:
        return out
    names = registry_index(registry)["nombre proveedor"]

    def lookup(identifiers):
        cleaned = normalize_scalar(identifiers, field="cédulas proveedores")
        if cleaned is None:
            return None
        found = [names.get(supplier_key(identifier)) for identifier in str(cleaned).split("|")]
        return " | ".join(sorted({str(name).strip() for name in found if not is_missing(name)})) or None

    missing = out["proveedores"].map(is_missing)
    out.loc[missing, "proveedores"] = out.loc[missing, "cedulas_prov"].map(lookup)
    return out


def registry_row(registry: pd.DataFrame, cedula) -> dict:
    identifier = supplier_key(cedula)
    if identifier is None or identifier not in registry.index:
        return {}
    return registry.loc[identifier].to_dict()


# ── filtering ─────────────────────────────────────────────────────────────────

def _fold(text) -> str:
    plain = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in plain if not unicodedata.combining(ch)).casefold().strip()


def kind_options(frame: pd.DataFrame, column: str = "tipo proveedor") -> list[str]:
    """Labels present in the data, most common first, 'No identificado' last."""
    if column not in frame.columns or frame.empty:
        return []
    counts = frame.drop_duplicates("cédula proveedor")[column].value_counts()
    labels = [label for label in counts.index if label != UNIDENTIFIED]
    return labels + ([UNIDENTIFIED] if UNIDENTIFIED in counts.index else [])


def filter_providers(frame: pd.DataFrame, kinds: list[str] | None, text: str | None) -> pd.DataFrame:
    """Keep rows whose legal kind is selected and whose name or cédula contains the text."""
    out = frame
    if kinds:
        out = out[out["tipo proveedor"].isin(kinds)]
    query = _fold(text or "")
    if query:
        names = out["nombre proveedor"].map(_fold)
        ids = out["cédula proveedor"].astype(str).str.strip()
        identifier = supplier_key(text)
        id_matches = (
            out["cédula proveedor"].map(supplier_key).eq(identifier)
            if identifier is not None else ids.str.contains(query.replace(" ", ""), regex=False)
        )
        out = out[names.str.contains(query, regex=False) | id_matches]
    return out


def active_filter_text(kinds: list[str] | None, text: str | None) -> list[str]:
    chips = []
    if kinds:
        chips.append("Naturaleza jurídica: " + ", ".join(kinds))
    if (text or "").strip():
        chips.append(f"Búsqueda: {text.strip()}")
    return chips


# ── cross-municipality relation ───────────────────────────────────────────────

def award_index(data_dir: Path) -> pd.DataFrame:
    """Distinct awarded procedures per supplier and municipality, from every ``*_adjudicatarios``."""
    rows = []
    for path in sorted(Path(data_dir).glob("*_adjudicatarios.parquet")):
        frame = pd.read_parquet(path, columns=["cédula proveedor", "número de procedimiento"])
        frame = frame.dropna(subset=["cédula proveedor"])
        frame["cédula proveedor"] = frame["cédula proveedor"].map(supplier_key)
        frame["número de procedimiento"] = frame["número de procedimiento"].map(key)
        frame = frame.dropna(subset=["cédula proveedor", "número de procedimiento"])
        grouped = frame.groupby("cédula proveedor")["número de procedimiento"].nunique()
        rows.append(pd.DataFrame({
            "cédula proveedor": grouped.index, "institution_id": path.name.split("_")[0],
            "n_procedimientos": grouped.values,
        }))
    if not rows:
        return pd.DataFrame(columns=["cédula proveedor", "institution_id", "n_procedimientos"])
    return pd.concat(rows, ignore_index=True)


def related_municipalities(index: pd.DataFrame, cedula, names: dict[str, str]) -> list[tuple[str, int]]:
    if is_missing(cedula) or index.empty:
        return []
    own = index[index["cédula proveedor"].map(supplier_key) == supplier_key(cedula)]
    pairs = [(names.get(row.institution_id, row.institution_id), int(row.n_procedimientos))
             for row in own.itertuples()]
    return sorted(pairs, key=lambda pair: (-pair[1], pair[0]))


def file_date(data_dir: Path, pattern: str) -> str | None:
    stamps = [path.stat().st_mtime for path in Path(data_dir).glob(pattern)]
    return datetime.fromtimestamp(max(stamps)).strftime("%d/%m/%Y") if stamps else None


# ── profile ───────────────────────────────────────────────────────────────────

def profile_items(row: dict, registry: dict, municipalities: list[tuple[str, int]],
                  registry_date: str | None, awards_date: str | None):
    """Fields of one supplier. ``row`` is its aggregated line, ``registry`` its registry record."""
    from procedure_detail import Item  # local import: procedure_detail also imports this module

    def text(value) -> str:
        return data_value(None if is_missing(value) else value, missing_state=(
            DataAvailability.NOT_AVAILABLE_AT_SOURCE if registry else DataAvailability.UNKNOWN
        )).text

    raw_kind = registry.get("tipo proveedor (SICOP)")
    kind_note = " ".join(filter(None, [legal_kind_secondary(raw_kind), CORPORATE_FORM_NOTE]))
    place = " · ".join(
        str(registry[k]).strip() for k in ("provincia", "cantón", "distrito") if not is_missing(registry.get(k))
    )
    amount = row.get("monto_total")

    return [
        Item("Nombre del proveedor", supplier_value(
            row.get("nombre proveedor"), row.get("cédula proveedor"),
        ).text, f"{AWARDS_SOURCE} / {REGISTRY_SOURCE}"),
        Item("Identificación jurídica (cédula)", text(row.get("cédula proveedor")), AWARDS_SOURCE,
             "Número tal como lo publica SICOP."),
        Item("Naturaleza jurídica", text(legal_kind_label(raw_kind)), REGISTRY_SOURCE, kind_note),
        Item("Tamaño de empresa", text(registry.get("tamaño proveedor")), REGISTRY_SOURCE),
        Item("Ubicación (provincia · cantón · distrito)", text(place), REGISTRY_SOURCE,
             LOCATION_NOTE),
        Item("Adjudicaciones únicas (con los filtros actuales)", format_number(row.get("n_adjudicaciones")),
             "Adjudicatarios de procedimientos en firme de SICOP",
             "Relaciones únicas institución–procedimiento–proveedor. Coincide con el historial filtrado; "
             "las líneas y los contratos no añaden adjudicaciones."),
        Item("Monto total adjudicado (con los filtros actuales)",
             fmt_crc(amount),
             "SICOP (subtotal por adjudicatario u órdenes de pedido)", "No es lo pagado."),
        Item("Municipalidades relacionadas",
             "; ".join(f"{name} ({count:,})" for name, count in municipalities) or UNIDENTIFIED,
             "SICOP (adjudicatarios de las 9 municipalidades)",
             "Cantidad de procedimientos adjudicados en cada una, sin aplicar filtros."),
        Item("Estado de sanción o señalamiento", SANCTION_TEXT, "Sin fuente cargada"),
        Item("Fecha de actualización", display_text(registry_date), REGISTRY_SOURCE,
             "Fecha disponible del corte local; «Fuente y actualización» indica si es consulta, descarga o archivo"
             + (f"; adjudicatarios: {awards_date}." if awards_date else ".")
             + " No es la fecha de actualización de SICOP."),
    ]
