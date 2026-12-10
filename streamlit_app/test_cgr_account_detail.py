"""CGR breakdown preserves published values and accessible expansion state."""

from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from .cgr_account_detail import build_hierarchy, year_over_year
from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard


DATA = Path(APP).parent / "data"
ROOT = "cgr_account_expand_3014042058_EGRESO_0.00.00"


def account_rows(codes, levels, flow="EGRESO"):
    return pd.DataFrame({
        "institution_id": ["3014042058"] * len(codes),
        "fiscal_year": [2026] * len(codes), "flow": [flow] * len(codes),
        "account_code": codes, "account_level": levels,
        "budgeted_million_crc": [100] * len(codes),
    })


class AccountHierarchyTests(unittest.TestCase):
    def test_expense_zero_root_and_direct_children(self):
        frame = account_rows(["0.00.00", "0.01.00", "0.01.01", "1.00.00"], [1, 2, 3, 1])
        original = frame.copy(deep=True)
        tree = build_hierarchy(frame)
        self.assertEqual(tree.path("0.01.01"), ["0.00.00", "0.01.00", "0.01.01"])
        self.assertEqual(tree.children["0.00.00"], ["0.01.00"])
        self.assertEqual(tree.visible_roots(frame.account_code.tolist()), ["0.00.00", "1.00.00"])
        self.assertEqual(tree.rows.loc["0.00.00", "budgeted_million_crc"], 100)
        pd.testing.assert_frame_equal(frame, original)

    def test_income_preserves_segment_widths_and_multiple_levels(self):
        codes = ["1.0.0.0.00.00.0.0.000", "1.1.0.0.00.00.0.0.000",
                 "1.1.3.2.01.00.0.0.000", "1.1.3.2.01.05.0.0.000"]
        tree = build_hierarchy(account_rows(codes, [1, 2, 5, 6], "INGRESO"))
        self.assertEqual(tree.path(codes[-1]), codes)
        self.assertEqual(tree.visible_roots([codes[-1]]), [codes[-1]])

    def test_missing_parent_is_not_invented(self):
        tree = build_hierarchy(account_rows(["0.01.01"], [3]))
        self.assertEqual(tree.path("0.01.01"), ["0.01.01"])
        self.assertEqual(tree.children["0.01.01"], [])

    def test_invalid_duplicate_and_mixed_scope_raise(self):
        for frame in [
            account_rows(["0.00.00"] * 2, [1, 1]),
            account_rows(["nan"], [1]),
            account_rows(["0.01.01"], [1]),
            account_rows(["0.00.00", "1.00.00"], [1, 1]).assign(fiscal_year=[2025, 2026]),
        ]:
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                build_hierarchy(frame)

    def test_all_published_scopes_have_unique_hierarchy_nodes(self):
        data = pd.read_parquet(DATA / "cgr_budget_execution_detail_2020_2026.parquet")
        scopes = 0
        for _, rows in data.groupby(["institution_id", "fiscal_year", "flow"]):
            tree = build_hierarchy(rows)
            self.assertEqual(len(tree.parents), len(rows))
            self.assertEqual(sum(map(len, tree.children.values())) + sum(p is None for p in tree.parents.values()), len(rows))
            scopes += 1
        self.assertEqual(scopes, 126)


class AccountComparisonTests(unittest.TestCase):
    def history(self, values):
        return pd.DataFrame({
            "institution_id": ["3014042058"] * len(values), "flow": ["EGRESO"] * len(values),
            "account_code": ["0.00.00"] * len(values), "fiscal_year": [2025, 2026][:len(values)],
            "executed_million_crc": values,
        })

    def test_same_account_consecutive_years(self):
        result = year_over_year(self.history([100, 125]), 2026)
        self.assertEqual((result.amount, result.percentage), (25, 25))

    def test_zero_is_valid_but_zero_denominator_has_no_percentage(self):
        result = year_over_year(self.history([100, 0]), 2026)
        self.assertEqual((result.amount, result.percentage), (-100, -100))
        result = year_over_year(self.history([0, 0]), 2026)
        self.assertEqual(result.amount, 0)
        self.assertIsNone(result.percentage)
        self.assertIn("no aplica", result.message)

    def test_missing_year_or_amount_is_not_zero_or_nonconsecutive_comparison(self):
        for history in [self.history([100]), self.history([None, 125]),
                        self.history([100, 125]).assign(fiscal_year=[2024, 2026])]:
            result = year_over_year(history, 2026)
            self.assertIsNone(result.amount)
            self.assertTrue(result.message)

    def test_mixed_accounts_and_duplicate_years_raise(self):
        for history in [self.history([100, 125]).assign(account_code=["0.00.00", "1.00.00"]),
                        self.history([100, 125]).assign(fiscal_year=[2026, 2026])]:
            with self.assertRaises(ValueError):
                year_over_year(history, 2026)


class AccountBreakdownAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(APP.parent))
        cls.app = AppTest.from_file(str(APP), default_timeout=120).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def run_clean(self, selections=None, events=None):
        run_dashboard(self.app, selections, events)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])

    def use_detail(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": "Municipalidad de San José (3014042058)", "years": [2025, 2026],
            "categories": [], "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state["cgr_flow_3014042058"] = "EGRESO"
        self.app.session_state["cgr_account_search_3014042058"] = ""
        self.app.session_state["cgr_account_level_3014042058"] = "Todos"
        self.run_clean({"dashboard_active_page": nav.PAGE_BUDGET,
                        "dashboard_cgr_page_3014042058": "📋 Detalle por cuenta"})
        self.app.selectbox(key="cgr_detail_year_3014042058").set_value(2026)
        self.run_clean()

    def test_top_access_reopens_the_same_detail_and_preserves_filters(self):
        self.use_detail()
        self.app.selectbox(key="cgr_detail_year_3014042058").set_value(2025)
        self.app.text_input(key="cgr_account_search_3014042058").set_value("Sueldos")
        self.app.selectbox(key="cgr_account_level_3014042058").set_value(3)
        self.run_clean()
        keys = ("dashboard_institution", "dashboard_years", "dashboard_types",
                "dashboard_categories", "dashboard_include_unknown",
                "cgr_detail_year_3014042058", "cgr_flow_3014042058",
                "cgr_account_search_3014042058", "cgr_account_level_3014042058")
        before = {key: self.app.session_state[key] for key in keys}
        self.run_clean({"dashboard_cgr_page_3014042058": "📈 Evolución anual"})
        self.app.button(key="cgr_detail_shortcut_3014042058").click()
        self.run_clean()
        self.assertEqual(self.app.session_state["dashboard_cgr_page_3014042058"], "📋 Detalle por cuenta")
        self.assertEqual({key: self.app.session_state[key] for key in keys}, before)
        self.assertEqual(self.app.session_state["_obs_analysis_bar"].years, (2025,))

    def test_a_expansion_preserves_source_amounts_and_can_collapse(self):
        self.use_detail()
        published = pd.read_parquet(DATA / "cgr_budget_execution_detail_2020_2026.parquet")
        root = published[
            published.institution_id.eq("3014042058") & published.fiscal_year.eq(2026)
            & published.flow.eq("EGRESO") & published.account_code.eq("0.00.00")
        ].iloc[0]
        budget_text = f"₡{root.budgeted_million_crc:,.2f} M"
        self.assertTrue(any("Ver desglose" in item.label for item in self.app.expander))
        self.assertTrue(any(budget_text in item.label for item in self.app.expander))
        self.run_clean(events={ROOT: True})
        html = " ".join(item.value for item in self.app.markdown)
        self.assertIn(budget_text, html)
        self.assertIn(f"₡{root.executed_million_crc:,.2f} M", html)
        self.assertIn(f"₡{root.balance_million_crc:,.2f} M", html)
        self.assertIn(f"{root.execution_percentage:.2f} %", html)
        figures = [json.loads(chart.proto.spec) for chart in self.app.get("plotly_chart")]
        figure = next(item for item in figures if "0.00.00" in item["layout"]["title"]["text"])
        self.assertEqual(figure["layout"]["xaxis"]["nticks"], 3)
        self.assertEqual(figure["layout"]["xaxis"]["tickangle"], 0)
        self.assertTrue(any("Variación interanual" in item.value for item in self.app.caption))
        self.assertTrue(any("Actualización:" in item.value and "2026" in item.value for item in self.app.caption))
        child = ROOT.replace("0.00.00", "0.01.00")
        self.run_clean(events={child: True})
        self.assertTrue(any("Jerarquía de la cuenta" in item.proto.body and "0.01.00" in item.proto.body
                            for item in self.app.get("html")))
        self.run_clean(events={ROOT: False})
        self.assertFalse(self.app.session_state[ROOT])
        self.assertNotIn(budget_text, " ".join(item.value for item in self.app.markdown))

    def test_b_navigation_and_search_preserve_expansion_and_global_filters(self):
        self.use_detail()
        self.run_clean(events={ROOT: True})
        self.app.button(key="nav_awards").click()
        self.run_clean()
        self.app.button(key="nav_budget").click()
        self.run_clean()
        self.assertTrue(self.app.session_state[ROOT])
        self.assertEqual(self.app.session_state["dashboard_years"], [2025, 2026])
        self.app.selectbox(key="cgr_detail_year_3014042058").set_value(2025)
        self.run_clean()
        self.assertTrue(self.app.session_state[ROOT])
        self.assertEqual(self.app.session_state["_obs_analysis_bar"].years, (2025,))
        data = pd.read_parquet(DATA / "cgr_budget_execution_detail_2020_2026.parquet")
        previous = data[
            data.institution_id.eq("3014042058") & data.fiscal_year.eq(2025)
            & data.flow.eq("EGRESO") & data.account_code.eq("0.00.00")
        ].iloc[0]
        self.assertIn(f"₡{previous.budgeted_million_crc:,.2f} M", " ".join(item.value for item in self.app.markdown))
        self.app.radio(key="cgr_flow_3014042058").set_value("INGRESO")
        self.run_clean()
        self.assertTrue(self.app.session_state[ROOT])
        self.assertFalse(any("0.00.00 ·" in item.label for item in self.app.expander))
        self.app.radio(key="cgr_flow_3014042058").set_value("EGRESO")
        self.app.selectbox(key="cgr_detail_year_3014042058").set_value(2026)
        self.run_clean()
        self.assertTrue(self.app.session_state[ROOT])
        self.app.text_input(key="cgr_account_search_3014042058").set_value("Sueldos para cargos fijos")
        self.run_clean()
        self.assertEqual(len([item for item in self.app.expander if "Ver resultados" in item.label]), 1)
        self.app.text_input(key="cgr_account_search_3014042058").set_value("")
        self.run_clean()
        self.assertTrue(self.app.session_state[ROOT])

    def test_c_error_inside_expanded_account_and_leaf_empty_state(self):
        self.use_detail()
        with patch("cgr_budget_view.year_over_year", side_effect=ValueError("test invalid account")):
            self.run_clean(events={ROOT: True})
        self.assertTrue(any("No se pudo consultar la información" in item.value for item in self.app.error))
        self.run_clean()
        self.assertFalse(self.app.error)
        self.app.text_input(key="cgr_account_search_3014042058").set_value("0.01.01")
        self.run_clean()
        self.run_clean(events={ROOT.replace("0.00.00", "0.01.01"): True})
        self.assertTrue(any("La fuente no publica subcuentas" in item.value for item in self.app.info))


if __name__ == "__main__":
    unittest.main()
