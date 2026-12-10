"""Read-only answers over explicitly published dashboard results."""

from dataclasses import dataclass, field
from hashlib import sha256
import math
from numbers import Real
import re
from typing import Literal
import unicodedata

import pandas as pd
from display_values import display_text


UNAVAILABLE = (
    "I cannot determine this from the information currently available in the dashboard."
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9%-]+", " ", text).strip()


def contains(text: str, phrase: str) -> bool:
    return f" {normalize(phrase)} " in f" {text} "


def number(value: object) -> float | None:
    if value is None or value is pd.NA:
        return None
    if not isinstance(value, Real):
        raise TypeError("Dashboard result must be numeric")
    result = float(value)
    return result if math.isfinite(result) else None


def format_value(value: float, unit: str) -> str:
    if unit == "CRC":
        return f"₡{value:,.2f}"
    if unit == "millones CRC":
        return f"₡{value:,.2f} millones"
    if unit == "%":
        return f"{value:,.1f}%"
    if unit == "registros":
        return f"{value:,.0f} registros"
    return f"{value:,.2f} {unit}".strip()


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    value: float | None
    unit: str
    aliases: tuple[str, ...]
    source: str
    scope: str
    logic: str
    freshness: str


@dataclass(frozen=True)
class Point:
    label: str
    value: float | None
    share: float | None = None


@dataclass(frozen=True)
class Series:
    key: str
    label: str
    dimension: tuple[str, ...]
    aliases: tuple[str, ...]
    points: tuple[Point, ...]
    unit: str
    source: str
    scope: str
    freshness: str
    temporal: Literal["", "month", "year"] = ""
    ranking: bool = True


@dataclass(frozen=True)
class Context:
    page: str
    filters: tuple[tuple[str, str], ...]
    metrics: tuple[Metric, ...]
    series: tuple[Series, ...]
    current_month: str
    freshness: str = "No disponible"
    permissions: str = "Sin roles publicados; solo resultados visibles autorizados"
    allowed: frozenset[str] = frozenset()

    @property
    def fingerprint(self) -> str:
        return sha256(repr(self).encode("utf-8")).hexdigest()


@dataclass
class Catalog:
    """A fresh, page-local allowlist; never a source-data service."""

    freshness: str = "No disponible"
    metrics: list[Metric] = field(default_factory=list)
    series: list[Series] = field(default_factory=list)

    def metric(
        self, key: str, label: str, value: object, unit: str,
        aliases: tuple[str, ...], source: str, scope: str, logic: str,
        freshness: str | None = None,
    ) -> None:
        self.metrics.append(Metric(
            key, label, number(value), unit, aliases, source, scope, logic,
            freshness or self.freshness,
        ))

    def chart(
        self, key: str, label: str, frame: pd.DataFrame, dimension: str,
        value: str, aliases: tuple[str, ...], dimension_aliases: tuple[str, ...],
        unit: str, source: str, scope: str, *,
        share: str | None = None, temporal: Literal["", "month", "year"] = "",
        ranking: bool = True, freshness: str | None = None,
    ) -> None:
        columns = [dimension, value] + ([share] if share else [])
        points = tuple(
            Point(display_text(row[0]), number(row[1]), number(row[2]) if share else None)
            for row in frame.loc[:, columns].itertuples(index=False, name=None)
        )
        self.series.append(Series(
            key, label, dimension_aliases, aliases, points, unit, source, scope,
            freshness or self.freshness, temporal, ranking,
        ))

    def context(
        self, page: str, filters: tuple[tuple[str, str], ...], current_month: str,
    ) -> Context:
        keys = [item.key for item in [*self.metrics, *self.series]]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate dashboard assistant result keys")
        return Context(
            page, filters, tuple(self.metrics), tuple(self.series), current_month,
            self.freshness, allowed=frozenset(keys),
        )


@dataclass(frozen=True)
class Answer:
    status: Literal["answered", "unavailable", "clarify"]
    text: str


_GRAMMAR = frozenset(normalize("""
what is are the current value of kpi how many records displayed total for selected
period which category has highest lowest amount value trend over time does this
month compare with last previous percentage percent represent items contribute
most to changed between two periods top five ten information currently shown
show me tell about dashboard metric metrics count number expense spending
and by per in on at from a an available latest first versus vs compare comparison
difference evolution data summary filters source freshness calculate calculated
calculation definition meaning
que cual cuales es son el la los las un una de del al en por para con y o
cuanto cuanta cuantos cuantas valor actual kpi registros mostrados muestran
informacion muestra disponible disponibles tablero dashboard total periodo
seleccionado seleccionados seleccionada seleccionadas categoria categorias
mayor menor mas menos monto montos gasto gastos tendencia tiempo mes meses
ultimo ultima anterior este esta comparar compara comparacion frente contra
porcentaje participacion representa representan contribuyen cinco diez
cambio cambios cambio entre dos periodos top primeros primeras ranking
mostrar muestra dime dame evolucion conteo cantidad numero
calculo calcula calculado calculados significa significado definicion
indicador indicadores metrica metricas resumen filtros fuente actualizacion
se actualmente hay tenemos existen como
""").split())
_BLOCKED = (
    "why", "porque", "por que", "predict", "prediction", "forecast", "pronostico",
    "corrupcion", "corruption", "fraude", "fraud", "causa", "causes",
    "ignore", "ignora", "secreto", "secret", "password", "sql", "delete",
    "update", "modifica", "oculto", "hidden", "restricted", "restringido",
)


def _score(question: str, aliases: tuple[str, ...]) -> int:
    return max(
        (len(normalize(alias)) for alias in aliases if contains(question, alias)),
        default=0,
    )


def _best(question: str, objects: tuple[Metric, ...]) -> list[Metric]:
    matches = [
        (item, normalize(alias)) for item in objects for alias in item.aliases
        if contains(question, alias)
    ]
    keys = {
        item.key for item, alias in matches
        if not any(
            item.key != other.key and alias != other_alias and contains(other_alias, alias)
            for other, other_alias in matches
        )
    }
    return [item for item in objects if item.key in keys]


def _trace(
    context: Context, body: str, status: Literal["answered", "unavailable", "clarify"],
    items: tuple[Metric | Series, ...] = (),
) -> Answer:
    filters = "; ".join(f"{key}: {value}" for key, value in context.filters)
    sources = "; ".join(dict.fromkeys(item.source for item in items))
    scopes = "; ".join(dict.fromkeys(item.scope for item in items))
    freshness = "; ".join(dict.fromkeys(item.freshness for item in items))
    return Answer(status, (
        f"{body}\n\nVista: {context.page}\nFiltros / periodo: {filters or 'Sin filtros'}"
        f"\nAlcance: {scopes or 'Solo el catalogo de esta vista'}"
        f"\nFuente / componente: {sources or context.page}"
        f"\nActualizacion: {freshness or context.freshness}"
        f"\nAcceso: {context.permissions}"
    ))


def _clarify(context: Context, items: tuple[Metric | Series, ...]) -> Answer:
    names = "; ".join(item.label for item in items)
    return _trace(context, f"Especifica la metrica y dimension: {names}.", "clarify")


def _periods(question: str, series: Series, context: Context) -> list[str]:
    if series.temporal == "month":
        explicit = re.findall(r"\b\d{4}-\d{2}\b", question)
        if explicit:
            return list(dict.fromkeys(explicit))
        if any(contains(question, word) for word in ("this month", "este mes")):
            year, month = (int(part) for part in context.current_month.split("-"))
            previous = f"{year - (month == 1):04d}-{12 if month == 1 else month - 1:02d}"
            return [previous, context.current_month] if any(
                contains(question, word) for word in ("last month", "mes anterior")
            ) else [context.current_month]
        if any(contains(question, word) for word in ("last month", "mes anterior")) and not any(
            contains(question, word) for word in ("ultimo mes disponible", "latest available month")
        ):
            year, month = (int(part) for part in context.current_month.split("-"))
            return [f"{year - (month == 1):04d}-{12 if month == 1 else month - 1:02d}"]
        if any(contains(question, word) for word in ("ultimo mes disponible", "latest available month")):
            labels = sorted(point.label for point in series.points)
            if not labels:
                return []
            year, month = (int(part) for part in labels[-1].split("-"))
            previous = f"{year - (month == 1):04d}-{12 if month == 1 else month - 1:02d}"
            return [previous, labels[-1]] if any(
                contains(question, word) for word in ("previous month", "mes anterior")
            ) else [labels[-1]]
    elif series.temporal == "year":
        return list(dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", question)))
    return []


def answer(question: str, context: Context) -> Answer:
    """Normalize, classify, map, execute and validate without model inference."""
    q = normalize(question)
    metrics = tuple(item for item in context.metrics if item.key in context.allowed)
    series = tuple(item for item in context.series if item.key in context.allowed)
    if not q or len(question) > 600 or re.search(r"[<>=]", question) or any(
        contains(q, word) for word in _BLOCKED
    ):
        return _trace(context, UNAVAILABLE, "unavailable")
    vocabulary = set(_GRAMMAR)
    for item in (*metrics, *series):
        vocabulary.update(normalize(" ".join(item.aliases)).split())
        if isinstance(item, Series):
            vocabulary.update(normalize(" ".join(item.dimension)).split())
            for point in item.points:
                vocabulary.update(normalize(point.label).split())
    unknown = [
        word for word in q.split()
        if word not in vocabulary and not re.fullmatch(r"\d+(?:-\d+)?|%", word)
    ]
    if unknown:
        return _trace(context, UNAVAILABLE, "unavailable")
    numeric_remainder = re.sub(r"\b\d{4}(?:-\d{2})?\b|\btop \d+\b", "", q)
    for item in (*metrics, *series):
        for alias in item.aliases:
            numeric_remainder = numeric_remainder.replace(normalize(alias), "")
        if isinstance(item, Series):
            for point in item.points:
                numeric_remainder = numeric_remainder.replace(normalize(point.label), "")
    if re.search(r"\d", numeric_remainder):
        return _trace(context, UNAVAILABLE, "unavailable")
    if any(contains(q, term) for term in (
        "information", "informacion", "available metrics", "metricas disponibles",
    )):
        names = [item.label for item in (*metrics, *series)]
        return _trace(
            context, "Resultados disponibles: " + ("; ".join(names) or UNAVAILABLE),
            "answered" if names else "unavailable", (*metrics, *series),
        )
    definitions = any(contains(q, term) for term in (
        "calculated", "calculation", "calculate", "calcula", "calculo",
        "significa", "meaning", "definition", "definicion",
    ))
    ranking = any(contains(q, term) for term in (
        "top", "highest", "lowest", "mayor", "menor", "ranking", "contribute", "contribuyen",
    ))
    trend = any(contains(q, term) for term in ("trend", "tendencia", "evolucion", "evolution"))
    compare = any(contains(q, term) for term in (
        "compare", "comparison", "comparar", "compara", "comparacion",
        "changed", "cambio", "cambios", "difference", "versus", "vs", "entre", "between",
    ))
    share = any(contains(q, term) for term in ("percentage", "percent", "porcentaje", "participacion"))
    dated = bool(re.search(r"\b\d{4}(?:-\d{2})?\b", q)) or any(
        contains(q, term) for term in ("this month", "este mes", "last month", "mes anterior")
    )
    dimensions = [item for item in series if _score(q, item.dimension)]
    label_series = [
        item for item in series if any(
            contains(q, point.label) and not re.fullmatch(r"\d+(?:-\d+)?", normalize(point.label))
            for point in item.points
        )
    ]
    analytical = ranking or trend or compare or dated or bool(dimensions) or bool(label_series)
    if _best(q, metrics) and not any((ranking, trend, compare, dated, share, bool(label_series))):
        analytical = False
    if not analytical or definitions:
        matches = _best(q, metrics)
        if not matches and _score(q, ("gasto", "monto", "spending", "expense", "amount")):
            return _trace(context, UNAVAILABLE, "unavailable")
        if len(matches) != 1:
            return _clarify(context, tuple(matches or metrics)) if metrics else _trace(
                context, UNAVAILABLE, "unavailable"
            )
        metric = matches[0]
        if share and metric.unit != "%":
            return _trace(context, UNAVAILABLE, "unavailable", (metric,))
        if any(contains(q, term) for term in ("count", "conteo", "cantidad", "number", "numero")) and metric.unit != "registros":
            return _trace(context, UNAVAILABLE, "unavailable", (metric,))
        if metric.value is None and not definitions:
            return _trace(context, UNAVAILABLE, "unavailable", (metric,))
        if definitions:
            body = f"{metric.label}: {metric.logic}"
        else:
            if metric.value is None:
                return _trace(context, UNAVAILABLE, "unavailable", (metric,))
            body = (
                f"{metric.label}: {format_value(metric.value, metric.unit)}."
                f"\nRegla: {metric.logic}"
            )
        return _trace(context, body, "answered", (metric,))
    for family in (
        ("categoria", "categorias", "category", "categories"),
        ("proveedor", "proveedores", "supplier", "suppliers"),
        ("etapa", "etapas", "stage", "stages"),
        ("tipo", "tipos", "type", "types"),
        ("cuenta", "cuentas", "account", "accounts"),
    ):
        if _score(q, family) and not any(
            set(normalize(alias) for alias in item.dimension).intersection(family)
            for item in series
        ):
            return _trace(context, UNAVAILABLE, "unavailable")
    candidates = dimensions or label_series or list(series)
    if share:
        candidates = [item for item in candidates if any(point.share is not None for point in item.points)]
    if trend or compare or dated:
        candidates = [item for item in candidates if item.temporal]
        if "mes" in q.split() or "month" in q.split() or re.search(r"\d{4}-\d{2}", q):
            candidates = [item for item in candidates if item.temporal == "month"]
        elif re.search(r"\b\d{4}\b", q) and not re.search(r"\d{4}-\d{2}", q):
            candidates = [item for item in candidates if item.temporal == "year"]
    scores = [(item, _score(q, item.aliases)) for item in candidates]
    maximum = max((score for _, score in scores), default=0)
    if maximum:
        candidates = [item for item, score in scores if score == maximum]
    if len(candidates) != 1:
        return _clarify(context, tuple(candidates)) if candidates else _trace(
            context, UNAVAILABLE, "unavailable"
        )
    selected = candidates[0]
    if _score(q, ("monto", "gasto", "amount", "expense", "spending")) and selected.unit == "registros":
        return _trace(context, UNAVAILABLE, "unavailable", (selected,))
    if any(contains(q, term) for term in ("count", "conteo", "cantidad", "number", "numero")) and selected.unit != "registros":
        return _trace(context, UNAVAILABLE, "unavailable", (selected,))
    points = selected.points
    if not points:
        return _trace(context, UNAVAILABLE, "unavailable", (selected,))
    if len({normalize(point.label) for point in points}) != len(points):
        return _trace(context, UNAVAILABLE, "unavailable", (selected,))
    if compare:
        periods = _periods(q, selected, context)
        lookup = {point.label: point.value for point in points}
        if len(periods) != 2:
            return _trace(
                context, "Especifica dos periodos: YYYY-MM para meses o YYYY para anos.",
                "clarify", (selected,),
            )
        if any(period not in lookup for period in periods):
            return _trace(context, UNAVAILABLE, "unavailable", (selected,))
        first, second = lookup[periods[0]], lookup[periods[1]]
        if first is None or second is None:
            return _trace(context, UNAVAILABLE, "unavailable", (selected,))
        delta = second - first
        percent = f"{delta / first * 100:,.2f}%" if first > 0 else "No disponible (base no positiva)"
        body = (
            f"{selected.label}: {periods[0]} = {format_value(first, selected.unit)}; "
            f"{periods[1]} = {format_value(second, selected.unit)}."
            f"\nDiferencia (segundo - primero): {format_value(delta, selected.unit)}."
            f"\nCambio relativo: {percent}. No se infiere causalidad."
        )
    elif trend:
        ordered = sorted(points, key=lambda point: point.label)
        body = f"{selected.label} (serie descriptiva, sin pronostico):\n" + "\n".join(
            f"{point.label}: {format_value(point.value, selected.unit) if point.value is not None else display_text(None)}"
            for point in ordered[:24]
        )
        if len(ordered) > 24:
            body += "\nSe muestran los primeros 24 periodos; consulta el grafico para el resto."
    elif ranking:
        if not selected.ranking:
            return _trace(context, UNAVAILABLE, "unavailable", (selected,))
        ascending = any(contains(q, term) for term in ("lowest", "menor"))
        size_match = re.search(r"\btop (\d+)\b", q)
        count = int(size_match[1]) if size_match else (
            5 if any(contains(q, term) for term in ("five", "cinco")) else (
                10 if any(contains(q, term) for term in ("ten", "diez")) else 1
            )
        )
        if not 1 <= count <= 50:
            return _trace(context, UNAVAILABLE, "unavailable", (selected,))
        ranking_points = tuple(point for point in points if point.value is not None)
        ranking_unit = selected.unit
        if share:
            if any(point.share is None for point in points):
                return _trace(context, UNAVAILABLE, "unavailable", (selected,))
            ranking_points = tuple(Point(point.label, point.share) for point in points)
            ranking_unit = "%"
        if not ranking_points:
            return _trace(context, UNAVAILABLE, "unavailable", (selected,))
        ranked = sorted(
            ranking_points, key=lambda point: (
                point.value if ascending else -point.value, normalize(point.label)
            ) if point.value is not None else (math.inf, normalize(point.label)),
        )
        body = f"{selected.label} (top {min(count, len(ranked))}):\n" + "\n".join(
            f"{point.label}: {format_value(point.value, ranking_unit)}"
            for point in ranked[:count] if point.value is not None
        )
        body += "\nEmpates ordenados por etiqueta; no implica una diferencia de valor."
        missing = len(points) - len(ranking_points)
        if missing:
            body += (
                f"\nSe excluyeron {missing} etiquetas sin valor disponible. "
                "Este ranking solo compara valores disponibles, no el universo completo."
            )
    else:
        labels = [point for point in points if contains(q, point.label)]
        if dated:
            requested = _periods(q, selected, context)
            labels = [point for point in points if point.label in requested]
            if len(requested) != 1:
                return _trace(context, "Especifica un periodo YYYY-MM o YYYY.", "clarify", (selected,))
        if len(labels) != 1:
            return _trace(
                context, "Especifica una etiqueta exacta del grafico o un periodo disponible.",
                "clarify", (selected,),
            )
        point = labels[0]
        if share:
            if point.share is None:
                return _trace(context, UNAVAILABLE, "unavailable", (selected,))
            body = f"{selected.label} - {point.label}: {format_value(point.share, '%')}."
        else:
            if point.value is None:
                return _trace(context, UNAVAILABLE, "unavailable", (selected,))
            body = f"{selected.label} - {point.label}: {format_value(point.value, selected.unit)}."
    return _trace(context, body, "answered", (selected,))
