"""Published CGR account relationships; parent amounts are never reaggregated."""

from dataclasses import dataclass

import pandas as pd

from display_values import normalize_number
from normalize_cgr_budget_detail import account_level


@dataclass
class Hierarchy:
    rows: pd.DataFrame
    parents: dict[str, str | None]
    children: dict[str, list[str]]

    def path(self, code: str) -> list[str]:
        path = [code]
        while self.parents[path[0]] is not None:
            parent = self.parents[path[0]]
            if parent is not None:
                path.insert(0, parent)
        return path

    def visible_roots(self, codes: list[str]) -> list[str]:
        visible = set(codes)
        return sorted(code for code in visible if not visible.intersection(self.path(code)[:-1]))


def build_hierarchy(rows: pd.DataFrame) -> Hierarchy:
    required = {"institution_id", "fiscal_year", "flow", "account_code", "account_level"}
    if not required.issubset(rows.columns):
        raise ValueError("Incomplete CGR hierarchy schema")
    if rows.duplicated("account_code").any():
        raise ValueError("Duplicate CGR accounts in hierarchy scope")
    if any(rows[column].nunique(dropna=False) > 1 for column in ("institution_id", "fiscal_year", "flow")):
        raise ValueError("CGR hierarchy must contain one institution, year and flow")
    indexed = rows.set_index("account_code", drop=False)
    parents: dict[str, str | None] = {}
    children: dict[str, list[str]] = {code: [] for code in indexed.index}
    for code, row in indexed.iterrows():
        if not isinstance(code, str) or not code or any(not part.isascii() or not part.isdigit() for part in code.split(".")):
            raise ValueError("Invalid CGR account identifier")
        flow = row["flow"]
        parts = code.split(".")
        if flow not in ("EGRESO", "INGRESO") or (flow == "EGRESO" and len(parts) != 3):
            raise ValueError("Invalid CGR classifier")
        level = account_level(flow, code)
        if level != row["account_level"]:
            raise ValueError("CGR account level does not match classifier")
        parent = None
        for depth in range(level - 1, 0, -1):
            candidate = ".".join(parts[:depth] + ["0" * len(part) for part in parts[depth:]])
            if candidate in indexed.index:
                parent = candidate
                break
        parents[code] = parent
        if parent is not None:
            children[parent].append(code)
    for values in children.values():
        values.sort()
    return Hierarchy(indexed, parents, children)


@dataclass(frozen=True)
class YearChange:
    amount: float | None = None
    percentage: float | None = None
    message: str = ""


def year_over_year(history: pd.DataFrame, year: int) -> YearChange:
    if history.duplicated("fiscal_year").any():
        raise ValueError("Duplicate CGR account years")
    if any(history[column].nunique(dropna=False) > 1 for column in ("institution_id", "flow", "account_code")):
        raise ValueError("CGR comparison must use the same institution, flow and account")
    current = history[history["fiscal_year"].eq(year)]
    previous = history[history["fiscal_year"].eq(year - 1)]
    if current.empty or previous.empty:
        return YearChange(message="No disponible: falta el año anterior en los años seleccionados.")
    now = normalize_number(current.iloc[0]["executed_million_crc"], field="ejecutado CGR actual")
    before = normalize_number(previous.iloc[0]["executed_million_crc"], field="ejecutado CGR anterior")
    if now is None or before is None:
        return YearChange(message="No disponible en la fuente: falta un monto ejecutado.")
    amount = float(now - before)
    if before == 0:
        return YearChange(amount=amount, message="Porcentaje no aplica: el ejecutado anterior es cero.")
    return YearChange(amount, float(amount / abs(before) * 100))
