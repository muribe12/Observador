"""Rules that flag an adjudication as statistically unusual, with the values behind each flag.

The conditions and the legacy reason texts are exactly the ones the dashboard used before this
module existed (see ``streamlit_app.py`` history); the only addition is that every triggered
rule now also reports what was observed and what it was compared with, so the interface can
explain it. Nothing here proves an irregularity: these are statistical rules defined by the
platform, and the repository documents no legal basis for them.
"""

from dataclasses import dataclass

import pandas as pd

from dashboard_presentation import fmt_crc
from display_values import display_text, format_number, normalize_numeric_series
from data_availability import DataAvailability, MESSAGES

ALERT_NOTE = (
    "Alerta estadística: es una señal para revisar el contexto, no una confirmación de "
    "irregularidad, ilegalidad ni responsabilidad."
)
NORMATIVE_BASIS = (
    MESSAGES[DataAvailability.NOT_AVAILABLE_AT_SOURCE] + ". Es una regla estadística definida por la plataforma; el repositorio no "
    "documenta una norma que la respalde."
)
ATTENTION_LEVEL = (
    "No definido para cada registro: el modelo solo calcula un nivel de atención para el "
    "porcentaje total de anomalías, no para cada contratación."
)
DATA_SOURCE = (
    "SICOP (montos y fechas del procedimiento), procesados por la plataforma. "
    "Si falta el nombre del proveedor, se consulta por cédula el registro de proveedores; "
    "ese nombre de referencia no certifica el nombre histórico en la fecha del acto."
)
STD_EXPLANATION = "la desviación típica es una medida de cuánto suelen variar los valores"


@dataclass(frozen=True)
class Signal:
    code: str
    kind: str  # "monto" | "plazo"
    title: str
    factor: str
    observed: str
    reference: str
    rule: str
    legacy_reason: str
    validation_note: str | None = None


def _days(value) -> str:
    return format_number(value, ".0f", suffix=" días", field="duración")


def amount_signals(
    amount, procedure_type, type_mean, type_std, threshold_high, global_mean, global_std,
) -> list[Signal]:
    """Same three conditions as the original amount-anomaly loop."""
    procedure_type = display_text(procedure_type, field="tipo procedimiento")
    signals = []
    if amount > threshold_high:
        signals.append(Signal(
            "monto_global_alto", "monto", "Monto muy alto frente al promedio general",
            "Monto adjudicado", fmt_crc(amount),
            f"mayor que {fmt_crc(threshold_high)} (promedio {fmt_crc(global_mean)} + 2 × desviación típica "
            f"{fmt_crc(global_std)})",
            f"Se señala cuando el monto supera el promedio de todas las adjudicaciones con monto "
            f"por más de dos veces la desviación típica ({STD_EXPLANATION}).",
            f"Monto excede 2σ global (>{fmt_crc(threshold_high)})",
        ))
    if type_std > 0 and amount > type_mean + 2 * type_std:
        signals.append(Signal(
            "monto_tipo_alto", "monto", "Monto muy alto para su tipo de procedimiento",
            "Monto adjudicado", fmt_crc(amount),
            f"mayor que {fmt_crc(type_mean + 2 * type_std)} (promedio de «{procedure_type}» "
            f"{fmt_crc(type_mean)} + 2 × desviación típica {fmt_crc(type_std)})",
            f"Se señala cuando el monto supera el promedio de su tipo de procedimiento por más de "
            f"dos veces la desviación típica ({STD_EXPLANATION}).",
            f"Monto excede 2σ para {procedure_type}",
        ))
    if type_std > 0 and amount < type_mean - 1.5 * type_std and amount > 0:
        signals.append(Signal(
            "monto_tipo_bajo", "monto", "Monto muy bajo para su tipo de procedimiento",
            "Monto adjudicado", fmt_crc(amount),
            f"menor que {fmt_crc(type_mean - 1.5 * type_std)} (promedio de «{procedure_type}» "
            f"{fmt_crc(type_mean)} − 1,5 × desviación típica {fmt_crc(type_std)})",
            f"Se señala cuando el monto queda por debajo del promedio de su tipo de procedimiento "
            f"por más de una vez y media la desviación típica ({STD_EXPLANATION}).",
            "Monto inusualmente bajo para su tipo",
        ))
    return signals


def duration_signals(
    days, procedure_type, type_mean, type_std, amount, global_mean, global_std, offers_window,
) -> list[Signal]:
    """Same five conditions as the original duration-anomaly loop."""
    procedure_type = display_text(procedure_type, field="tipo procedimiento")
    signals = []
    limit = global_mean + 2 * global_std
    if days > limit:
        signals.append(Signal(
            "plazo_global_largo", "plazo", "Duración muy larga frente al promedio general",
            "Duración del proceso", _days(days),
            f"mayor que {_days(limit)} (promedio {_days(global_mean)} + 2 × desviación típica "
            f"{_days(global_std)})",
            f"Se señala cuando la duración supera el promedio de todos los procesos por más de dos "
            f"veces la desviación típica ({STD_EXPLANATION}).",
            f"Plazo excede 2σ global (>{limit:.0f} días)",
        ))
    if type_std > 0 and days > type_mean + 2 * type_std:
        signals.append(Signal(
            "plazo_tipo_largo", "plazo", "Duración muy larga para su tipo de procedimiento",
            "Duración del proceso", _days(days),
            f"mayor que {_days(type_mean + 2 * type_std)} (promedio de «{procedure_type}» "
            f"{_days(type_mean)} + 2 × desviación típica {_days(type_std)})",
            f"Se señala cuando la duración supera el promedio de su tipo por más de dos veces la "
            f"desviación típica ({STD_EXPLANATION}).",
            f"Plazo excede 2σ para {procedure_type}",
        ))
    if type_std > 0 and days < type_mean - 1.5 * type_std and days > 0:
        signals.append(Signal(
            "plazo_tipo_corto", "plazo", "Duración muy corta para su tipo de procedimiento",
            "Duración del proceso", _days(days),
            f"menor que {_days(type_mean - 1.5 * type_std)} (promedio de «{procedure_type}» "
            f"{_days(type_mean)} − 1,5 × desviación típica {_days(type_std)})",
            f"Se señala cuando la duración queda por debajo del promedio de su tipo por más de una "
            f"vez y media la desviación típica ({STD_EXPLANATION}).",
            "Plazo inusualmente corto para su tipo",
        ))
    if days <= 3 and amount > global_mean:
        signals.append(Signal(
            "adjudicacion_rapida", "plazo", "Adjudicación en 3 días o menos con monto alto",
            "Duración del proceso y monto", f"{days:.0f} días y monto {fmt_crc(amount)}",
            f"3 días o menos y monto mayor que {global_mean:.0f}",
            "Se señala cuando el proceso se adjudicó en 3 días o menos y el monto supera la "
            "referencia indicada.",
            f"Adjudicado en {days:.0f} días con monto alto",
            validation_note=(
                "Pendiente de validación funcional: la regla compara el monto con el promedio de "
                "duración en días, por lo que la referencia mostrada es ese promedio (no un monto)."
            ),
        ))
    if pd.notna(offers_window) and offers_window > 0 and days > 0 and offers_window / days > 0.9:
        signals.append(Signal(
            "ventana_casi_total", "plazo", "Plazo publicación–cierre casi igual al plazo total",
            "Plazo publicación–cierre frente a la duración", f"{offers_window:.0f} de {days:.0f} días "
            f"({offers_window / days * 100:.0f} %)",
            "más del 90 % del plazo total",
            "Se señala cuando el plazo publicación–cierre ocupa más del 90 % de la duración del proceso, "
            "es decir, la adjudicación ocurrió casi inmediatamente después del cierre.",
            "Ventana de ofertas ≈ plazo total (adjudicación casi inmediata)",
        ))
    return signals


@dataclass(frozen=True)
class Context:
    """Reference statistics every row is compared with, plus the rows themselves."""
    frame: pd.DataFrame
    mean: float
    std: float
    threshold: float


def amount_context(proc_summary: pd.DataFrame, amount_col: str) -> Context | None:
    """Positive amounts with their global and per-type statistics; None below 10 rows."""
    amounts = normalize_numeric_series(proc_summary[amount_col], field=amount_col)
    frame = proc_summary.assign(**{amount_col: amounts})[amounts > 0].copy()
    if len(frame) < 10:
        return None
    mean = frame[amount_col].mean()
    std = frame[amount_col].std()
    type_stats = frame.groupby("tipo procedimiento")[amount_col].agg(["mean", "std"]).reset_index()
    type_stats.columns = ["tipo procedimiento", "type_mean", "type_std"]
    frame = frame.merge(type_stats, on="tipo procedimiento", how="left")
    frame["type_std"] = frame["type_std"].fillna(0)
    return Context(frame, mean, std, mean + 2 * std)


def duration_context(proc_summary: pd.DataFrame) -> Context | None:
    """Known positive durations with their global and per-type statistics; None below 10 rows."""
    durations = normalize_numeric_series(proc_summary["plazo_proceso_dias"], field="plazo_proceso_dias")
    frame = proc_summary.assign(plazo_proceso_dias=durations)[durations > 0].copy()
    if len(frame) < 10:
        return None
    type_stats = (
        frame.groupby("tipo procedimiento")["plazo_proceso_dias"]
        .agg(["mean", "std", "median"]).reset_index()
    )
    type_stats.columns = ["tipo procedimiento", "plazo_mean", "plazo_std", "plazo_median"]
    frame = frame.merge(type_stats, on="tipo procedimiento", how="left")
    frame["plazo_std"] = frame["plazo_std"].fillna(0)
    mean = frame["plazo_proceso_dias"].mean()
    std = frame["plazo_proceso_dias"].std()
    return Context(frame, mean, std, mean + 2 * std)


def flag_amounts(context: Context, amount_col: str) -> list[list[Signal]]:
    return [
        amount_signals(
            row[amount_col], row["tipo procedimiento"], row["type_mean"], row["type_std"],
            context.threshold, context.mean, context.std,
        )
        for _, row in context.frame.iterrows()
    ]


def flag_durations(context: Context) -> list[list[Signal]]:
    return [
        duration_signals(
            row["plazo_proceso_dias"], row["tipo procedimiento"], row["plazo_mean"], row["plazo_std"],
            row["monto_total_crc"], context.mean, context.std, row.get("ventana_ofertas_dias"),
        )
        for _, row in context.frame.iterrows()
    ]


def signals_for_procedure(proc_summary: pd.DataFrame, number: str) -> dict:
    """Signals for one procedure, using the same contexts as the anomaly tables."""
    result = {"in_scope": False, "monto": None, "plazo": None}
    scope = proc_summary[proc_summary["número de procedimiento"].astype(str) == str(number)]
    result["in_scope"] = not scope.empty
    if scope.empty:
        return result
    for kind, context, flagger in (
        ("monto", amount_context(proc_summary, "monto_total_crc"), None),
        ("plazo", duration_context(proc_summary), None),
    ):
        if context is None:
            continue
        flags = (
            flag_amounts(context, "monto_total_crc") if kind == "monto" else flag_durations(context)
        )
        match = context.frame["número de procedimiento"].astype(str) == str(number)
        if match.any():
            index = list(match).index(True)
            result[kind] = {"signals": flags[index], "context": context}
    return result


def legacy_text(signals: list[Signal]) -> str:
    """The exact reason string the tables showed before (empty when nothing triggered)."""
    return " | ".join(signal.legacy_reason for signal in signals)


def headline(signals: list[Signal]) -> str:
    """Short, neutral summary for the 'Anomalía detectada' column."""
    if not signals:
        return ""
    first = signals[0].title
    return first if len(signals) == 1 else f"{first} (+{len(signals) - 1} más)"
