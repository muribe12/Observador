"""Counts and complete pages must identify the same final-award relationships."""

from pathlib import Path
from io import BytesIO
import sys
import unittest
from unittest.mock import patch

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).parent
sys.path.append(str(APP_DIR))
from . import provider_history as history
from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard
from streamlit.testing.v1 import AppTest

PROC, ID, NAME = history.PROC, history.ID, history.NAME
A, B = "3101000001", "3101000002"
INSTITUTION = "3014042058"
INSTITUTION_LABEL = "Municipalidad de San José (3014042058)"
KNOWN_PROVIDER = "3101047695"


def sources():
    procedures = pd.DataFrame({
        PROC: ["P1", "P2", "P3", "P4", "P5"],
        "fecha_adj": pd.to_datetime(["2024-01-02", "2024-05-04", "2025-03-01", "2025-06-02", None]),
        "tipo procedimiento": ["LD", "LD", "LE", "LE", "LD"],
        "categoría": ["Equipo", "Equipo", "Servicios", "Equipo", "Equipo"],
        "etapa": ["Completo", "Adjudicado sin Contrato", "Contrato sin Orden de Pedido",
                  "Completo", "Adjudicado sin Contrato"],
    })
    links = pd.DataFrame({
        PROC: ["P1", "P1", "P1", "P2", "P3", "P3", "P4", "P5"],
        ID: [A, A, B, A, A, A, A, A],
        NAME: ["Nombre anterior", "Nombre alternativo", "Nombre anterior", "Nombre A",
               "Nombre A", "Nombre A", "Nombre A", "Nombre A"],
        "fuente relación": ["adjudicatarios"] * 6 + ["contratos / registro proveedores", "adjudicatarios"],
        "línea": [1, 2, 1, 1, 1, 2, 1, 1],
    })
    return links, procedures


class AwardHistoryTests(unittest.TestCase):
    def awards(self):
        return history.build_awards(*sources(), INSTITUTION)

    def test_supplier_without_awards_returns_zero_and_empty_list(self):
        out = history.for_provider(self.awards(), "3101999999")
        page = history.paginate(out)
        self.assertEqual((page.total, len(page.rows), page.first, page.last), (0, 0, 0, 0))

    def test_one_supplier_one_award_and_shared_procedure(self):
        out = history.for_provider(self.awards(), B)
        self.assertEqual(out[PROC].tolist(), ["P1"])
        self.assertEqual(len(history.for_provider(self.awards(), A)), 4)

    def test_multiple_awards_in_one_year(self):
        out = history.filter_rows(history.for_provider(self.awards(), A), years=[2024], include_unknown=False)
        self.assertEqual(set(out[PROC]), {"P1", "P2"})

    def test_multiple_year_selection_is_a_union_not_intersection(self):
        out = history.filter_rows(history.for_provider(self.awards(), A), years=[2024, 2025], include_unknown=False)
        self.assertEqual(set(out[PROC]), {"P1", "P2", "P3"})
        self.assertEqual(len(out), 3)

    def test_empty_year_selection_means_all_years(self):
        self.assertEqual(len(history.filter_rows(self.awards(), years=[])), 5)

    def test_duplicate_lines_and_name_variants_do_not_inflate_awards(self):
        out = self.awards()
        self.assertFalse(out.duplicated(history.AWARD_KEY).any())
        self.assertEqual(len(out[out[PROC].eq("P1")]), 2)

    def test_contract_only_relationship_is_not_a_published_award(self):
        self.assertNotIn("P4", self.awards()[PROC].tolist())

    def test_award_without_contract_is_not_excluded_by_status(self):
        out = history.filter_rows(self.awards(), years=[2024], include_unknown=False)
        self.assertIn("P2", out[PROC].tolist())
        self.assertEqual(len(history.filter_rows(out, stages=["Completo"])), 2)

    def test_unknown_dates_follow_the_explicit_filter(self):
        allowed = history.filter_rows(self.awards(), years=[2024])
        excluded = history.filter_rows(self.awards(), years=[2024], include_unknown=False)
        self.assertIn("P5", allowed[PROC].tolist())
        self.assertNotIn("P5", excluded[PROC].tolist())

    def test_categories_types_and_years_apply_to_one_universe(self):
        out = history.filter_rows(
            self.awards(), years=[2024, 2025], categories=["Servicios"], types=["LE"],
            include_unknown=False,
        )
        self.assertEqual(out[PROC].tolist(), ["P3"])

    def test_formatted_id_matches_without_using_supplier_name(self):
        out = history.for_provider(self.awards(), "3-101-000001")
        self.assertEqual(set(out[ID]), {A})
        self.assertEqual(len(history.for_provider(self.awards(), B)), 1)

    def test_institution_filter_prevents_cross_institution_records(self):
        links, procedures = sources()
        foreign = links.copy()
        links[history.INSTITUTION] = INSTITUTION
        foreign[history.INSTITUTION] = "3014042053"
        foreign[ID] = "3101000003"
        procedures[history.INSTITUTION] = INSTITUTION
        foreign_context = procedures.copy()
        foreign_context[history.INSTITUTION] = "3014042053"
        foreign_context["fecha_adj"] += pd.Timedelta(days=1)
        out = history.build_awards(
            pd.concat([links, foreign]), pd.concat([procedures, foreign_context]), INSTITUTION,
        )
        self.assertEqual(set(out[history.INSTITUTION]), {INSTITUTION})
        self.assertEqual(len(out), 5)

    def test_contradictory_procedure_context_is_an_explicit_error(self):
        links, procedures = sources()
        duplicate = procedures.iloc[[0]].copy()
        duplicate["fecha_adj"] = pd.Timestamp("2026-01-01")
        with self.assertRaises(ValueError):
            history.build_awards(links, pd.concat([procedures, duplicate]), INSTITUTION)

    def test_missing_schema_and_institution_are_explicit_errors(self):
        links, procedures = sources()
        with self.assertRaises(ValueError):
            history.build_awards(links.drop(columns=ID), procedures, INSTITUTION)
        with self.assertRaises(ValueError):
            history.build_awards(links, procedures, None)

    def test_every_page_reconstructs_the_full_result_exactly(self):
        rows = pd.DataFrame({PROC: [f"P{i:03}" for i in range(137)]})
        pages = [history.paginate(rows, number, 25) for number in range(1, 7)]
        pd.testing.assert_frame_equal(pd.concat([page.rows for page in pages]), rows)
        self.assertEqual({page.total for page in pages}, {137})
        self.assertEqual((pages[-1].first, pages[-1].last, len(pages[-1].rows)), (126, 137, 12))

    def test_page_bounds_do_not_limit_the_total(self):
        page = history.paginate(self.awards(), 999, 2)
        self.assertEqual((page.number, page.pages, page.total, len(page.rows)), (3, 3, 5, 1))
        for number, size in [(0, 25), (1, 0), (True, 25)]:
            with self.assertRaises(ValueError):
                history.paginate(self.awards(), number, size)

    def test_related_procedure_query_has_no_ten_result_cap(self):
        from drill_through import find_related_procedures
        frame = pd.DataFrame({
            PROC: [f"P{i:03}" for i in range(32)], "cedulas_prov": [A] * 32,
        })
        self.assertEqual(len(find_related_procedures("P000", frame)), 31)

    def test_search_is_literal_and_keeps_the_counted_input_unchanged(self):
        awards = self.awards()
        original = awards.copy(deep=True)
        out = history.view_rows(awards, "p1")
        self.assertEqual(set(out[PROC]), {"P1"})
        self.assertEqual(len(out), 2)
        self.assertTrue(history.view_rows(awards, ".*").empty)
        pd.testing.assert_frame_equal(awards, original)

    def test_sorting_precedes_pagination_and_has_stable_ties(self):
        awards = self.awards()
        ordered = history.view_rows(awards, sort_by="Procedimiento", descending=False)
        self.assertEqual(ordered[PROC].tolist(), sorted(awards[PROC]))
        pages = [history.paginate(ordered, number, 2).rows for number in range(1, 4)]
        pd.testing.assert_frame_equal(pd.concat(pages), ordered)
        self.assertEqual(ordered.loc[ordered[PROC].eq("P1"), ID].tolist(), [A, B])
        with self.assertRaises(ValueError):
            history.view_rows(awards, sort_by="unavailable")

    def test_description_is_taken_from_the_matching_procedure(self):
        links, procedures = sources()
        procedures["descripción"] = ["Equipo", "Repuestos", "Servicios", "Obra", "Otra"]
        out = history.build_awards(links, procedures, INSTITUTION)
        self.assertEqual(set(out.loc[out[PROC].eq("P1"), "descripción"]), {"Equipo"})

    def test_accessible_table_labels_columns_and_escapes_source_text(self):
        awards = self.awards()
        awards["descripción"] = '<img src="x" onerror="alert(1)">'
        awards["monto_crc"] = 0
        markup = history.accessible_table(history.paginate(awards))
        self.assertIn("<caption>Adjudicaciones: página 1", markup)
        self.assertIn('<th scope="col">Procedimiento</th>', markup)
        self.assertIn('role="region"', markup)
        self.assertIn('tabindex="0"', markup)
        self.assertIn("0.00", markup)
        self.assertNotIn("<img", markup)
        self.assertIn("&lt;img", markup)


class ProviderHistoryAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])
        cls.raw = pd.read_parquet(APP_DIR / "data" / f"{INSTITUTION}_adjudicatarios.parquet")
        dates = pd.read_parquet(APP_DIR / "data" / f"{INSTITUTION}_adjudicaciones.parquet")
        dates = dates[[PROC, "fecha adj firme"]].copy()
        dates["fecha"] = pd.to_datetime(dates["fecha adj firme"], errors="raise")
        cls.original = cls.raw.merge(dates[[PROC, "fecha"]], on=PROC, validate="many_to_one")

    def use(self, years, identifier=KNOWN_PROVIDER, open_history=True):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION_LABEL, "years": years, "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state["prov_filter_kinds"] = []
        self.app.session_state["prov_filter_text"] = identifier
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_SUPPLIERS,
        })
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        if (open_history and any(item.key == "provider_history_show" for item in self.app.button)
                and not any(item.key == "provider_history_size" for item in self.app.selectbox)):
            self.app.button(key="provider_history_show").click()
            run_dashboard(self.app)
            self.assertFalse(self.app.exception, [item.message for item in self.app.exception])

    def count(self):
        return int(next(item.value for item in self.app.metric
                        if item.label == "Adjudicaciones encontradas").replace(",", ""))

    def history_table(self):
        return next(table.value for table in self.app.dataframe if "Fecha adjudicación" in table.value)

    def expected(self, identifier, years):
        original = self.original[self.original[ID].eq(identifier)]
        if years:
            original = original[original["fecha"].dt.year.isin(years)]
        return set(original[PROC])

    def test_complete_real_history_equals_the_metric_and_provider_table(self):
        years = [2024, 2025]
        with patch.object(st, "download_button", wraps=st.download_button) as download:
            self.use(years)
        exported = next(call.args[1] for call in download.call_args_list
                        if call.args and call.args[0] == "Descargar historial completo (CSV)")
        csv = pd.read_csv(BytesIO(exported), dtype=str)
        expected = self.expected(KNOWN_PROVIDER, years)
        self.assertEqual(self.count(), len(expected))
        self.assertEqual(len(csv), len(expected))
        self.assertEqual(set(csv["Procedimiento"]), expected)
        summary = next(table.value for table in self.app.dataframe
                       if {"Cédula", "Adjudicaciones", "Cantón"}.issubset(table.value.columns))
        self.assertEqual(int(summary.iloc[0]["Adjudicaciones"]), len(expected))
        collected = []
        size = self.app.selectbox(key="provider_history_size").value
        for number in range(1, (len(expected) + size - 1) // size + 1):
            self.app.number_input(key="provider_history_page").set_value(number)
            run_dashboard(self.app)
            self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
            collected.extend(self.history_table()["Procedimiento"].tolist())
            picker = next(item for item in self.app.selectbox
                          if str(item.key).startswith("provider_history_") and "_pick_" in item.key)
            self.assertEqual(set(picker.options), set(self.history_table()["Procedimiento"]))
            self.assertEqual(self.count(), len(expected))
        self.assertEqual(len(collected), len(expected))
        self.assertEqual(set(collected), expected)
        text = " ".join(item.value for item in self.app.caption)
        self.assertIn(INSTITUTION_LABEL, text)
        self.assertIn("2024, 2025", text)
        self.assertIn("Total disponible con estos filtros", text)

    def test_changing_years_preserves_supplier_and_resets_the_page(self):
        self.use([2024, 2025])
        self.app.number_input(key="provider_history_page").set_value(2)
        run_dashboard(self.app)
        self.use([2025])
        self.assertEqual(self.app.selectbox(key="dashboard_selected_provider").value, KNOWN_PROVIDER)
        self.assertEqual(self.app.number_input(key="provider_history_page").value, 1)
        self.assertEqual(self.count(), len(self.expected(KNOWN_PROVIDER, [2025])))
        self.assertEqual(set(pd.to_datetime(self.history_table()["Fecha adjudicación"]).dt.year), {2025})

    def test_known_supplier_without_awards_in_a_selected_year_shows_zero(self):
        recent = self.original[self.original["fecha"].dt.year.eq(2025)]
        old_ids = set(self.original.loc[self.original["fecha"].dt.year.eq(2020), ID])
        identifier = next(value for value in recent[ID].dropna().unique()
                          if value not in old_ids and value.startswith("3"))
        self.use([2020], identifier)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.app.selectbox(key="dashboard_selected_provider").value, identifier)
        self.assertEqual(self.app.number_input(key="provider_history_page").value, 1)
        self.assertTrue(any("No se encontraron adjudicaciones publicadas" in item.value
                            for item in self.app.info))

    def test_institution_and_page_size_changes_reset_the_page(self):
        self.use([2024, 2025])
        self.app.selectbox(key="provider_history_size").set_value(25)
        run_dashboard(self.app)
        self.app.number_input(key="provider_history_page").set_value(2)
        run_dashboard(self.app)
        self.app.selectbox(key="provider_history_size").set_value(10)
        run_dashboard(self.app)
        self.assertEqual(self.app.number_input(key="provider_history_page").value, 1)
        self.app.number_input(key="provider_history_page").set_value(2)
        run_dashboard(self.app)
        self.app.session_state["_pending_saved_filters"] = {
            "institution": "Municipalidad de Montes de Oca (3014042053)",
            "years": [2024, 2025], "categories": [], "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state["prov_filter_text"] = ""
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        picker = self.app.selectbox(key="dashboard_selected_provider")
        self.assertIsNone(picker.value)
        picker.set_value(picker.options[0].rsplit("·", 1)[1].strip())
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertEqual(self.app.number_input(key="provider_history_page").value, 1)
        self.assertTrue(any("Montes de Oca" in item.value for item in self.app.caption
                            if "Institución:" in item.value))
        identifier = self.app.selectbox(key="dashboard_selected_provider").value
        links = pd.read_parquet(APP_DIR / "data" / "3014042053_adjudicatarios.parquet")
        procedures = pd.read_parquet(APP_DIR / "data" / "3014042053_adjudicaciones.parquet")
        dates = pd.to_datetime(procedures["fecha adj firme"], errors="raise")
        procedures = procedures.assign(fecha=dates).groupby(PROC, as_index=False)["fecha"].max()
        expected = links[links[ID].eq(identifier)].merge(procedures, on=PROC)
        expected = expected[expected["fecha"].dt.year.isin([2024, 2025])]
        self.assertEqual(self.count(), expected[PROC].nunique())

    def test_provider_selector_is_not_limited_to_fifty_results(self):
        self.use([2024, 2025], "")
        picker = self.app.selectbox(key="dashboard_selected_provider")
        self.assertGreater(len(picker.options), 50)
        identifier = picker.options[51].rsplit("·", 1)[1].strip()
        picker.set_value(identifier)
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertEqual(self.app.selectbox(key="dashboard_selected_provider").value, identifier)
        self.assertEqual(self.count(), len(self.expected(identifier, [2024, 2025])))

    def test_activation_exposes_complete_fields_and_accessible_reading(self):
        self.app.session_state["provider_history_open"] = False
        self.use([2024, 2025], open_history=False)
        self.assertTrue(self.app.session_state["provider_history_open"])
        self.assertTrue(any("Fecha adjudicación" in table.value for table in self.app.dataframe))
        with patch.object(st, "spinner", wraps=st.spinner) as loading:
            self.app.button(key="provider_history_show").click()
            run_dashboard(self.app)
        self.assertEqual(self.count(), len(self.expected(KNOWN_PROVIDER, [2024, 2025])))
        self.assertTrue(any("Cargando" in str(call.args) for call in loading.call_args_list))
        table = self.history_table()
        self.assertTrue({
            "Procedimiento", "Descripción", "Institución compradora", "Proveedor", "Cédula proveedor",
            "Fecha adjudicación", "Monto adjudicado (CRC)", "Moneda", "Estado", "Tipo de procedimiento",
        }.issubset(table.columns))
        self.assertEqual(set(table["Cédula proveedor"]), {KNOWN_PROVIDER})
        self.assertEqual(set(table["Institución compradora"]), {INSTITUTION_LABEL})
        self.assertEqual(set(table.loc[table["Monto adjudicado (CRC)"].notna(), "Moneda"]), {"CRC"})
        self.assertTrue(any(item.label == "Lectura accesible de esta página" for item in self.app.expander))
        self.assertTrue(any("<caption>Adjudicaciones:" in item.proto.body for item in self.app.get("html")))

    def test_open_and_both_return_actions_preserve_the_history_context(self):
        self.use([2024, 2025])
        self.app.text_input(key="provider_history_query").set_value("202")
        self.app.selectbox(key="provider_history_sort").set_value("Procedimiento")
        self.app.radio(key="provider_history_direction").set_value("Ascendente")
        self.app.selectbox(key="provider_history_size").set_value(10)
        run_dashboard(self.app)
        self.app.number_input(key="provider_history_page").set_value(2)
        run_dashboard(self.app)
        keys = (
            "dashboard_selected_provider", "dashboard_institution", "dashboard_years",
            "dashboard_categories", "dashboard_types", "dashboard_include_unknown",
            "prov_filter_kinds", "prov_filter_text",
            "provider_history_page", "provider_history_query", "provider_history_sort",
            "provider_history_direction", "provider_history_size",
        )
        before = {key: self.app.session_state[key] for key in keys}
        records = self.history_table()["Procedimiento"].tolist()
        for number, back_key in zip((records[0], records[-1]),
                                    ("procedure_back_top", "close_procedure_detail")):
            picker = next(item for item in self.app.selectbox
                          if str(item.key).startswith("provider_history_") and "_pick_" in item.key)
            picker.set_value(number)
            run_dashboard(self.app)
            button = next(item for item in self.app.button
                          if str(item.key).startswith("provider_history_") and item.key.endswith("_open"))
            button.click()
            run_dashboard(self.app)
            self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
            self.assertTrue(self.app.session_state["procedure_dialog_open"])
            self.assertEqual(self.app.session_state["proc_lookup_input"], number)
            self.app.button(key=back_key).click()
            run_dashboard(self.app)
            self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
            self.assertFalse(self.app.session_state["procedure_dialog_open"])
            self.assertEqual({key: self.app.session_state[key] for key in keys}, before)
            self.assertEqual(self.history_table()["Procedimiento"].tolist(), records)

    def test_search_empty_state_and_clear_restore_the_indicator_universe(self):
        self.use([2024, 2025])
        total = self.count()
        self.app.text_input(key="provider_history_query").set_value("__not_found__")
        run_dashboard(self.app)
        self.assertEqual(self.count(), total)
        self.assertEqual(self.app.number_input(key="provider_history_page").value, 1)
        self.assertTrue(any("Ninguna adjudicación coincide" in item.value for item in self.app.info))
        self.app.text_input(key="provider_history_query").set_value("")
        run_dashboard(self.app)
        self.assertEqual(self.count(), total)
        self.assertTrue(len(self.history_table()))

    def test_source_error_does_not_claim_zero_awards(self):
        self.use([2024, 2025])
        with patch("provider_history.build_awards", side_effect=ValueError("test schema failure")):
            run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertTrue(any("No se puede verificar el total" in item.value for item in self.app.error))
        self.assertFalse(any(item.label == "Adjudicaciones encontradas" for item in self.app.metric))
        run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])

    def test_view_error_is_explicit_and_retry_recovers(self):
        self.use([2024, 2025])
        with patch("provider_history.view_rows", side_effect=ValueError("test sort failure")):
            run_dashboard(self.app)
        self.assertFalse(self.app.exception, [item.message for item in self.app.exception])
        self.assertTrue(any("No se pudo consultar la información" in item.value for item in self.app.error))
        self.app.button(key="provider_history_retry").click()
        run_dashboard(self.app)
        self.assertFalse(self.app.error, [item.value for item in self.app.error])
        self.assertEqual(self.count(), len(self.expected(KNOWN_PROVIDER, [2024, 2025])))


if __name__ == "__main__":
    unittest.main()
