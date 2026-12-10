"""Source-backed SICOP milestones; dates never imply that an event has occurred."""

from dataclasses import dataclass
from datetime import datetime
import logging
import re
from typing import Literal

import pandas as pd

from display_values import normalize_scalar
from data_availability import DataAvailability, MESSAGES, log_status, source_missing_state

logger = logging.getLogger(__name__)
Precision = Literal["date", "minute", "second"]
_PRECISION_RANK = {"date": 0, "minute": 1, "second": 2}


DateState = DataAvailability
STATE_TEXT = {**MESSAGES, DateState.AVAILABLE: "Fecha disponible"}


@dataclass(frozen=True)
class Event:
    when: pd.Timestamp | None
    label: str
    source: str
    detail: str | None = None
    state: DateState = DateState.MISSING
    precision: Precision = "second"

    def __post_init__(self):
        if self.when is not None and self.state == DateState.MISSING:
            object.__setattr__(self, "state", DateState.AVAILABLE)


@dataclass(frozen=True)
class Interval:
    value: str | None
    state: DateState
    detail: str


def _parse(value, source: str) -> tuple[pd.Timestamp, Precision]:
    text = str(value).strip()
    iso = bool(re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", text))
    if not iso and not re.match(r"^\d{2}/\d{2}/\d{4}(?:$|\s)", text):
        raise ValueError("unsupported_date_format")
    if not iso:
        datetime.strptime(text[:10], "%d/%m/%Y")
    when = pd.to_datetime(text, format="ISO8601" if iso else "mixed", dayfirst=not iso)
    if pd.isna(when):
        raise ValueError("invalid_date")
    if when.tzinfo is not None:
        when = when.tz_convert("America/Costa_Rica").tz_localize(None)
    clock = re.search(r"[ T](\d{2}:\d{2})(:\d{2})?", text)
    precision: Precision = "second" if clock and clock[2] else "minute" if clock else "date"
    # Enriched midnight timestamps cannot certify the original source's hour.
    if source == "enriched" and when == when.normalize():
        precision = "date"
    return when, precision


def read_event(
    label: str, candidates: list[tuple[str, str, pd.DataFrame]],
    missing_state: DateState = DateState.MISSING,
    *, identifiers=None,
) -> Event:
    failures = []
    unavailable = False
    for source, column, rows in candidates:
        origin = f"SICOP · {source} · {column}" if source != "enriched" else f"Plataforma · {column}"
        if rows.attrs.get("retrieval_error"):
            failures.append(origin)
            log_status(DateState.QUERY_ERROR, source=source, field=column,
                       identifiers=identifiers, error_type=rows.attrs.get("error_type", "source_recovery"), logger=logger)
            continue
        if source != "enriched":
            unavailable |= source_missing_state(rows) == DateState.UNKNOWN
        values = [
            value for raw in rows.get(column, pd.Series(dtype="object"))
            if (value := normalize_scalar(raw)) is not None
        ]
        if not values:
            continue
        dates: set[tuple[pd.Timestamp, Precision]] = set()
        not_applicable = False
        invalid = False
        for value in values:
            if str(value).strip().casefold() in {"no aplica", "no aplicable", "n/a"}:
                not_applicable = True
                continue
            try:
                dates.add(_parse(value, source))
            except (ValueError, TypeError, OverflowError):
                invalid = True
                logger.warning("Invalid SICOP milestone: source=%s field=%s", source, column)
                log_status(DateState.QUERY_ERROR, source=source, field=column,
                           identifiers=identifiers, error_type="invalid_date", logger=logger)
        best = max(dates, key=lambda item: _PRECISION_RANK[item[1]]) if dates else None
        incompatible = False
        if best is not None:
            reference, _ = best
            incompatible = any(
                when.date() != reference.date() if precision == "date" else
                when.floor("min") != reference.floor("min") if precision == "minute" else
                when != reference
                for when, precision in dates
            )
        if incompatible or (dates and (invalid or not_applicable)):
            logger.warning("Conflicting SICOP milestone: source=%s field=%s", source, column)
            log_status(DateState.QUERY_ERROR, source=source, field=column,
                       identifiers=identifiers, error_type="conflicting_dates", logger=logger)
            return Event(None, label, origin, "La fuente publica valores incompatibles para este hito.",
                         DateState.ERROR)
        if best is not None:
            when, precision = best
            note = "Fecha publicada; no certifica que el hito ya haya ocurrido."
            if failures:
                note += " Se utiliza una fuente alternativa porque la principal no pudo validarse."
            return Event(when, label, origin, note, DateState.AVAILABLE, precision)
        if not_applicable and not invalid:
            return Event(None, label, origin, "La fuente indica explícitamente que no aplica.",
                         DateState.NOT_APPLICABLE)
        failures.append(origin)
    source = "; ".join(
        f"SICOP · {s} · {c}" if s != "enriched" else f"Plataforma · {c}" for s, c, _ in candidates
    ) or "Tablas SICOP cargadas"
    if failures:
        return Event(None, label, source, "No se obtuvo una fecha verificable de las fuentes indicadas.",
                     DateState.ERROR)
    if unavailable:
        return Event(None, label, source,
                     "La tabla de origen no está cargada o su cobertura no pudo verificarse.", DateState.UNKNOWN)
    state = missing_state if candidates else DateState.MISSING
    note = (
        "Procedimiento abierto según su estado; no hay una fecha publicada para este hito."
        if state == DateState.PENDING else
        "Este hito no aplica según los datos explícitos del procedimiento."
        if state == DateState.NOT_APPLICABLE else
        "Las fuentes cargadas no publican una fecha para este hito."
    )
    return Event(None, label, source, note, state)


def event_text(event: Event) -> str:
    if event.when is None:
        return STATE_TEXT[event.state]
    if event.precision == "date":
        return event.when.strftime("%Y-%m-%d") + " · Hora no disponible en la fuente"
    return event.when.strftime("%Y-%m-%d %H:%M:%S" if event.precision == "second" else "%Y-%m-%d %H:%M")


def duration_text(seconds: float) -> str:
    parts = []
    for amount, singular, plural in (
        (86400, "día", "días"), (3600, "hora", "horas"), (60, "minuto", "minutos"),
    ):
        count, seconds = divmod(seconds, amount)
        if count:
            parts.append(f"{int(count)} {singular if count == 1 else plural}")
    if seconds or not parts:
        parts.append(f"{seconds:g} {'segundo' if seconds == 1 else 'segundos'}")
    return ", ".join(parts)


def interval_between(start: Event, end: Event) -> Interval:
    if start.when is None or end.when is None:
        state = next(state for state in (
            DateState.ERROR, DateState.RELATIONSHIP_NOT_RESOLVED, DateState.NOT_APPLICABLE,
            DateState.PENDING, DateState.UNKNOWN, DateState.MISSING,
        ) if state in (start.state, end.state))
        return Interval(None, state,
                        f"No calculable. Inicio: {event_text(start)}. Cierre: {event_text(end)}.")
    if "date" in (start.precision, end.precision):
        days = (end.when.date() - start.when.date()).days
        if days >= 0:
            return Interval(f"{days} días entre fechas publicadas", DateState.AVAILABLE,
                            "La duración horaria no es verificable: falta la hora de un extremo.")
    else:
        seconds = (end.when - start.when).total_seconds()
        if seconds >= 0:
            if "minute" in (start.precision, end.precision):
                return Interval("≈ " + duration_text(round(seconds / 60) * 60), DateState.AVAILABLE,
                                "Intervalo aproximado: un extremo solo tiene precisión de minutos.")
            return Interval(duration_text(seconds), DateState.AVAILABLE,
                            "Calculada entre las marcas de tiempo publicadas.")
    logger.warning("Reversed SICOP interval: start=%s end=%s", start.source, end.source)
    return Interval(None, DateState.ERROR, "No calculable: el cierre es anterior al inicio publicado.")


def sequence_issues(events: list[Event]) -> list[str]:
    issues = []
    for start, end in zip(events, events[1:]):
        if start.when is None or end.when is None:
            continue
        reversed_dates = (
            start.when.date() > end.when.date() if "date" in (start.precision, end.precision)
            else start.when > end.when
        )
        if reversed_dates:
            logger.warning("Out-of-order SICOP milestones: %s -> %s", start.source, end.source)
            issues.append(f"«{end.label}» tiene una fecha anterior a «{start.label}».")
    return issues
