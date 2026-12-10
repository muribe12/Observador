"""Contextual data reports; no transport or tracking backend is configured."""

from collections.abc import Callable, MutableMapping
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
from uuid import uuid4

import streamlit as st
import pandas as pd

import analytical_context
from display_values import display_text, normalize_scalar

logger = logging.getLogger(__name__)
ACTION = "Reportar un problema con este dato"
CATEGORIES = (
    "Proveedor incorrecto", "Adjudicación faltante", "Fecha incorrecta o ausente",
    "Monto incorrecto", "Enlace incorrecto", "Problema de visualización", "Otro",
)
IDENTIFIERS = {"institution", "procedure", "supplier", "award", "tender", "contract"}
MODULES = {"expediente": "Expediente", "proveedor": "Proveedor", "adjudicacion": "Adjudicación",
           "anomalia": "Anomalía", "historial": "Historial de adjudicaciones"}
PENDING = "No enviado: integración pendiente. No hay un receptor de reportes configurado."


@dataclass(frozen=True)
class Field:
    label: str
    value: str
    source: str

    def __post_init__(self):
        object.__setattr__(self, "value", display_text(self.value, field=self.label))


@dataclass(frozen=True)
class Context:
    module: str
    identifiers: tuple[tuple[str, str], ...]
    institution: str
    years: tuple[int, ...] | None
    period: str
    filters: tuple[tuple[str, str], ...]
    source: str
    source_cut: str
    app_version: str | None = None


def capture_context(module: str, identifiers: dict, *, source: str,
                    institution: str | None = None, years: tuple[int, ...] | None = None,
                    filters: tuple[tuple[str, str], ...] = ()) -> Context:
    scope = analytical_context.get_scope()
    safe_ids = tuple(sorted(
        (key, str(cleaned)) for key, value in identifiers.items()
        if key in IDENTIFIERS and (cleaned := normalize_scalar(value)) is not None
    ))
    return Context(
        module, safe_ids, institution or (scope.institution if scope else display_text(None)),
        years if years is not None else (scope.years if scope else None),
        analytical_context.years_text(years) if years is not None else (scope.period if scope else display_text(None)),
        (*scope.filters, *filters) if scope else filters,
        source, scope.updated if scope else display_text(None),
    )


@dataclass(frozen=True)
class Problem:
    category: str
    description: str
    field: str
    shown_value: str
    field_source: str
    expected_value: str = ""
    comment: str = ""


def validate(context: Context, problem: Problem) -> tuple[str, ...]:
    errors = []
    if (not context.module or not context.identifiers
            or any(key not in IDENTIFIERS or not value.strip() for key, value in context.identifiers)):
        errors.append("No se pudo identificar el registro. Abra su detalle e inténtelo nuevamente.")
    if problem.category not in CATEGORIES:
        errors.append("Seleccione un tipo de problema.")
    for label, value, limit, required in (
        ("Descripción", problem.description, 4000, True),
        ("Campo afectado", problem.field, 200, True),
        ("Valor mostrado", problem.shown_value, 8000, True),
        ("Valor esperado", problem.expected_value, 2000, False),
        ("Comentario adicional", problem.comment, 2000, False),
    ):
        if required and not value.strip():
            errors.append(f"Complete {label.lower()}.")
        if len(value) > limit:
            errors.append(f"{label}: máximo {limit} caracteres.")
    return tuple(errors)


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def fingerprint(context: Context, problem: Problem) -> str:
    return hashlib.sha256(_json((asdict(context), asdict(problem))).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Report:
    context: Context
    problem: Problem
    report_id: str
    created_at: str
    idempotency_key: str
    schema_version: int = 1

    def to_json(self) -> str:
        return _json(asdict(self))


def build_report(context: Context, problem: Problem) -> Report:
    if errors := validate(context, problem):
        raise ValueError(" ".join(errors))
    return Report(context, problem, str(uuid4()), datetime.now(timezone.utc).isoformat(),
                  fingerprint(context, problem))


@dataclass(frozen=True)
class Receipt:
    reference: str
    accepted: bool


class DeliveryError(Exception):
    pass


Sender = Callable[[Report], Receipt]


def deliver(report: Report, sender: Sender, state: MutableMapping) -> tuple[Receipt, bool]:
    """The future receiver must persist idempotency_key before acknowledging."""
    if validate(report.context, report.problem):
        logger.error("Invalid data report blocked: %s", report.report_id)
        raise DeliveryError("Revise los campos del reporte antes de enviarlo.")
    receipt_key = f"_data_report_receipt_{report.idempotency_key}"
    busy_key = f"_data_report_busy_{report.idempotency_key}"
    if receipt_key in state:
        return state[receipt_key], True
    if state.get(busy_key):
        logger.warning("Data report delivery already in progress: %s", report.report_id)
        raise DeliveryError("Este reporte está en proceso. Espere antes de reintentar.")
    state[busy_key] = True
    try:
        receipt = sender(report)
        if (not isinstance(receipt, Receipt) or receipt.accepted is not True
                or not isinstance(receipt.reference, str) or not receipt.reference.strip()
                or len(receipt.reference) > 100):
            raise ValueError("invalid_acknowledgement")
        state[receipt_key] = receipt
        return receipt, False
    except (DeliveryError, OSError, ValueError, TypeError) as exc:
        logger.error("Data report delivery failed: report=%s error_type=%s",
                     report.report_id, type(exc).__name__)
        raise DeliveryError(
            "No se pudo confirmar el envío. Sus datos se conservan; puede reintentar."
        ) from exc
    finally:
        state.pop(busy_key, None)


def render(context: Context, fields: tuple[Field, ...], *, key: str,
           sender: Sender | None = None, embedded: bool = False) -> None:
    identity = hashlib.sha256(_json((asdict(context), [asdict(f) for f in fields])).encode()).hexdigest()[:16]
    prefix = f"report_{key}_{identity}"
    panel = st.container() if embedded else st.expander(ACTION, key=f"{prefix}_open", on_change="rerun")
    with panel:
        if not embedded and not panel.open:
            return
        st.caption("El registro, la institución, el período y los filtros se incluyen automáticamente.")
        st.caption("No incluya datos de contacto, contraseñas ni información personal ajena al problema.")
        if sender is None:
            st.info(PENDING)
        labels = list(dict.fromkeys(field.label for field in fields))
        selected = st.selectbox("Campo afectado", [*labels, "Otro campo"], key=f"{prefix}_field")
        field = next((field for field in fields if field.label == selected), None)
        with st.form(f"{prefix}_form"):
            category = st.selectbox("Tipo de problema", ["Seleccione un tipo", *CATEGORIES],
                                    key=f"{prefix}_category")
            description = st.text_area("Descripción", max_chars=4000, key=f"{prefix}_description")
            if field is None:
                field_name = st.text_input("Nombre del campo afectado", max_chars=200, key=f"{prefix}_other")
                shown = st.text_area("Valor mostrado", max_chars=8000, key=f"{prefix}_other_value")
                field_source = context.source
            else:
                field_name, field_source = field.label, field.source
                shown = field.value
                st.text_area("Valor mostrado", value=shown, disabled=True,
                             key=f"{prefix}_shown_{labels.index(selected)}")
            expected = st.text_area("Valor esperado (opcional)", max_chars=2000, key=f"{prefix}_expected")
            comment = st.text_area("Comentario adicional", max_chars=2000, key=f"{prefix}_comment")
            action = st.form_submit_button("Preparar reporte" if sender is None else "Enviar reporte")
            if sender is None:
                st.form_submit_button("Enviar reporte", disabled=True,
                                      help="Se habilitará cuando exista un receptor real.")
        problem = Problem(category, description.strip(), field_name.strip(), shown,
                          field_source, expected.strip(), comment.strip())
        draft_key = f"{prefix}_draft"
        if action:
            if errors := validate(context, problem):
                st.session_state.pop(draft_key, None)
                for error in errors:
                    st.error(error)
            else:
                previous = st.session_state.get(draft_key)
                report = (previous if previous and previous.idempotency_key == fingerprint(context, problem)
                          else build_report(context, problem))
                st.session_state[draft_key] = report
                if sender is not None:
                    try:
                        with st.spinner("Enviando reporte…"):
                            receipt, duplicate = deliver(report, sender, st.session_state)
                        if duplicate:
                            st.warning("Este reporte ya recibió confirmación; no se realizó otro envío.")
                        else:
                            st.success("Reporte enviado.")
                            st.text(f"Referencia: {receipt.reference}")
                    except DeliveryError as exc:
                        st.error(str(exc))
        draft = st.session_state.get(draft_key)
        if draft and draft.problem == problem:
            st.caption("Reporte preparado para descargar. La descarga no lo envía.")
            st.download_button("Descargar reporte preparado (JSON)", draft.to_json().encode("utf-8"),
                               "reporte_dato.json", "application/json", key=f"{prefix}_download")
        with st.expander("Contexto incluido en el reporte"):
            for label, value in (
                ("Módulo", MODULES.get(context.module, "Vista actual")),
                ("Institución", context.institution), ("Período", context.period),
                ("Fuente", context.source), ("Consulta/corte local", context.source_cut),
                ("Versión de la aplicación", context.app_version),
            ):
                st.text(f"{label}: {display_text(value)}")
            id_labels = {"institution": "Institución (identificación)", "procedure": "Procedimiento",
                         "supplier": "Proveedor (identificación)", "award": "Acto adjudicación",
                         "tender": "Cartel", "contract": "Contrato"}
            for label, value in context.identifiers:
                st.text(f"{id_labels[label]}: {value}")
            for label, value in context.filters:
                st.text(f"{label}: {display_text(value)}")


def render_rows(frame: pd.DataFrame, *, module: str, identifiers: dict[str, str],
                source: str, key: str) -> None:
    """Report a displayed row, without copying the rest of the table into the payload."""
    if frame.empty:
        return
    row_identity = hashlib.sha256(frame.reindex(columns=list(identifiers.values())).to_json().encode()).hexdigest()[:16]
    with st.expander(ACTION, key=f"report_rows_{key}_{row_identity}", on_change="rerun") as panel:
        if not panel.open:
            return
        position = st.selectbox(
            "Registro que desea reportar", list(range(len(frame))), index=None,
            format_func=lambda n: " · ".join(display_text(frame.iloc[n].get(column))
                                           for column in identifiers.values()),
            key=f"report_row_{key}_{row_identity}",
            placeholder="Seleccione una adjudicación",
        )
        if position is not None:
            row = frame.iloc[position]
            context = capture_context(
                module, {label: row.get(column) for label, column in identifiers.items()}, source=source,
            )
            render(context, tuple(Field(str(label), display_text(value), source)
                                  for label, value in row.items()),
                   key=key, embedded=True)
