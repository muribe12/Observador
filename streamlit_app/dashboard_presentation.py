"""Presentation states shared by the dashboard and its focused tests."""

import logging
from pathlib import Path
import re
import textwrap

import pandas as pd
import plotly.graph_objects as go
from display_values import MissingReason, format_number, normalize_number, sanitize_figure


logger = logging.getLogger(__name__)


def wrap_chart_label(value: str, width: int = 34) -> str:
    """Wrap display text without dropping words or changing underlying labels."""
    return "<br>".join(
        line
        for paragraph in re.split(r"<br\s*/?>", value)
        for line in (textwrap.wrap(paragraph, width=width, break_on_hyphens=False) or [""])
    )


def style_dashboard_figure(figure: go.Figure) -> None:
    """Apply shared presentation rules without changing plotted data or ranges."""
    sanitize_figure(figure)
    title = wrap_chart_label(figure.layout.title.text or "")
    title_lines = title.count("<br>") + 1
    has_legend = figure.layout.showlegend is not False and any(
        trace.showlegend is not False and bool(trace.name)
        for trace in figure.data if hasattr(trace, "showlegend")
    )
    margin = figure.layout.margin
    figure.update_layout(
        autosize=True,
        height=figure.layout.height or 440,
        font=dict(family='Inter, "Segoe UI", Arial, sans-serif', size=12, color="#555064"),
        title=dict(text=title, font=dict(size=15, color="#25243A"),
                   x=0.02, xanchor="left",
                   y=1 - min(title_lines * 20 / (figure.layout.height or 440), 0.8),
                   yanchor="top"),
        margin=dict(l=max(margin.l or 0, 40), r=max(margin.r or 0, 32),
                    t=max(margin.t or 0, 28 + title_lines * 22),
                    b=max(margin.b or 0, 110 if has_legend else 64)),
        legend=dict(
            font=dict(size=12, color="#555064"), title_font=dict(size=12, color="#555064"),
            orientation="h", x=0, xanchor="left", y=-0.02, yanchor="top", maxheight=0.18,
        ),
    )
    aliases = {}
    for trace in figure.data:
        for dimension in ("x", "y"):
            values = getattr(trace, dimension, None)
            if values is not None:
                for value in values:
                    if isinstance(value, str) and len(value) > 20:
                        aliases[value] = wrap_chart_label(value, 20)
    for axis in (*figure.select_xaxes(), *figure.select_yaxes()):
        axis.update(
            automargin=True, title_standoff=14,
            title_font=dict(size=12), tickfont=dict(size=12),
            labelalias={**(axis.labelalias or {}), **aliases},
        )
    if len(tuple(figure.select_yaxes())) == 1:
        bar_labels = list(dict.fromkeys(
            str(value) for trace in figure.data
            if isinstance(trace, go.Bar) and trace.orientation == "h"
            for value in (trace.y if trace.y is not None else ())
        ))
        if bar_labels:
            lines = max(wrap_chart_label(label, 20).count("<br>") + 1 for label in bar_labels)
            figure.layout.height = max(
                figure.layout.height, min(1400, len(bar_labels) * (lines * 15 + 8)
                                          + figure.layout.margin.t + figure.layout.margin.b)
            )
    for annotation in figure.layout.annotations or ():
        annotation.text = wrap_chart_label(annotation.text or "", 26)
        annotation.font.size = max(annotation.font.size or 12, 12)
        if annotation.xref and annotation.xref.endswith(" domain") and annotation.yref != "paper":
            annotation.update(x=0, xanchor="left")
    for trace in figure.data:
        if isinstance(trace, go.Bar) and isinstance(trace.textposition, str) and trace.textposition == "outside":
            trace.cliponaxis = False
            figure.layout.margin.r = max(figure.layout.margin.r, 64)
        if hasattr(trace, "textfont") and (
            trace.textfont.size is None or isinstance(trace.textfont.size, (int, float))
        ):
            trace.textfont.size = max(trace.textfont.size or 12, 12)
        if isinstance(trace, go.Indicator):
            trace.number.font.size = min(trace.number.font.size or 30, 30)
            trace.title.update(text=wrap_chart_label(trace.title.text or "", 26),
                               font_size=max(trace.title.font.size or 12, 12))
            trace.gauge.axis.tickfont.size = 12
    if figure.data and all(isinstance(trace, go.Indicator) for trace in figure.data):
        figure.update_layout(
            height=max(figure.layout.height, 190),
            margin=dict(l=28, r=28, t=40, b=18),
        )
    figure.layout.title.y = 1 - min(title_lines * 20 / figure.layout.height, 0.8)


FILTER_KEYS = {
    "institution": "dashboard_institution",
    "years": "dashboard_years",
    "categories": "dashboard_categories",
    "procedure_types": "dashboard_types",
    "include_unknown": "dashboard_include_unknown",
}


def saved_filter_state(filters: dict, institutions) -> dict:
    if not isinstance(filters.get("institution"), str) or filters["institution"] not in institutions:
        raise ValueError("La institución guardada no está disponible.")
    for field in ("years", "categories", "procedure_types"):
        values = filters.get(field, [])
        expected = int if field == "years" else str
        if not isinstance(values, list) or any(
            not isinstance(value, expected) or isinstance(value, bool) for value in values
        ):
            raise ValueError("Los filtros guardados no tienen un formato compatible.")
    if not isinstance(filters.get("include_unknown", True), bool):
        raise ValueError("La opción de datos sin fecha o dimensión no es compatible.")
    return {
        key: filters.get(field, True if field == "include_unknown" else [])
        for field, key in FILTER_KEYS.items()
    }

LEGAL_COLUMNS = (
    ("numero_ley", "titulo", "tipo", "organo_emisor", "fecha_publicacion",
     "estado", "materia"),
    ("cedula_institucion", "fecha_resolucion", "jurisdiccion"),
    ("cedula_institucion", "numero_informe", "titulo_informe", "tipo_auditoria",
     "area_auditoria", "fecha_informe", "periodo_fiscal", "proceso", "url_oficial"),
)


def fmt_crc(value):
    return format_number(value, prefix="₡", field="monto CRC")


def fmt_crc_millions(value):
    value = normalize_number(value, field="monto CRC")
    if value is None:
        return MissingReason.UNKNOWN.value
    millions = value / 1_000_000
    return f"₡{millions:,.1f}M" if millions >= 1 else f"₡{value:,.0f}"


def load_legal_sources(
    data_dir: Path, nexus_filename: str, institution_id: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str | None]:
    """Return display schemas plus an explicit error when sources cannot load."""
    filenames = ("sinalevi_sample.csv", nexus_filename, "contraloria_informes.csv")
    frames = []
    try:
        for filename, required in zip(filenames, LEGAL_COLUMNS):
            frame = pd.read_csv(
                data_dir / filename, sep=";", dtype={"cedula_institucion": str},
            )
            if not set(required).issubset(frame.columns):
                raise ValueError("Missing legal display columns")
            frames.append(frame)
    except (OSError, ValueError, UnicodeError, pd.errors.ParserError) as exc:
        logger.error("Legal sources unavailable (%s)", type(exc).__name__)
        empty = tuple(pd.DataFrame(columns=columns) for columns in LEGAL_COLUMNS)
        return (
            empty[0], empty[1], empty[2],
            "Fuentes legales no disponibles. Reintenta la carga o contacta al equipo de datos.",
        )
    laws, cases, audit = frames
    audit = audit[audit["cedula_institucion"].eq(str(institution_id))].copy()
    return laws, cases, audit, None
