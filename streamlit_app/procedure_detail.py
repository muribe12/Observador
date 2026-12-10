"""Detail view for one procurement procedure (expediente).

``build_record`` assembles the record only from tables the dashboard already loads.
Missing dates retain an explicit availability state and are never guessed.
A real zero (for example ₡0 or 0 días) is kept and shown as zero. Nothing here
concludes that a procedure is illegal; alerts are statistical signals explained by
``anomaly_explainer``.
"""

from dataclasses import dataclass, field, replace
from html import escape
from functools import partial
from contextlib import nullcontext

import pandas as pd
import streamlit as st

import anomaly_explainer
import anomaly_rules
import analytical_context
import data_provenance
import data_reporting
import duration_review
import provider_profile
import help_ui
import supplier_relationships
from dashboard_presentation import fmt_crc
from procurement_status import classify_unawarded_status, parse_sicop_dates
from display_values import display_text, normalize_number, normalize_scalar, render_dataframe
from procedure_timeline import (
    DateState, Event, Interval, STATE_TEXT, event_text, interval_between, read_event as _read_event, sequence_issues,
)
from data_availability import (
    DataAvailability, DataValue, MESSAGES, data_value, source_missing_state,
)

UNAVAILABLE = MESSAGES[DataAvailability.UNKNOWN]
PORTAL_URL = "https://www.sicop.go.cr/app/module/bid/public/tenders"
NOT_IN_SOURCES = {
    "Fuente de recursos": "Las fuentes cargadas no incluyen la fuente de recursos.",
    "Documentos del expediente": "Las fuentes cargadas no incluyen enlaces directos a los documentos.",
}


@dataclass(frozen=True)
class Item:
    label: str
    value: str | None
    source: str
    note: str | None = None
    state: DataAvailability = DataAvailability.UNKNOWN


@dataclass
class Record:
    number: str
    found: bool = False
    kind: str = "no_encontrado"  # adjudicado | sin_adjudicar | no_encontrado
    institution: str = ""
    institution_id: str = ""
    updated: str | None = None
    identification: list[Item] = field(default_factory=list)
    status: list[Item] = field(default_factory=list)
    dates: list[Item] = field(default_factory=list)
    money: list[Item] = field(default_factory=list)
    suppliers: list[dict] = field(default_factory=list)
    contracts: list[dict] = field(default_factory=list)
    timeline: list[Event] = field(default_factory=list)
    offer_window: Interval | None = None
    chronology_issues: list[str] = field(default_factory=list)
    sources: list[tuple[str, str]] = field(default_factory=list)
    missing: dict[str, str] = field(default_factory=dict)
    relationship_trace: pd.DataFrame = field(default_factory=pd.DataFrame)
    supplier_status: DataValue = field(default_factory=lambda: data_value())
    contract_status: DataValue = field(default_factory=lambda: data_value())
    provenance: list[data_provenance.Metadata] = field(default_factory=list)


# ── helpers ───────────────────────────────────────────────────────────────────

def _clean(value):
    cleaned = normalize_scalar(value)
    return None if cleaned is None else str(cleaned)


def _date(value) -> pd.Timestamp | None:
    cleaned = _clean(value)
    if cleaned is None:
        return None
    parsed = parse_sicop_dates(pd.Series([cleaned])).iloc[0]
    return None if pd.isna(parsed) else parsed


def date_text(value: pd.Timestamp | None) -> str | None:
    parsed = _date(value)
    return None if parsed is None else parsed.strftime("%Y-%m-%d")


def days_text(value) -> str | None:
    number = normalize_number(value, field="duración")
    return None if number is None else f"{number:.0f} días"


def money_text(value) -> str | None:
    number = normalize_number(value, field="monto")
    return None if number is None else fmt_crc(number)


def _rows(frame, column: str, number: str) -> pd.DataFrame:
    if frame is None:
        result = pd.DataFrame()
        result.attrs["source_available"] = False
        return result
    if frame.empty or column not in frame.columns:
        return frame.iloc[:0].copy()
    return frame[frame[column].map(supplier_relationships.key) == supplier_relationships.key(number)]


def _first(frame: pd.DataFrame, column: str):
    if frame.empty or column not in frame.columns:
        return None
    return _clean(frame.iloc[0][column])


def _state(frame, rows: pd.DataFrame) -> str:
    if frame is not None and frame.attrs.get("retrieval_error"):
        return MESSAGES[DataAvailability.QUERY_ERROR]
    if source_missing_state(frame) == DataAvailability.UNKNOWN:
        return MESSAGES[DataAvailability.UNKNOWN] + ": tabla no cargada"
    return "Con registros" if not rows.empty else "Sin registros para este procedimiento"


# ── record ────────────────────────────────────────────────────────────────────

def build_record(
    number: str, tables: dict, enriched: pd.DataFrame, institution: str,
    institution_id: str, updated: str | None, registry: pd.DataFrame | None = None,
    provenance_infos: dict[str, data_provenance.Info] | None = None,
) -> Record:
    tables = supplier_relationships.integrate_tables(tables, registry)
    number = supplier_relationships.key(number) or str(number).strip()
    read_event = partial(_read_event, identifiers={"procedure": number, "institution": institution_id})
    enr = _rows(enriched, "número de procedimiento", number)
    pliego = _rows(tables.get("detalle_pliego"), "número procedimiento", number)
    estados = _rows(tables.get("estados_concurso"), "número procedimiento", number)
    adj = supplier_relationships.latest_awards(
        _rows(tables.get("adjudicaciones"), "número de procedimiento", number)
    )
    provs = _rows(tables.get("adjudicatarios"), "número de procedimiento", number)
    conts = _rows(tables.get("contratos"), "nro procedimiento", number)
    ords = _rows(tables.get("ordenes_pedido"), "número procedimiento", number)
    offers = _rows(tables.get("ofertas"), "número de procedimiento", number)

    record = Record(number, institution=institution, institution_id=institution_id, updated=updated)
    record.relationship_trace = _rows(tables.get("_supplier_trace"), "número de procedimiento", number)
    for source, frame in (
        ("adjudicaciones", adj), ("detalle_pliego", pliego), ("estados_concurso", estados),
        ("adjudicatarios", provs), ("contratos", conts), ("ordenes_pedido", ords), ("ofertas", offers),
    ):
        trace = record.relationship_trace
        original = trace[trace["Fuente"].eq(source)] if not trace.empty else pd.DataFrame()
        evidence = original if not original.empty else frame
        fields = ("Procedimiento original", "Cartel original", "Contrato", "Acto adjudicación",
                  "Identificación original", "Identificador")
        record.provenance.extend(data_provenance.row_metadata(
            data_provenance.DATASETS[source].label, source, evidence, fields,
            info=(provenance_infos or {}).get(source),
            url_rows=frame,
            kind=data_provenance.DataKind.ORIGINAL if not original.empty else data_provenance.DataKind.TRANSFORMED,
            method="Identificadores publicados antes de la normalización, conservados en la trazabilidad."
                   if not original.empty else
                   "Tabla cargada y normalizada; las fechas conservan la precisión publicada. "
                   "No se inventan identificadores originales ni enlaces individuales.",
        ))
    record.missing = dict(NOT_IN_SOURCES)
    record.sources = [
        ("Adjudicaciones en firme (SICOP)", _state(tables.get("adjudicaciones"), adj)),
        ("Pliego del procedimiento (SICOP)", _state(tables.get("detalle_pliego"), pliego)),
        ("Estado del concurso (SICOP)", _state(tables.get("estados_concurso"), estados)),
        ("Adjudicatarios (SICOP)", _state(
            tables.get("_source_adjudicatarios"),
            _rows(tables.get("_source_adjudicatarios"), "número de procedimiento", number),
        )),
        ("Contratos (SICOP)", _state(tables.get("contratos"), conts)),
        ("Órdenes de pedido (SICOP)", _state(tables.get("ordenes_pedido"), ords)),
        ("Ofertas (SICOP)", _state(tables.get("ofertas"), offers)),
        ("Registro de proveedores (SICOP)",
         "Tabla no cargada" if registry is None or registry.empty else "Con registros"),
    ]
    if enr.empty and pliego.empty and estados.empty and adj.empty:
        return record

    record.found = True
    record.kind = "adjudicado" if not enr.empty or not adj.empty else "sin_adjudicar"
    description = _first(enr, "descripción") or _first(pliego, "descripción") or _first(adj, "descripción api")
    publication = read_event("Publicación del procedimiento", [
        ("detalle_pliego", "fecha publicación", pliego),
        ("estados_concurso", "fecha publicación", estados),
        ("enriched", "fecha_publicacion", enr),
    ])
    start = read_event("Inicio de recepción de ofertas", [("detalle_pliego", "fecha inicio recepción", pliego)])
    end = read_event("Cierre de recepción de ofertas", [("detalle_pliego", "fecha cierre recepción", pliego)])
    published, closing = publication.when, end.when
    official = _first(estados.tail(1), "estado concurso") if not estados.empty else None
    if official is None and record.kind == "sin_adjudicar":
        official = classify_unawarded_status(
            pd.Series([closing]), None
        ).iloc[0] if closing is not None else None
    stage = _first(enr, "etapa") if record.kind == "adjudicado" else "Sin adjudicar"
    cartel = _first(adj, "no sicop") or _first(pliego, "número sicop")
    open_procedure = official in {"Recepción de ofertas", "En evaluación", "En apertura"}
    downstream_state = DateState.PENDING if open_procedure else DateState.MISSING
    supplier_error = any(
        tables.get(name, pd.DataFrame()).attrs.get("retrieval_error")
        for name in ("_source_adjudicatarios", "contratos")
    )
    record.supplier_status = data_value(
        missing_state=(DataAvailability.UNKNOWN
                       if source_missing_state(tables.get("_source_adjudicatarios")) == DataAvailability.UNKNOWN
                       else DataAvailability.RELATIONSHIP_NOT_RESOLVED),
        query_error=supplier_error, pending=(
            open_procedure and record.kind == "sin_adjudicar"
            and source_missing_state(tables.get("_source_adjudicatarios")) != DataAvailability.UNKNOWN
        ),
        detail="No se ha verificado un proveedor adjudicado para este expediente.",
    )
    record.contract_status = data_value(
        missing_state=source_missing_state(tables.get("contratos")),
        query_error=conts.attrs.get("retrieval_error", False), pending=(
            open_procedure and source_missing_state(tables.get("contratos")) != DataAvailability.UNKNOWN
        ),
    )
    if open_procedure:
        start = read_event("Inicio de recepción de ofertas", [
            ("detalle_pliego", "fecha inicio recepción", pliego),
        ], DateState.PENDING)
        end = read_event("Cierre de recepción de ofertas", [
            ("detalle_pliego", "fecha cierre recepción", pliego),
        ], DateState.PENDING)
    invitation = read_event("Invitación", [("detalle_pliego", "fecha invitación", pliego)])
    opening = read_event("Apertura de ofertas", [
        ("detalle_pliego", "fecha apertura", pliego), ("estados_concurso", "fecha apertura", estados),
    ])
    recommendation = read_event("Recomendación", [])
    decision = read_event("Adjudicación (fecha del acto)", [])
    communication = read_event("Comunicación de la adjudicación", [
        ("adjudicaciones", "fecha comunicación", adj),
    ], downstream_state)
    firm = read_event("Adjudicación en firme", [
        ("adjudicaciones", "fecha adj firme", adj), ("enriched", "fecha_adj", enr),
    ], downstream_state)
    appeal_state = (
        DateState.NOT_APPLICABLE if (_first(adj, "permite recursos") or "").casefold() == "no"
        else downstream_state
    )
    appeal = read_event("Fecha máxima para presentar recursos", [
        ("adjudicaciones", "fecha maxima recursos", adj),
    ], appeal_state)
    record.offer_window = interval_between(start, end)
    record.chronology_issues = sequence_issues([publication, start, end, opening, communication, firm])
    events = [publication, invitation, start, end, opening, recommendation, decision,
              communication, firm, appeal, read_event("Firma del contrato", []),
              read_event("Inicio de ejecución", []), read_event("Fin de ejecución", [])]

    record.identification = [
        Item("Identificador del procedimiento", number, "SICOP"),
        Item("Número de cartel SICOP", cartel, "SICOP"),
        Item("Municipalidad", institution, "Plataforma (institución seleccionada)"),
        Item("Descripción de la compra", description, "SICOP (pliego)"),
        Item("Unidad de compra", _first(pliego, "nombre unidad compra"), "SICOP (pliego)"),
        Item("Tipo de procedimiento", _first(enr, "tipo procedimiento") or _first(pliego, "tipo procedimiento"),
             "SICOP"),
        Item("Modalidad", _first(pliego, "modalidad procedimiento"), "SICOP (pliego)"),
        Item("Categoría de compra", _first(enr, "categoría"), "Clasificación automática de la plataforma",
             "La categoría la asigna la plataforma a partir de la descripción."),
    ]
    record.status = [
        Item("Etapa", stage, "Plataforma (a partir de contrato y orden de pedido)"),
        Item("Estado oficial del concurso", official, "SICOP (estado del concurso)"),
        Item("Permite recursos", _first(adj, "permite recursos"), "SICOP (adjudicación)"),
    ]
    record.dates = [
        Item(label, event_text(event), event.source, event.detail)
        for label, event in [
            ("Fecha de publicación", publication), ("Invitación", invitation),
            ("Inicio de recepción de ofertas", start), ("Cierre de recepción de ofertas", end),
            ("Fecha de apertura", opening), ("Recomendación", recommendation),
            ("Adjudicación (fecha del acto)", decision), ("Comunicación de la adjudicación", communication),
            ("Adjudicación en firme", firm), ("Fecha máxima para recursos", appeal),
        ]
    ] + [
        Item("Duración del proceso", days_text(_first(enr, "plazo_proceso_dias")),
             "Plataforma (publicación → adjudicación en firme)",
             "Indicador analítico en días enteros; los intervalos cronológicos conservan las horas."
             if published is not None and firm.when is not None
             else "No se puede calcular: falta la fecha de publicación o la de adjudicación en firme."),
        Item("Ventana de ofertas", record.offer_window.value or STATE_TEXT[record.offer_window.state],
             "Plataforma (inicio → cierre de recepción)", record.offer_window.detail),
    ]
    api_amount = _first(adj, "monto adjudicado api")
    record.money = [
        Item("Monto adjudicado", money_text(_first(enr, "monto_total_crc")),
             "SICOP (órdenes de pedido o adjudicación)",
             "Se toma de las órdenes de pedido cuando existen; si no, del monto de adjudicación. "
             "No es lo pagado."),
        Item("Monto según la adjudicación publicada", money_text(api_amount), "SICOP (adjudicación)"),
        Item("Ofertas recibidas", None if offers.empty else str(len(offers)), "SICOP (ofertas)"),
    ]

    known = registry if registry is not None else pd.DataFrame()
    for _, row in provs.iterrows():
        entry = provider_profile.registry_row(known, row.get("cédula proveedor")) if not known.empty else {}
        supplier = supplier_relationships.supplier_value(
            _clean(row.get("nombre proveedor")) or _clean(entry.get("nombre proveedor")),
            row.get("cédula proveedor"), reason=row.get("motivo relación"),
        )
        if supplier_error and supplier.state != DataAvailability.AVAILABLE:
            supplier = data_value(query_error=True)
        record.suppliers.append({
            "Proveedor": supplier,
            "Cédula": _clean(row.get("cédula proveedor")),
            "Naturaleza jurídica": provider_profile.legal_kind_label(entry.get("tipo proveedor (SICOP)")),
            "Monto adjudicado": money_text(row.get("monto adjudicado crc")),
            "Origen de la relación": _clean(row.get("fuente relación")),
        })
    contract_keys = set()
    notice_keys = set()
    for _, row in conts.iterrows():
        validity = _clean(row.get("vigencia contrato"))
        unit = _clean(row.get("unidad vigencia"))
        contract = {
            "Contrato": _clean(row.get("nro contrato")),
            "Versión": _clean(row.get("secuencia")),
            "Vigencia": f"{validity} {unit}".strip() if validity else None,
            "Modificación": _clean(row.get("tipo modificacion")) or _clean(row.get("contrato modificado")),
        }
        label = f"Contrato notificado ({contract['Contrato'] or 'sin número'}"
        if contract["Versión"]:
            label += f"; versión {contract['Versión']}"
        notice = read_event(label + ")", [("contratos", "fecha notificación", pd.DataFrame([row]))])
        signature = (contract["Contrato"], contract["Versión"], notice.when, notice.state,
                     validity, unit, contract["Modificación"])
        if contract["Contrato"] and signature in contract_keys:
            continue
        contract_keys.add(signature)
        contract["Notificación"] = event_text(notice)
        record.contracts.append(contract)
        notice_signature = (contract["Contrato"], contract["Versión"], notice.when, notice.state)
        if not contract["Contrato"] or notice_signature not in notice_keys:
            events.append(notice)
            notice_keys.add(notice_signature)
    if conts.empty:
        events.append(read_event("Notificación de contrato", [
            ("contratos", "fecha notificación", conts),
        ], downstream_state))
    if not offers.empty and "fecha presenta oferta" in offers:
        submissions = [
            read_event("Presentación de ofertas registrada", [
                ("ofertas", "fecha presenta oferta", pd.DataFrame({"fecha presenta oferta": [value]})),
            ]) for value in offers["fecha presenta oferta"].drop_duplicates()
        ]
        valid = sorted((e for e in submissions if e.when is not None), key=lambda e: e.when)
        if valid:
            note = "Extremo de las fechas publicadas de presentación; no define la ventana de recepción."
            events.append(replace(valid[0], label="Primera presentación de ofertas registrada", detail=note))
            if valid[-1].when != valid[0].when:
                events.append(replace(valid[-1], label="Última presentación de ofertas registrada", detail=note))
        if any(e.state == DateState.ERROR for e in submissions):
            events.append(Event(None, "Presentaciones con fecha no verificable", "SICOP · ofertas · fecha presenta oferta",
                                "No todas las fechas de presentación pudieron validarse.", DateState.ERROR))
        elif not valid:
            events.append(submissions[0])
    else:
        events.append(read_event("Presentación de ofertas registrada", [
            ("ofertas", "fecha presenta oferta", offers),
        ]))
    if not ords.empty:
        orders = ords["no orden pedido"].nunique() if "no orden pedido" in ords.columns else len(ords)
        events.append(Event(
            None, f"Órdenes de pedido registradas: {orders}", "SICOP (órdenes de pedido)",
            "La fuente no incluye la fecha de las órdenes de pedido.",
        ))
    else:
        events.append(read_event("Emisión de órdenes de pedido", []))
    record.timeline = sorted(
        events, key=lambda e: (e.when is None, e.when if e.when is not None else pd.Timestamp.min)
    )
    own_date = firm.when if firm.when is not None else publication.when
    record.provenance = [
        replace(item, period=str(own_date.year) if own_date is not None else None)
        for item in record.provenance
    ]
    return record


def dataframe_with_open(
    frame: pd.DataFrame, key: str, number_col: str, open_procedure, *, open_contracts=None, **kwargs,
) -> None:
    """Table whose rows (or a keyboard-accessible selector) open the procedure detail."""
    actions = st.container(key=f"obs_open_{key}")
    selection = render_dataframe(
        frame, key=f"{key}_table", on_select="rerun", selection_mode="single-row", **kwargs,
    )
    rows = selection.selection.rows
    preselected = str(frame.iloc[rows[0]][number_col]) if rows else None
    numbers = [str(n) for n in frame[number_col].dropna().astype(str).unique()]
    if not numbers:
        return
    with actions:
        if len(numbers) <= 300:
            chosen = st.selectbox(
                "Ver el detalle de un procedimiento (también puede seleccionar una fila de la tabla)",
                numbers, index=numbers.index(preselected) if preselected in numbers else 0,
                key=f"{key}_pick_{preselected or 'none'}",
            )
        else:
            chosen = preselected
            st.caption(
                "Seleccione una fila de la tabla para ver su detalle. Con teclado, use "
                "«Investigar Procedimiento» en la barra lateral."
            )
        st.button(
            "Ver detalle del procedimiento", key=f"{key}_open", disabled=not chosen,
            on_click=open_procedure, args=(chosen,),
            help="Abre el expediente sin cambiar la vista ni los filtros.",
        )
        if open_contracts is not None:
            st.button(
                "Ver contratos", key=f"{key}_contracts", disabled=not chosen,
                on_click=open_contracts, args=(chosen,),
                help="Consulta los contratos publicados del procedimiento seleccionado, "
                     "sin atribuir todos sus contratos a un único proveedor.",
            )


def deep_link(institution_id: str, number: str) -> str:
    return f"?institucion={institution_id}&procedimiento={number}"


# ── rendering ─────────────────────────────────────────────────────────────────

def _value_html(item: Item) -> str:
    result = data_value(item.value, missing_state=item.state)
    text = escape(result.text)
    if result.state != DataAvailability.AVAILABLE:
        return (f'<span class="obs-na">{text}</span>'
                + (f'<span class="obs-detail-source">{escape(result.help)}</span>' if not item.note else ""))
    return text


def items_html(title: str, items: list[Item]) -> str:
    rows = "".join(
        f"<dt>{escape(item.label)}</dt><dd>{_value_html(item)}"
        f'<span class="obs-detail-source">Fuente: {escape(item.source)}</span>'
        + (f'<span class="obs-detail-source">{escape(item.note)}</span>' if item.note else "")
        + "</dd>"
        for item in items
    )
    return f'<section class="obs-detail-group"><h4>{escape(title)}</h4><dl>{rows}</dl></section>'


def table_html(caption: str, rows: list[dict], availability: DataValue | None = None) -> str:
    if not rows:
        result = availability or data_value()
        return (f'<p class="obs-na">{escape(caption)}: {escape(result.text)}.</p>'
                f'<p class="obs-detail-source">{escape(result.help)}</p>')
    columns = list(rows[0])
    head = "".join(f'<th scope="col">{escape(c)}</th>' for c in columns)
    body = "".join(
        "<tr>" + "".join(
            f"<td>{escape(display_text(row.get(c), field=c))}</td>" for c in columns
        ) + "</tr>" for row in rows
    )
    return (
        '<div class="obs-explain-scroll" role="region" tabindex="0" '
        f'aria-label="{escape(caption)} (desplazable)"><table class="obs-explain-table">'
        f"<caption>{escape(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
        "</table></div>"
    )


def timeline_html(events: list[Event]) -> str:
    dated = sorted((e for e in events if e.when is not None), key=lambda e: e.when)
    undated = [e for e in events if e.when is None]

    def rows(group: list[Event]) -> str:
        items = []
        previous = None
        for event in group:
            when = event_text(event)
            if event.when is not None:
                machine = event.when.strftime(
                    "%Y-%m-%d" if event.precision == "date" else
                    "%Y-%m-%dT%H:%M" if event.precision == "minute" else "%Y-%m-%dT%H:%M:%S"
                )
                if event.precision != "date":
                    machine += "-06:00"
                when = f'<time datetime="{machine}">{escape(when)}</time>'
            else:
                when = escape(when)
            elapsed = ""
            if previous is not None:
                interval = interval_between(previous, event)
                if interval.value is not None:
                    elapsed = (
                        '<span class="obs-detail-source">Desde el hito anterior con fecha: '
                        f"{escape(interval.value)}.</span>"
                    )
            items.append(
                f'<li class="obs-timeline-{event.state}"><span class="obs-timeline-date">{when}</span>'
                f"<strong>{escape(display_text(event.label))}</strong>"
                f'<span class="obs-filter-chip">{escape(STATE_TEXT[event.state])}</span>'
                f'<span class="obs-detail-source">Fuente: {escape(event.source)}</span>'
                + (f'<span class="obs-detail-source">{escape(event.detail)}</span>' if event.detail else "")
                + elapsed + "</li>"
            )
            previous = event if event.when is not None else None
        return "".join(items)

    return (
        '<section aria-label="Cronología del expediente"><h4>Hitos con fecha publicada</h4>'
        + (f'<ol class="obs-timeline">{rows(dated)}</ol>' if dated else
           '<p class="obs-na">No hay fechas verificables para ordenar cronológicamente.</p>')
        + '<h4>Hitos sin fecha verificable</h4><p>Se muestran por separado porque no es posible '
        'ubicarlos en la cronología.</p>'
        + (f'<ul class="obs-timeline">{rows(undated)}</ul>' if undated else '<p>Todos los hitos tienen fecha.</p>')
        + "</section>"
    )


def offer_window_html(record: Record) -> str:
    window = record.offer_window
    if window is None:
        return f'<p class="obs-na">Ventana de ofertas: {UNAVAILABLE}.</p>'
    endpoints = {e.label: e for e in record.timeline}
    items = [
        Item(e.label, event_text(e), e.source, e.detail)
        for label in ("Inicio de recepción de ofertas", "Cierre de recepción de ofertas")
        if (e := endpoints.get(label)) is not None
    ]
    items.append(Item("Duración de la ventana", window.value or STATE_TEXT[window.state],
                      "Inicio → cierre de recepción"))
    return (
        '<section aria-label="Ventana de recepción de ofertas">'
        + items_html("Ventana de recepción de ofertas", items)
        + f'<p class="obs-timeline-{window.state}">{escape(window.detail)}</p></section>'
    )


def render_record(
    record: Record, origin: str | None, scope_text: str, proc_summary: pd.DataFrame,
    related_renderer=None, *, comparison_scope: analytical_context.Scope | None = None,
) -> None:
    """Full detail view; callers provide navigation buttons around it."""
    signals = anomaly_rules.signals_for_procedure(proc_summary, record.number)
    flagged = sum(
        1 for kind in ("monto", "plazo") if signals[kind] and signals[kind]["signals"]
    )
    stage = next((i.value for i in record.status if i.label == "Etapa"), None)
    official = next((i.value for i in record.status if i.label == "Estado oficial del concurso"), None)
    if record.kind == "sin_adjudicar":
        alerts = "No aplica: aún sin adjudicación"
    elif not signals["in_scope"]:
        alerts = "No evaluado con los filtros actuales"
    else:
        alerts = f"{flagged} tipo(s) de alerta estadística" if flagged else "Sin alertas con las reglas actuales"
    st.markdown(
        '<div class="obs-detail-head" role="region" aria-label="Resumen del expediente">'
        f'<p class="obs-detail-id">{escape(display_text(record.number))}</p>'
        f'<p class="obs-detail-muni">{escape(display_text(record.institution))}</p>'
        '<p class="obs-detail-chips">'
        f'<span class="obs-filter-chip">Etapa: {escape(display_text(stage))}</span>'
        f'<span class="obs-filter-chip">Estado oficial: {escape(display_text(official))}</span>'
        f'<span class="obs-filter-chip">Alertas: {escape(alerts)}</span></p>'
        + (f'<p class="obs-detail-context">Llegó desde: {escape(origin)}. {escape(scope_text)}</p>'
           if origin else f'<p class="obs-detail-context">{escape(scope_text)}</p>')
        + "</div>",
        unsafe_allow_html=True,
    )
    data_provenance.render("detalle", metadata=record.provenance)
    supplier_title = (
        "Proveedor relacionado según contrato"
        if record.suppliers and all(
            (row.get("Origen de la relación") or "").startswith("contratos")
            for row in record.suppliers
        ) else "Proveedor adjudicado"
    )
    record_year = next((item.period for item in record.provenance
                        if item.period and item.period.isdigit()), None)
    report_context = data_reporting.capture_context(
        "expediente", {"procedure": record.number, "institution": record.institution_id},
        source="SICOP / transformaciones de la plataforma", institution=record.institution,
        years=(int(record_year),) if record_year else None,
        filters=(("Selección de origen", scope_text),),
    )
    report_fields = tuple(
        data_reporting.Field(item.label, data_value(item.value, missing_state=item.state).text, item.source)
        for item in (*record.identification, *record.status, *record.dates, *record.money)
    ) + (
        data_reporting.Field(
            supplier_title,
            "; ".join(display_text(row.get("Proveedor")) for row in record.suppliers)
            if record.suppliers else record.supplier_status.text,
            "SICOP / relación adjudicatario–registro–contrato",
        ),
    )
    data_reporting.render(report_context, report_fields, key="expediente")
    tab_summary, tab_contracts, tab_timeline, tab_alerts, tab_sources, tab_related = st.tabs(
        ["Resumen", "Contratos", "Línea de tiempo", "Alertas", "Fuentes y datos", "Procedimientos relacionados"],
        default="Contratos" if st.session_state.get("procedure_focus_contracts") == record.number else "Resumen",
    )
    with tab_summary:
        st.markdown(
            items_html("Identificación", record.identification)
            + items_html("Estado y etapa", record.status)
            + items_html("Fechas y duración", record.dates)
            + items_html(
                "Plazo del proceso",
                duration_review.detail_items(
                    duration_review.reviewed(proc_summary), record.number, record.kind == "adjudicado",
                ),
            )
            + items_html("Monto", record.money),
            unsafe_allow_html=True,
        )
        st.markdown(table_html(supplier_title, record.suppliers, record.supplier_status), unsafe_allow_html=True)
        if record.suppliers:
            st.caption(
                "Naturaleza jurídica según el registro de proveedores de SICOP; «No identificado» "
                "indica que el proveedor no figura allí. Si la adjudicación no informa el nombre, "
                "se consulta el registro por la misma cédula; ese nombre es de referencia, no una "
                "certificación del nombre histórico en la fecha del acto. "
                + provider_profile.CORPORATE_FORM_NOTE
            )
    with tab_contracts:
        st.caption(
            "Contratos publicados de este procedimiento. Puede incluir otros adjudicatarios; "
            "no se atribuyen todos estos contratos al proveedor desde el que inició la consulta."
        )
        st.markdown(table_html("Contratos registrados", record.contracts, record.contract_status), unsafe_allow_html=True)
        st.caption(data_provenance.NOTICE)
    with tab_timeline:
        help_ui.term_popover("ventana_recepcion")
        st.markdown(offer_window_html(record), unsafe_allow_html=True)
        for issue in record.chronology_issues:
            st.warning("Fechas fuera de secuencia en la fuente: " + issue + " No se corrigen automáticamente.")
        st.markdown(timeline_html(record.timeline), unsafe_allow_html=True)
        st.caption(
            "Hora local de Costa Rica (UTC−06:00); formato AAAA-MM-DD. Las fechas publicadas "
            "pueden ser previstas: no certifican que un hito haya ocurrido. Cuando falta la hora, "
            "no se establece un orden dentro del día. Los intervalos conectan marcas disponibles, "
            "no etapas sin fecha ni plazos legales. La presentación de una oferta no sustituye "
            "el inicio y cierre oficiales de recepción."
        )
    with tab_alerts:
        if record.kind == "sin_adjudicar":
            st.info(
                "Las alertas estadísticas se calculan sobre procedimientos adjudicados. Este "
                "procedimiento aún no tiene adjudicación en las fuentes cargadas."
            )
        else:
            comparison_context = (
                analytical_context.using_scope(comparison_scope) if comparison_scope else nullcontext()
            )
            with comparison_context:
                anomaly_explainer.procedure_section(proc_summary, record.number)
    with tab_sources:
        st.markdown(
            table_html("Fuentes consultadas", [{"Fuente": name, "Estado": state} for name, state in record.sources])
            + f'<p class="obs-detail-source"><strong>Fecha de actualización de los datos:</strong> '
            f"{escape(display_text(record.updated))} "
            "(modificación del archivo local de SICOP; no es la fecha de actualización de la fuente).</p>",
            unsafe_allow_html=True,
        )
        st.markdown("**Datos que las fuentes cargadas no incluyen**")
        for label, reason in record.missing.items():
            st.markdown(f"- {label}: {MESSAGES[DataAvailability.NOT_AVAILABLE_AT_SOURCE]}. {reason}")
        trace = record.relationship_trace
        if not trace.empty:
            with st.expander("Trazabilidad de la relación del proveedor"):
                st.caption(
                    "Identificadores publicados y razón técnica de la relación. "
                    "Una fila rechazada no confirma un proveedor adjudicado."
                )
                render_dataframe(trace, hide_index=True)
        st.link_button("Abrir el portal de SICOP (búsqueda general)", PORTAL_URL)
        st.caption(
            f"Para ubicar el expediente en SICOP use el identificador {record.number}"
            + (f" o el número de cartel {next((i.value for i in record.identification if i.label == 'Número de cartel SICOP' and i.value), '')}"
               if any(i.label == "Número de cartel SICOP" and i.value for i in record.identification) else "")
            + ". El portal no recibe enlaces directos desde esta plataforma."
        )
        st.markdown("**Enlace directo a esta plataforma** (añádalo a la dirección de la aplicación):")
        st.code(deep_link(record.institution_id, record.number), language=None)
    with tab_related:
        st.caption(
            "Relaciones descriptivas por identificación jurídica o categoría dentro de la institución. "
            "No se buscan coincidencias por nombre, tipo de procedimiento ni alertas similares; "
            "una relación no es evidencia de irregularidad."
        )
        if related_renderer is not None:
            related_renderer()
        else:
            st.info(MESSAGES[DataAvailability.UNKNOWN] + ". Información insuficiente para consultar relaciones en esta vista.")
