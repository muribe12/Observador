"""Missing-data semantics at source and presentation boundaries.

Analytical nulls stay null; only the display layer supplies a human-readable reason.
"""

from enum import Enum
from functools import lru_cache
import logging
import math
from numbers import Number
import re

import pandas as pd
from pandas.api.types import is_scalar
from data_availability import DataAvailability, DataValue, MESSAGES, data_value, log_status

logger = logging.getLogger(__name__)


class MissingReason(str, Enum):
    SOURCE = MESSAGES[DataAvailability.NOT_AVAILABLE_AT_SOURCE]
    NOT_APPLICABLE = MESSAGES[DataAvailability.NOT_APPLICABLE]
    PENDING = MESSAGES[DataAvailability.PENDING_UPDATE]
    RELATION = MESSAGES[DataAvailability.RELATIONSHIP_NOT_RESOLVED]
    SUPPLIER_RELATION = "No fue posible relacionar el proveedor"
    QUERY_ERROR = MESSAGES[DataAvailability.QUERY_ERROR]
    UNKNOWN = MESSAGES[DataAvailability.UNKNOWN]


TECHNICAL_EMPTY = frozenset({
    "nan", "null", "undefined", "none", "<na>", "<null>", "nat",
    "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity",
})


@lru_cache(maxsize=256)
def _warn_invalid(field: str, kind: str) -> None:
    # No raw values/identifiers; bound repeated warnings during dashboard reruns.
    logger.warning("Invalid display input: field=%s kind=%s", field, kind)
    log_status(DataAvailability.UNKNOWN, source="presentation", field=field, error_type=kind, logger=logger)


def normalize_scalar(value, *, field: str = "value"):
    """Return a clean scalar or None, preserving zero, False and identifier strings."""
    if not is_scalar(value):
        _warn_invalid(field, "non_scalar")
        return None
    if value is None or pd.isna(value):
        return None
    if isinstance(value, str):
        text = value.replace("\xa0", " ").strip()
        if text.casefold() in TECHNICAL_EMPTY:
            _warn_invalid(field, "technical_token")
            return None
        return text or None
    if isinstance(value, Number):
        if isinstance(value, complex) or not math.isfinite(value):
            _warn_invalid(field, "non_finite_number")
            return None
    return value


def display_text(value, reason: MissingReason = MissingReason.UNKNOWN, *, field: str = "value") -> str:
    if isinstance(value, DataValue):
        return value.text
    cleaned = normalize_scalar(value, field=field)
    if cleaned is None:
        return reason.value
    return data_value(cleaned).text


def normalize_number(value, *, field: str = "number"):
    cleaned = normalize_scalar(value, field=field)
    if cleaned is None:
        return None
    if isinstance(cleaned, bool) or not isinstance(cleaned, (str, Number)):
        _warn_invalid(field, "invalid_number")
        return None
    number = pd.to_numeric(cleaned, errors="coerce")
    if normalize_scalar(number, field=field) is None:
        _warn_invalid(field, "invalid_number")
        return None
    return number


def format_number(value, pattern: str = ",.0f", *, prefix: str = "", suffix: str = "",
                  reason: MissingReason = MissingReason.UNKNOWN, field: str = "number") -> str:
    number = normalize_number(value, field=field)
    return reason.value if number is None else f"{prefix}{number:{pattern}}{suffix}"


def normalize_text_series(series: pd.Series, *, field: str) -> pd.Series:
    """Clean source strings before joins/grouping, never stringify actual nulls."""
    text = series.astype("string").str.replace("\xa0", " ", regex=False).str.strip()
    invalid = text.str.casefold().isin(TECHNICAL_EMPTY)
    if invalid.any():
        _warn_invalid(field, "technical_token")
    cleaned = text.mask(invalid | text.eq(""))
    if pd.api.types.is_string_dtype(series.dtype) or pd.api.types.is_object_dtype(series.dtype):
        return cleaned.astype(series.dtype)
    return cleaned


def normalize_source_frame(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    for column in out:
        values = out[column]
        if pd.api.types.infer_dtype(values, skipna=True) in {"string", "unicode"}:
            out[column] = normalize_text_series(values, field=str(column))
    return out


def normalize_numeric_series(series: pd.Series, *, field: str) -> pd.Series:
    cleaned = (
        normalize_text_series(series, field=field)
        if pd.api.types.is_string_dtype(series.dtype) or pd.api.types.is_object_dtype(series.dtype)
        else series
    )
    numbers = pd.to_numeric(cleaned, errors="coerce")
    if (cleaned.notna() & numbers.isna()).any():
        _warn_invalid(field, "invalid_number")
    infinite = numbers.isin([float("inf"), -float("inf")])
    if infinite.any():
        _warn_invalid(field, "non_finite_number")
    return numbers.mask(infinite)


def sum_available(series: pd.Series):
    """A total with no reported amounts is unknown, not a reported zero."""
    return series.sum(min_count=1)


def format_date(value, pattern: str = "%Y-%m-%d") -> str:
    cleaned = normalize_scalar(value, field="date")
    if cleaned is None:
        return MissingReason.UNKNOWN.value
    parsed = pd.to_datetime(cleaned, errors="coerce")
    if pd.isna(parsed):
        _warn_invalid("date", "invalid_date")
        return MissingReason.UNKNOWN.value
    return parsed.strftime(pattern)


def presentation_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Copy for display only: retain numerical dtypes, order, index and selection IDs."""
    out = frame.copy()
    for column in out:
        values = out[column]
        if isinstance(values.dtype, pd.CategoricalDtype):
            values = values.astype(object)
        out[column] = values.map(lambda value: normalize_scalar(value, field=str(column)))
    return out


def table_presentation(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep typed quantities and selection IDs; contextualize missing supplier names."""
    shown = presentation_frame(frame)
    supplier_ids = next((column for column in shown
                         if str(column).casefold() in {"cédula", "cédula proveedor", "cedulas_prov"}), None)
    if supplier_ids is not None:
        for column in shown:
            if str(column).casefold() in {"proveedor", "proveedores", "nombre proveedor"}:
                shown[column] = [
                    display_text(name, MissingReason.SUPPLIER_RELATION, field=str(column))
                    for name, identifier in zip(shown[column], shown[supplier_ids])
                ]
    return shown


def render_dataframe(data, *args, **kwargs):
    import streamlit as st

    if isinstance(data, pd.DataFrame):
        data = table_presentation(data)
        config = dict(kwargs.get("column_config") or {})
        for column in data:
            if not data[column].isna().any():
                continue
            current = config.get(column, {})
            if current is None:
                continue
            if isinstance(current, str):
                current = {"label": current}
            if not current.get("width"):
                config[column] = {**current, "width": 240}
        kwargs["column_config"] = config
    kwargs["placeholder"] = display_text(kwargs.get("placeholder", MissingReason.UNKNOWN.value))
    return st.dataframe(data, *args, **kwargs)


def sanitize_figure(figure) -> None:
    """Normalize visible labels/hover data, not trace IDs or finite plotted quantities."""
    custom_pattern = re.compile(r"%\{customdata\[(\d+)\](?::[^}]*)?\}")
    for trace in figure.data:
        if (trace.type == "indicator" and trace.visible is not False
                and normalize_scalar(trace.value, field="chart.indicator") is None):
            trace.visible = False
            x = trace.domain.x if trace.domain.x is not None else (0, 1)
            y = trace.domain.y if trace.domain.y is not None else (0, 1)
            figure.add_annotation(
                x=sum(x) / 2, y=sum(y) / 2, xref="paper", yref="paper", showarrow=False,
                text=MissingReason.UNKNOWN.value,
            )
        if getattr(trace, "name", None) is not None:
            trace.name = display_text(trace.name, field="chart.name")
        for field in ("text", "hovertext", "labels", "ticktext"):
            values = getattr(trace, field, None)
            if values is not None:
                trace[field] = (
                    display_text(values, field=f"chart.{field}") if is_scalar(values)
                    else [display_text(value, field=f"chart.{field}") for value in values]
                )
        for dimension in ("x", "y"):
            values = getattr(trace, dimension, None)
            if values is not None and not is_scalar(values):
                categorical = any(isinstance(value, str) for value in values)
                trace[dimension] = [
                    display_text(value, field=f"chart.{dimension}") if categorical
                    else normalize_scalar(value, field=f"chart.{dimension}")
                    for value in values
                ]
        custom = getattr(trace, "customdata", None)
        template = getattr(trace, "hovertemplate", None)
        if custom is not None and len(custom):
            rows = [
                list(row) if not is_scalar(row) else [row] for row in custom
            ]
            cleaned_rows = [
                [normalize_scalar(value, field="chart.customdata") for value in row] for row in rows
            ]
            if (isinstance(template, str) and custom_pattern.search(template)
                    and any(value is None for row in cleaned_rows for value in row)):
                trace.hovertemplate = [
                    custom_pattern.sub(
                        lambda match: (
                            MissingReason.UNKNOWN.value
                            if int(match[1]) >= len(row) or row[int(match[1])] is None
                            else match[0]
                        ), template,
                    )
                    for row in cleaned_rows
                ]
            trace.customdata = [
                [MissingReason.UNKNOWN.value if value is None else value for value in row]
                for row in cleaned_rows
            ]
    for axis in (*figure.select_xaxes(), *figure.select_yaxes()):
        if axis.ticktext is not None:
            axis.ticktext = [display_text(value, field="chart.ticktext") for value in axis.ticktext]
    for annotation in figure.layout.annotations or ():
        annotation.text = display_text(annotation.text, field="chart.annotation")


def render_plotly_chart(figure, *args, **kwargs):
    import streamlit as st

    sanitize_figure(figure)
    return st.plotly_chart(figure, *args, **kwargs)
