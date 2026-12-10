"""Evidence-based availability shared by source readers and presentation."""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
import logging
import re


class DataAvailability(StrEnum):
    AVAILABLE = "available"
    NOT_AVAILABLE_AT_SOURCE = "missing"
    NOT_APPLICABLE = "not-applicable"
    PENDING_UPDATE = "pending"
    RELATIONSHIP_NOT_RESOLVED = "relationship-not-resolved"
    QUERY_ERROR = "error"
    UNKNOWN = "unknown"

    # Compatibility for the existing timeline API and CSS.
    MISSING = NOT_AVAILABLE_AT_SOURCE
    PENDING = PENDING_UPDATE
    ERROR = QUERY_ERROR


MESSAGES = {
    DataAvailability.AVAILABLE: "Dato disponible",
    DataAvailability.NOT_AVAILABLE_AT_SOURCE: "No disponible en la fuente",
    DataAvailability.NOT_APPLICABLE: "No aplica",
    DataAvailability.PENDING_UPDATE: "Pendiente de actualización",
    DataAvailability.RELATIONSHIP_NOT_RESOLVED: "No fue posible relacionar el dato",
    DataAvailability.QUERY_ERROR: "No se pudo consultar la información",
    DataAvailability.UNKNOWN: "Estado del dato desconocido",
}
HELP = {
    DataAvailability.AVAILABLE: "",
    DataAvailability.NOT_AVAILABLE_AT_SOURCE:
        "La fuente consultada no suministra este dato en el corte cargado. Consulte el expediente oficial.",
    DataAvailability.NOT_APPLICABLE:
        "Los datos explícitos del registro indican que este campo no corresponde.",
    DataAvailability.PENDING_UPDATE:
        "El estado del registro permite una actualización posterior. Revise la fecha de actualización.",
    DataAvailability.RELATIONSHIP_NOT_RESOLVED:
        "No se verificó un vínculo mediante identificadores confiables. Consulte la fuente o reporte el problema.",
    DataAvailability.QUERY_ERROR:
        "Intente nuevamente. Si persiste, reporte el problema; no se puede concluir que el dato no exista.",
    DataAvailability.UNKNOWN:
        "No hay evidencia suficiente para explicar la ausencia. Verifique la fuente o reporte el problema.",
}
_LEGACY_UNKNOWN = {"información no disponible", "no disponible", "dato no disponible", "no identificado"}


@dataclass(frozen=True)
class DataValue:
    value: object
    state: DataAvailability
    detail: str = ""

    def __post_init__(self):
        if self.state == DataAvailability.AVAILABLE:
            from display_values import normalize_scalar

            cleaned = normalize_scalar(self.value)
            object.__setattr__(self, "value", cleaned)
            if cleaned is None:
                object.__setattr__(self, "state", DataAvailability.UNKNOWN)

    @property
    def text(self) -> str:
        return str(self.value) if self.state == DataAvailability.AVAILABLE else MESSAGES[self.state]

    @property
    def help(self) -> str:
        return " ".join(part for part in (self.detail, HELP[self.state]) if part)


def data_value(value=None, *, missing_state=DataAvailability.UNKNOWN, detail="",
               query_error=False, not_applicable=False, pending=False) -> DataValue:
    from display_values import normalize_scalar

    if isinstance(value, DataValue):
        return value
    if query_error:
        return DataValue(None, DataAvailability.QUERY_ERROR, detail)
    cleaned = normalize_scalar(value)
    if isinstance(cleaned, str):
        labels = {message.casefold(): state for state, message in MESSAGES.items()
                  if state != DataAvailability.AVAILABLE}
        labels["no fue posible relacionar el proveedor"] = DataAvailability.RELATIONSHIP_NOT_RESOLVED
        if cleaned.casefold() in labels:
            return DataValue(None, labels[cleaned.casefold()], detail)
    if isinstance(cleaned, str) and cleaned.casefold() in _LEGACY_UNKNOWN:
        cleaned = None
    if cleaned is not None:
        return DataValue(cleaned, DataAvailability.AVAILABLE, detail)
    state = (
        DataAvailability.NOT_APPLICABLE if not_applicable else
        DataAvailability.PENDING_UPDATE if pending else missing_state
    )
    return DataValue(None, state, detail)


def source_missing_state(frame) -> DataAvailability:
    """An absent local table is not evidence that the original source omits a field."""
    if frame is None:
        return DataAvailability.UNKNOWN
    if frame.attrs.get("retrieval_error"):
        return DataAvailability.QUERY_ERROR
    if frame.attrs.get("source_available") is False:
        return DataAvailability.UNKNOWN
    if frame.empty and frame.attrs.get("source_available") is not True:
        return DataAvailability.UNKNOWN
    return DataAvailability.NOT_AVAILABLE_AT_SOURCE


def log_status(state: DataAvailability, *, source: str, field: str, identifiers=None,
               error_type: str = "", logger=None) -> None:
    """Only public procurement keys; never supplier IDs, names, raw values or exceptions."""
    public = {}
    for key, value in (identifiers or {}).items():
        if key in {"institution", "procedure", "contract", "tender"}:
            text = str(value)
            if re.fullmatch(r"[A-Za-z0-9_-]{1,100}", text):
                public[key] = text
    diagnostic = {
        "state": state.value, "source": source[:160], "field": field[:160],
        "identifiers": public, "error_type": error_type[:80],
        "queried_at": datetime.now(timezone.utc).isoformat(),
    }
    target = logger or logging.getLogger(__name__)
    level = logging.ERROR if state == DataAvailability.QUERY_ERROR else logging.WARNING
    target.log(level, "Data availability: %s", diagnostic, extra={"data_availability": diagnostic})


def render_status(state: DataAvailability, *, detail: str = "") -> None:
    import streamlit as st

    message = MESSAGES[state] + (". " + detail if detail else "")
    if state == DataAvailability.QUERY_ERROR:
        st.error(message)
    elif state == DataAvailability.RELATIONSHIP_NOT_RESOLVED:
        st.warning(message)
    else:
        st.info(message)
    if HELP[state]:
        st.caption(HELP[state])
