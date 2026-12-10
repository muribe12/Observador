"""Common "sources, update date, period, methodology and notice" block for every view.

One catalog describes each data set once (``DATASETS``); each view only lists which sets it uses
(``VIEWS``). Update dates are never typed in: they come from ``data/data_manifest.json`` (written
by the fetch scripts when they download) or, when a file has no entry, from the file's modification
time, and the block says which one it is. CGR budget rows carry their own ``retrieval_date``.

``NOTICE`` is the guiding text, subject to functional and legal review (see README).
The block never decides which of two figures is right: differences are listed with each source.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from datetime import datetime, time
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

import data_manifest
from dashboard_presentation import fmt_crc
from procurement_status import parse_sicop_dates

# TODO (functional + legal review): wording of the notice; keep it in this single place.
NOTICE = (
    "Esta plataforma facilita el análisis y la fiscalización de información pública y sirve como "
    "instrumento de consulta y aproximación; no sustituye el expediente oficial. Los datos deben "
    "contrastarse con SICOP, la Contraloría General de la República y los expedientes oficiales de "
    "cada municipalidad."
)
METHOD_NOTE = (
    "Los datos se descargan de las fuentes públicas indicadas y se procesan en esta plataforma sin "
    "modificar los registros de origen. Montos de referencia, etapas, categorías, duraciones y alertas "
    "son cálculos o clasificaciones de la plataforma; su significado está en el Glosario. Los filtros "
    "principales (año, tipo y categoría) se aplican solo a las vistas que lo indican. Cuando una cifra "
    "combina varias fuentes, la tabla las nombra todas."
)
SICOP_URL = "https://www.sicop.go.cr/app/module/pcont/public/ce-open-data"
SICOP_AWARD_URL = SICOP_URL
from data_availability import DataAvailability, MESSAGES, log_status
from display_values import display_text, normalize_scalar
from urllib.parse import urlsplit

UNAVAILABLE = MESSAGES[DataAvailability.UNKNOWN]
FILES_NOT_LOADED = "Archivo no cargado"


@dataclass(frozen=True)
class Dataset:
    key: str
    label: str
    source: str
    url: str | None
    files: tuple[str, ...] = ()  # "{cedula}" is replaced by the institution id
    date_column: str | None = None  # column that gives the period
    no_period: str | None = None  # why a period cannot be shown
    limitation: str | None = None


DATASETS = {d.key: d for d in (
    Dataset("adjudicaciones", "Adjudicaciones en firme", "SICOP (datos abiertos del portal)", SICOP_URL,
            ("{cedula}_adjudicaciones.parquet",),
            limitation="Las categorías y las etapas las asigna la plataforma a partir de la descripción y de "
                       "los contratos y órdenes de pedido registrados."),
    Dataset("estados_concurso", "Estado de los concursos (sin adjudicar)", "SICOP (datos abiertos del portal)",
            SICOP_URL, ("{cedula}_estados_concurso.parquet",), "fecha publicación",
            limitation="Los estados sin adjudicar se muestran para la institución completa; no siguen los filtros "
                       "principales de año, tipo ni categoría."),
    Dataset("detalle_pliego", "Pliego del procedimiento", "SICOP (datos abiertos)", SICOP_URL,
            ("{cedula}_detalle_pliego.parquet",), "fecha publicación",
            limitation="Sin el pliego no se puede calcular la duración del proceso ni la ventana de ofertas."),
    Dataset("contratos", "Contratos", "SICOP (datos abiertos)", SICOP_URL,
            ("{cedula}_contratos.parquet",), "fecha notificación"),
    Dataset("ordenes_pedido", "Órdenes de pedido", "SICOP (datos abiertos)", SICOP_URL,
            ("{cedula}_ordenes_pedido.parquet",),
            no_period="Las fuentes cargadas no incluyen la fecha de las órdenes de pedido.",
            limitation="Sin fecha de orden de pedido no se puede medir el paso de contrato a orden."),
    Dataset("ofertas", "Ofertas recibidas", "SICOP (datos abiertos)", SICOP_URL,
            ("{cedula}_ofertas.parquet",), "fecha presenta oferta"),
    Dataset("adjudicatarios", "Adjudicatarios y montos por proveedor", "SICOP (página pública del acto de adjudicación en firme)",
            SICOP_AWARD_URL, ("{cedula}_adjudicatarios.parquet",),
            no_period="No tiene fecha propia: se asocia a la fecha de adjudicación en firme.",
            limitation="Proveedor y monto por adjudicatario se extraen de la página pública de cada adjudicación; "
                       "si no se pueden reconciliar con el total del procedimiento, el monto solo se atribuye "
                       "cuando hay un único proveedor."),
    Dataset("proveedores", "Registro de proveedores", "SICOP (datos abiertos)", SICOP_URL,
            ("*_proveedores.parquet",),
            no_period="El registro no tiene período: es un listado de proveedores.",
            limitation="El registro puede ser anterior a las adjudicaciones; los proveedores que no figuran se "
                       "muestran como «No identificado»."),
    Dataset("cgr_presupuesto", "Ejecución presupuestaria", "Contraloría General de la República (SIPP)",
            "https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::",
            ("cgr_budget_execution_2020_2026.parquet", "cgr_budget_execution_detail_2020_2026.parquet"),
            limitation="El año en curso es parcial: corresponde al acumulado a la fecha de consulta."),
    Dataset("cgr_informes", "Informes de la Contraloría", "Contraloría General de la República (buscador de informes)",
            "https://cgrbuscador.cgr.go.cr/BuscadorWebCGR/queryGET", ("contraloria_informes.csv",), "fecha_informe",
            limitation="Incluye los informes que devolvió la búsqueda automatizada para la institución."),
    Dataset("nexus", "Casos judiciales", "Poder Judicial (Nexus PJ)", "https://nexuspj.poder-judicial.go.cr",
            ("nexus_cases.csv",), "fecha_resolucion",
            limitation="Proviene de una búsqueda automatizada; la cobertura depende de lo que el sitio devolvió "
                       "en cada consulta."),
    Dataset("sinalevi", "Legislación", "SINALEVI (catálogo curado)",
            "http://www.pgrweb.go.cr/scij/Busqueda/Normativa/Normas/nrm_texto_completo.aspx",
            ("sinalevi_sample.csv",), no_period="Es un catálogo curado de normas, sin período de datos.",
            limitation="Es un catálogo curado de normas relevantes, no la totalidad de la legislación."),
    Dataset("referencias", "Umbrales y referencias legales", "Catálogo configurado en la plataforma", None,
            no_period="Valores fijos configurados en la plataforma.",
            limitation="Los umbrales son referencias del catálogo configurado, no una validación de cumplimiento."),
)}
SICOP_KEYS = ("adjudicaciones", "estados_concurso", "detalle_pliego", "contratos", "ordenes_pedido", "ofertas",
              "adjudicatarios", "proveedores")
BADGE_KEYS = ("adjudicaciones", "estados_concurso", "detalle_pliego", "contratos", "ordenes_pedido",
              "adjudicatarios")
_AWARDS = ("adjudicaciones", "detalle_pliego", "contratos", "ordenes_pedido")
VIEWS = {
    "resumen": ("adjudicaciones", "estados_concurso", "detalle_pliego", "contratos", "ordenes_pedido",
                "adjudicatarios", "cgr_informes", "nexus", "sinalevi"),
    "presupuesto": ("cgr_presupuesto",),
    "gasto_adjudicaciones": _AWARDS,
    "gasto_anomalias": _AWARDS,
    "gasto_proveedores": ("adjudicaciones", "adjudicatarios", "proveedores"),
    "gasto_oferentes": ("ofertas", "proveedores"),
    "gasto_sin_contrato": ("adjudicaciones", "contratos"),
    "marco": _AWARDS + ("referencias",),
    "duracion": ("adjudicaciones", "detalle_pliego", "contratos"),
    "etapas": ("estados_concurso", "adjudicaciones", "contratos", "ordenes_pedido", "detalle_pliego"),
    "legal": ("nexus", "cgr_informes", "sinalevi", "adjudicaciones"),
    "detalle": ("adjudicaciones", "detalle_pliego", "estados_concurso", "adjudicatarios", "contratos",
                "ordenes_pedido", "ofertas", "proveedores"),
    "todas": tuple(DATASETS),
}
CONTEXT_KEY = "_data_provenance_context"


class DataKind(StrEnum):
    ORIGINAL = "Dato original"
    TRANSFORMED = "Dato transformado"
    CALCULATED = "Métrica calculada"
    INFERRED = "Relación inferida por la aplicación"


def official_url(value) -> str | None:
    cleaned = normalize_scalar(value, field="official_url")
    if cleaned is None:
        return None
    if isinstance(cleaned, str):
        try:
            parsed = urlsplit(cleaned)
            host = parsed.hostname or ""
            trusted = any(host == domain or host.endswith("." + domain) for domain in (
                "sicop.go.cr", "cgr.go.cr", "pgrweb.go.cr", "poder-judicial.go.cr",
            ))
            if (parsed.scheme in {"https", "http"} and trusted and not parsed.username
                    and not parsed.password and parsed.port is None
                    and not any(character.isspace() or ord(character) < 32 for character in cleaned)):
                return cleaned
        except ValueError:
            pass
    log_status(DataAvailability.UNKNOWN, source="provenance", field="official_url",
               error_type="invalid_or_untrusted_url")
    return None


@dataclass(frozen=True)
class Metadata:
    label: str
    source: str
    kind: DataKind = DataKind.ORIGINAL
    original_ids: tuple[tuple[str, str], ...] = ()
    official_url: str | None = None
    record_link: bool = False
    source_updated: str | None = None
    retrieved: str | None = None
    local_updated: str | None = None
    date_note: str = ""
    fields: tuple[str, ...] = ()
    method: str = ""
    period: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "official_url", official_url(self.official_url))


@dataclass(frozen=True)
class Info:
    key: str
    updated: datetime | None = None
    updated_text: str = UNAVAILABLE
    origin: str = ""
    period: str | None = None
    records: int | None = None
    loaded: bool = True
    metadata: tuple[Metadata, ...] = ()


@dataclass(frozen=True)
class Finding:
    """A recorded difference between sources (kind 'discrepancia') or a data-quality note ('calidad')."""
    kind: str
    title: str
    detail: str
    values: tuple[tuple[str, str], ...] = ()
    note: str | None = None
    views: tuple[str, ...] = ()


@dataclass
class Context:
    infos: dict[str, Info] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)


# ── building ──────────────────────────────────────────────────────────────────

def _fmt_moment(moment: datetime) -> str:
    return f"{moment:%d/%m/%Y %H:%M} (hora de Costa Rica)"


def _period(series) -> str | None:
    dates = pd.to_datetime(series, errors="coerce").dropna()
    if dates.empty:
        return None
    first, last = dates.min(), dates.max()
    return f"{first:%d/%m/%Y} a {last:%d/%m/%Y}"


def _files_updated(data_dir: Path, patterns: tuple[str, ...], cedula: str, manifest: dict):
    names = []
    for pattern in patterns:
        pattern = pattern.replace("{cedula}", cedula)
        names += [path.name for path in Path(data_dir).glob(pattern)] if "*" in pattern else [pattern]
    found = [data_manifest.updated(data_dir, name, manifest) for name in names]
    found = [(when, method) for when, method in found if when is not None]
    if not found:
        return None, ""
    when, method = max(found, key=lambda item: item[0])
    return when, data_manifest.METHOD_TEXT.get(method, "")


def build_infos(
    cedula: str, data_dir: Path, tables: dict[str, pd.DataFrame], award_dates=None,
    cgr_rows: pd.DataFrame | None = None, laws: pd.DataFrame | None = None,
    cases: pd.DataFrame | None = None, audit: pd.DataFrame | None = None, registry_rows: int | None = None,
) -> dict[str, Info]:
    """One Info per data set for this institution. Nothing here is typed in by hand."""
    manifest = data_manifest.load(data_dir)
    infos: dict[str, Info] = {}
    legal = {"nexus": cases, "cgr_informes": audit, "sinalevi": laws}
    for key, dataset in DATASETS.items():
        when, origin = _files_updated(data_dir, dataset.files, str(cedula), manifest) if dataset.files else (None, "")
        period, records, loaded = None, None, True
        table = tables.get(key) if key in tables and key != "proveedores" else None
        if key in tables and key != "proveedores":
            loaded = table is not None and not table.attrs.get("retrieval_error") and (
                not table.empty or table.attrs.get("source_available") is True
            )
            records = None if not loaded else len(table)
            if loaded and dataset.date_column and dataset.date_column in table.columns:
                period = _period(parse_sicop_dates(table[dataset.date_column]))
        if key == "proveedores":
            records = registry_rows
            loaded = bool(registry_rows)
        if key == "adjudicaciones" and award_dates is not None:
            period = _period(award_dates)
        if key in legal and legal[key] is not None:
            frame = legal[key]
            records = len(frame)
            if dataset.date_column and dataset.date_column in frame.columns:
                period = _period(frame[dataset.date_column])
        if key == "cgr_presupuesto" and cgr_rows is not None and not cgr_rows.empty:
            retrieved = pd.to_datetime(cgr_rows["retrieval_date"], errors="coerce").dropna()
            if not retrieved.empty:
                when = datetime.combine(retrieved.max().date(), time.min, tzinfo=data_manifest.COSTA_RICA)
                origin = ("Fecha de consulta registrada en los datos (solo fecha)"
                          + (f"; consultas del {retrieved.min():%d/%m/%Y} al {retrieved.max():%d/%m/%Y}"
                             if retrieved.min() != retrieved.max() else ""))
            years = sorted(cgr_rows["fiscal_year"].dropna().astype(int).unique())
            if years:
                period = f"años fiscales {years[0]} a {years[-1]}"
                if "period_status" in cgr_rows.columns and (cgr_rows["period_status"] == "current_year_to_date").any():
                    partial = sorted(cgr_rows.loc[cgr_rows["period_status"] == "current_year_to_date", "fiscal_year"].unique())
                    period += f" (parcial: {', '.join(str(int(y)) for y in partial)})"
            records = len(cgr_rows)
        text = UNAVAILABLE
        if when is not None:
            text = f"{when:%d/%m/%Y}" if origin.startswith("Fecha de consulta") else _fmt_moment(when)
        info = Info(key, when, text, origin, period, records, loaded)
        if key == "cgr_presupuesto" and cgr_rows is not None:
            metadata = row_metadata(dataset.label, key, cgr_rows, (
                "institution_id", "fiscal_year",
            ), info=info, period=period)
        else:
            metadata = (dataset_metadata(info),)
        infos[key] = Info(key, when, text, origin, period, records, loaded, metadata)
    return infos


def dataset_metadata(info: Info) -> Metadata:
    dataset = DATASETS[info.key]
    consultation = info.origin.startswith(("Registrada al descargar", "Fecha de consulta"))
    local = info.origin.startswith(("Fecha del archivo", "Fecha de modificación"))
    return Metadata(
        dataset.label, dataset.source, official_url=dataset.url,
        retrieved=info.updated_text if consultation else None,
        local_updated=info.updated_text if local else None, date_note=info.origin,
        fields=(dataset.date_column,) if dataset.date_column else (), period=info.period,
        method="Corte local de la fuente; el enlace general no abre un registro individual.",
    )


def row_metadata(
    label: str, dataset_key: str, rows: pd.DataFrame, id_fields: tuple[str, ...] = (),
    *, info: Info | None = None, period: str | None = None,
    kind: DataKind = DataKind.ORIGINAL, method: str = "", fields: tuple[str, ...] = (),
    url_rows: pd.DataFrame | None = None,
) -> tuple[Metadata, ...]:
    """Preserve supplied links and IDs; never interpolate an ID into a URL."""
    base = dataset_metadata(info or Info(dataset_key))
    ids = tuple(
        (column, str(cleaned)) for column in id_fields
        if column in rows
        for raw in rows[column].drop_duplicates()
        if (cleaned := normalize_scalar(raw, field=column)) is not None
    )
    links = []
    supplied = rows if url_rows is None else url_rows
    for column, record in (("url_oficial", True), ("url_nexus", True), ("source_url", False)):
        if column in supplied:
            portals = {dataset.url for dataset in DATASETS.values()}
            links += [(url, record and url not in portals) for value in supplied[column].drop_duplicates()
                      if (url := official_url(value)) is not None]
    if not links:
        links = [(base.official_url, False)]
    retrieved = base.retrieved
    date_note = base.date_note
    if "retrieval_date" in rows:
        dates = [str(cleaned) for raw in rows["retrieval_date"].drop_duplicates()
                 if (cleaned := normalize_scalar(raw, field="retrieval_date")) is not None]
        retrieved = " · ".join(dates) or None
        date_note = "Fecha de consulta registrada en retrieval_date; no es la actualización del sistema fuente."
    return tuple(Metadata(
        label, base.source, kind, ids, url, record, base.source_updated,
        retrieved, base.local_updated, date_note, fields, method or base.method,
        period or base.period,
    ) for url, record in dict.fromkeys(links))


def methods_for(view: str, period: str | None) -> tuple[Metadata, ...]:
    """Descriptions of existing computations; not another implementation of the rules."""
    rows = []
    if view in {"resumen", "gasto_adjudicaciones", "gasto_anomalias", "gasto_proveedores", "detalle", "etapas", "marco"}:
        rows += [
            Metadata("Monto de referencia en CRC", "SICOP → plataforma", DataKind.CALCULATED,
                     fields=("monto orden pedido", "tipo moneda", "tipo cambio crc", "monto adjudicado api"),
                     method="Suma de órdenes por procedimiento: CRC directo o monto × tipo cambio. "
                            "Si no hay monto de órdenes, usa la adjudicación publicada; no es lo pagado.",
                     period=period),
            Metadata("Identificadores normalizados", "SICOP → plataforma", DataKind.TRANSFORMED,
                     fields=("número de procedimiento", "no sicop", "cédula proveedor"),
                     method="Espacios y guiones normalizados para relacionar claves; conserva ceros iniciales. "
                            "Los identificadores originales se conservan en la trazabilidad del expediente.",
                     period=period),
            Metadata("Categoría y etapa analíticas", "Plataforma", DataKind.INFERRED,
                     fields=("descripción", "nro contrato", "no orden pedido"),
                     method="Categoría asignada automáticamente desde la descripción; etapa analítica "
                            "a partir de adjudicación, contrato y orden. No equivale al estado oficial del concurso.",
                     period=period),
        ]
    if view in {"gasto_proveedores", "detalle"}:
        rows += [
            Metadata("Adjudicaciones únicas por proveedor", "SICOP · adjudicatarios", DataKind.CALCULATED,
                     fields=("institucion_id", "número de procedimiento", "cédula proveedor", "fecha_adj"),
                     method="Cuenta relaciones publicadas únicas institución–procedimiento–identificación normalizada. "
                            "Líneas y contratos no añaden adjudicaciones; indicador y lista comparten filtros.",
                     period=period),
            Metadata("Proveedor según contrato o registro", "SICOP → plataforma", DataKind.INFERRED,
                     fields=("cédula proveedor", "nro procedimiento", "nro sicop", "fuente relación"),
                     method="Vínculo mediante claves verificables cuando falta información del adjudicatario. "
                            "El nombre del registro es de referencia, no una certificación histórica. "
                            "Una referencia contractual no acredita una adjudicación adicional.",
                     period=period),
        ]
    if view in {"duracion", "gasto_anomalias", "detalle"}:
        rows.append(Metadata(
            "Duración y ventana de ofertas", "SICOP → plataforma", DataKind.CALCULATED,
            fields=("fecha publicación", "fecha adj firme", "fecha inicio recepción", "fecha cierre recepción"),
            method="Duración analítica: publicación → firmeza, en días enteros. Ventana del expediente: "
                   "inicio → cierre con precisión publicada. El indicador histórico ventana_ofertas_dias "
                   "mide publicación → cierre, no la ventana real; no calcula intervalos sin ambos extremos.",
            period=period,
        ))
    if view in {"gasto_anomalias", "duracion", "detalle"}:
        rows.append(Metadata(
            "Alertas estadísticas", "Plataforma", DataKind.CALCULATED,
            fields=("monto_total_crc", "tipo procedimiento", "plazo_proceso_dias", "ventana_ofertas_dias"),
            method="Reglas existentes comparan valores, promedios, dispersión y condiciones de plazo en "
                   "la selección. «¿Por qué se marcó?» muestra el criterio, valores y referencia exactos. "
                   "Señal de revisión, no confirmación de irregularidad.",
            period=period,
        ))
    return tuple(rows)


def freshness_range(infos: dict[str, Info], keys: tuple[str, ...]) -> tuple[datetime | None, datetime | None]:
    stamps = [infos[k].updated for k in keys if k in infos and infos[k].updated is not None]
    return (min(stamps), max(stamps)) if stamps else (None, None)


def _day(moment: datetime) -> str:
    return f"{moment:%d/%m/%Y}"


def freshness_text(infos: dict[str, Info], keys: tuple[str, ...]) -> str:
    oldest, newest = freshness_range(infos, keys)
    if newest is None:
        return UNAVAILABLE
    if _day(oldest) == _day(newest):
        return _fmt_moment(newest)
    return f"del {_day(oldest)} (la más antigua) al {_fmt_moment(newest)}"


# ── differences recorded between sources ──────────────────────────────────────

def amount_discrepancy(summary: pd.DataFrame) -> Finding | None:
    """Procedures where the order-based amount differs from the published award amount."""
    if summary is None or summary.empty or not {"monto adjudicado api", "monto_total_crc"} <= set(summary.columns):
        return None
    published = pd.to_numeric(summary["monto adjudicado api"], errors="coerce")
    platform = pd.to_numeric(summary["monto_total_crc"], errors="coerce")
    both = (published > 0) & (platform > 0)
    differs = both & ((platform - published).abs() > (platform.abs() * 1e-6).clip(lower=1.0))
    if not differs.any():
        return None
    return Finding(
        "discrepancia", "Monto: órdenes de pedido frente a la adjudicación publicada",
        f"En {int(differs.sum()):,} de {int(both.sum()):,} procedimientos con ambos montos, las dos fuentes de "
        "SICOP registran cifras distintas (suma de esos procedimientos, con los filtros actuales).",
        (("SICOP · órdenes de pedido", fmt_crc(platform[differs].sum())),
         ("SICOP · adjudicación publicada", fmt_crc(published[differs].sum()))),
        "La plataforma usa las órdenes de pedido cuando existen y, si no, el monto de adjudicación. No se determina "
        "cuál cifra es la correcta: contraste con el expediente oficial.",
        ("resumen", "gasto_adjudicaciones", "gasto_anomalias", "gasto_proveedores", "etapas", "detalle"),
    )


def provider_amount_gap(unreconciled: int, total: int) -> Finding | None:
    if not unreconciled or not total:
        return None
    return Finding(
        "discrepancia", "Montos por proveedor frente al total del procedimiento",
        f"En {unreconciled:,} de {total:,} procedimientos con adjudicatarios, los montos por proveedor no se "
        "pudieron reconciliar con el total del procedimiento (con los filtros actuales).",
        (("SICOP · adjudicatarios (subtotales)", "no reconciliados"), ("SICOP · adjudicación (total)", "se usa el total")),
        "Solo se atribuye el monto completo a un proveedor cuando es el único. No se determina qué cifra es la correcta.",
        ("resumen", "gasto_proveedores", "detalle"),
    )


def registry_gap(unidentified: int, total: int, registry_date: str | None) -> Finding | None:
    if not total:
        return None
    return Finding(
        "calidad", "Proveedores que no figuran en el registro",
        f"{unidentified:,} de {total:,} proveedores adjudicados no figuran en el registro de proveedores"
        + (f" (actualizado el {registry_date})" if registry_date else "")
        + "; su naturaleza jurídica, tamaño y ubicación aparecen como «No identificado».",
        (), None, ("gasto_proveedores", "detalle"),
    )


def set_context(context: Context) -> None:
    st.session_state[CONTEXT_KEY] = context


def get_context() -> Context:
    return st.session_state.get(CONTEXT_KEY) or Context()


# ── rendering ─────────────────────────────────────────────────────────────────

def _link(text: str, url: str | None) -> str:
    valid = official_url(url)
    return f'<a href="{escape(valid)}" target="_blank" rel="noopener noreferrer">{escape(text)}</a>' if valid else escape(text)


def metadata_html(items: tuple[Metadata, ...] | list[Metadata]) -> str:
    columns = ("Dato o métrica", "Clasificación", "Sistema fuente", "Fechas y significado",
               "Identificadores publicados", "Campos y método", "Período aplicado", "Enlace oficial")
    rows = []
    for item in items:
        dates = (
            f"Actualización del sistema fuente: {display_text(item.source_updated)}. "
            f"Consulta/descarga: {display_text(item.retrieved)}. "
            f"Archivo local: {display_text(item.local_updated)}."
        )
        if item.date_note:
            dates += " " + item.date_note
        ids = "; ".join(f"{display_text(key)}: {display_text(value)}" for key, value in item.original_ids)
        fields = ", ".join(display_text(field) for field in item.fields)
        values = [item.label, item.kind.value, item.source, dates, ids or UNAVAILABLE,
                  (fields + ". " if fields else "") + display_text(item.method), display_text(item.period)]
        link = (_link("Abrir registro oficial" if item.record_link else "Abrir portal oficial (consulta general)",
                      item.official_url) if item.official_url else
                "No disponible en la fuente: enlace oficial no suministrado.")
        rows.append("<tr>" + "".join(f"<td>{escape(display_text(value))}</td>" for value in values)
                    + f"<td>{link}</td></tr>")
    return (
        '<div class="obs-explain-scroll" role="region" tabindex="0" '
        'aria-label="Trazabilidad de datos y métricas (desplazable)">'
        '<table class="obs-explain-table"><caption>Procedencia, transformación y alcance</caption><thead><tr>'
        + "".join(f'<th scope="col">{column}</th>' for column in columns)
        + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
    )


def render_metadata(items: tuple[Metadata, ...] | list[Metadata], *, label="Fuente y actualización") -> None:
    with st.expander(label):
        st.markdown(metadata_html(items), unsafe_allow_html=True)
        st.caption("Un enlace al portal es una consulta general, no un enlace al registro. "
                   "Fecha de consulta o de archivo no equivale a actualización del sistema fuente.")


def _table(infos: list[Info]) -> str:
    head = "".join(f'<th scope="col">{c}</th>' for c in (
        "Conjunto de datos", "Fuente (portal general)", "Consulta/archivo y significado", "Cobertura del corte", "Registros"))
    rows = []
    for info in infos:
        dataset = DATASETS[info.key]
        if not info.loaded:
            period = FILES_NOT_LOADED
        else:
            period = info.period or dataset.no_period or UNAVAILABLE
        origin = f'<span class="obs-detail-source">{escape(info.origin)}</span>' if info.origin else ""
        rows.append(
            f'<tr><th scope="row">{escape(dataset.label)}</th><td>{_link(dataset.source, dataset.url)}</td>'
            f"<td>{escape(info.updated_text)}{origin}</td><td>{escape(period)}</td>"
            f'<td>{"" if info.records is None else f"{info.records:,}"}</td></tr>'
        )
    return (
        '<div class="obs-explain-scroll" role="region" tabindex="0" aria-label="Fuentes de datos (desplazable)">'
        '<table class="obs-explain-table"><caption>Fuentes, fecha de actualización y período por conjunto de datos'
        f"</caption><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def _finding_html(finding: Finding) -> str:
    values = "".join(f"<li><strong>{escape(name)}:</strong> {escape(value)}</li>" for name, value in finding.values)
    return (
        f"<li><strong>{escape(finding.title)}.</strong> {escape(finding.detail)}"
        + (f"<ul>{values}</ul>" if values else "")
        + (f' <span class="obs-detail-source">{escape(finding.note)}</span>' if finding.note else "")
        + "</li>"
    )


def sources_summary(view: str, context: Context | None = None) -> tuple[str, str]:
    """(sources text, freshness text) for a view."""
    context = context or get_context()
    keys = tuple(k for k in VIEWS[view] if k in context.infos)
    names = list(dict.fromkeys(DATASETS[k].source.split(" (")[0] for k in keys))
    return " · ".join(names), freshness_text(context.infos, keys)


def render_sidebar(scope_text: str | None = None) -> None:
    """Compact list for the sidebar; same data and wording as the table."""
    context = get_context()
    if scope_text:
        st.caption(scope_text)
    for info in context.infos.values():
        dataset = DATASETS[info.key]
        period = info.period or dataset.no_period or UNAVAILABLE
        st.markdown(
            f"**{dataset.label}** — {dataset.source}. Actualización: {info.updated_text}. "
            f"Período: {period}."
        )
    st.caption(NOTICE)


def render(view: str, expanded: bool = False, scope_text: str | None = None,
           metadata: tuple[Metadata, ...] | list[Metadata] = ()) -> None:
    """The same block in every view: sources, update date, period, note, differences and notice."""
    context = get_context()
    keys = [k for k in VIEWS[view] if k in context.infos]
    sources, freshness = sources_summary(view, context)
    with st.container(key=f"obs_provenance_{view}"):
        st.markdown(
            '<div class="obs-prov" role="note" aria-label="Fuentes de los datos y aviso">'
            f'<p><strong>Fuentes:</strong> {escape(sources) or UNAVAILABLE} · '
            f"<strong>Consulta / corte local:</strong> {escape(freshness)}</p>"
            f'<p class="obs-prov-notice">{escape(NOTICE)}</p></div>',
            unsafe_allow_html=True,
        )
        with st.expander("Fuente y actualización", expanded=expanded):
            st.markdown(_table([context.infos[k] for k in keys]), unsafe_allow_html=True)
            import analytical_context

            scope = analytical_context.get_scope()
            period = scope_text or (scope.period if scope else None)
            if scope:
                st.caption("Período aplicado: " + scope.period + ". Institución: " + scope.institution)
            details = tuple(metadata) or tuple(
                replace(entry, period=period) for key in keys for entry in context.infos[key].metadata
            )
            st.markdown(metadata_html((*details, *methods_for(view, period))), unsafe_allow_html=True)
            if scope_text:
                st.caption("Alcance de esta vista: " + scope_text)
            st.markdown("**Nota metodológica**")
            st.markdown(METHOD_NOTE)
            limits = [DATASETS[k].limitation for k in keys if DATASETS[k].limitation]
            limits += [
                f"{DATASETS[k].label}: {context.infos[k].origin}." for k in keys
                if context.infos[k].origin.startswith("Fecha de modificación del archivo local")
            ]
            limits += [
                f"{DATASETS[k].label}: el archivo no está cargado." for k in keys if not context.infos[k].loaded
            ]
            if limits:
                st.markdown("**Limitaciones de calidad**")
                st.markdown("\n".join(f"- {text}" for text in dict.fromkeys(limits)))
            shown = [f for f in context.findings if view == "todas" or view in f.views]
            for kind, title in (("discrepancia", "Diferencias registradas entre fuentes"),
                                ("calidad", "Calidad de los datos en esta selección")):
                items = [f for f in shown if f.kind == kind]
                if items:
                    st.markdown(f"**{title}**")
                    st.markdown(f"<ul>{''.join(_finding_html(f) for f in items)}</ul>", unsafe_allow_html=True)
            if not any(f.kind == "discrepancia" for f in shown):
                st.caption("No hay diferencias registradas entre fuentes para esta vista con la selección actual.")
