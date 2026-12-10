"""Supplier identity: legal-kind mapping, registry, filters, profile card and the Proveedores view."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
DATA_DIR = APP_DIR / "data"
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
ACCUSATORY = ("sancionado", "corrupción", "fraude", "culpable", "ilegal ")


def _pp():
    sys.path.append(str(APP_DIR))
    import provider_profile
    return provider_profile


def registry_frame(pp):
    rows = [
        ("3101000001", "UNO SOCIEDAD ANONIMA", "Nacional Jurídico", "Grande", "San José", "Escazú", "San Rafael"),
        ("0102030405", "MARÍA PÉREZ", "Nacional Físico", "Microemprendedor", "Heredia", "Heredia", "Heredia"),
        ("9000000001", "FOREIGN LLC", "Extranjero Jurídico", "Grande", None, None, None),
        ("123456789012", "JOHN DOE", "DIMEX", "No clasificado", None, None, None),
        ("3102000002", "DOS S.R.L.", None, None, None, None, None),
        ("0999999999", "RARO", "Otro tipo nuevo", "Pequeña", None, None, None),
    ]
    with tempfile.TemporaryDirectory() as folder:
        pd.DataFrame(rows, columns=[
            "cédula proveedor", "nombre proveedor", "tipo proveedor", "tamaño proveedor",
            "provincia", "canton", "distrito",
        ]).to_parquet(Path(folder) / "1_proveedores.parquet")
        return pp.load_registry(Path(folder))


class LegalKindMappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pp = _pp()

    def test_codes_become_full_names(self):
        expected = {
            "Nacional Físico": "Persona física nacional",
            "Nacional Jurídico": "Persona jurídica nacional",
            "Extranjero Físico": "Persona física extranjera",
            "Extranjero Jurídico": "Persona jurídica extranjera",
            "DIMEX": "Persona extranjera con documento migratorio (DIMEX)",
        }
        for raw, label in expected.items():
            self.assertEqual(self.pp.legal_kind_label(raw), label)
        self.assertEqual(self.pp.legal_kind_label("  nacional jurídico "), "Persona jurídica nacional")

    def test_original_value_and_abbreviation_are_kept_as_secondary_information(self):
        self.assertEqual(self.pp.legal_kind_secondary("Nacional Físico"), "Valor en SICOP: Nacional Físico.")
        dimex = self.pp.legal_kind_secondary("DIMEX")
        self.assertIn("Valor en SICOP: DIMEX", dimex)
        self.assertIn("Documento de Identidad Migratorio para Extranjeros", dimex)
        self.assertIsNone(self.pp.legal_kind_secondary(None))

    def test_missing_values_read_not_identified_and_unknown_codes_are_not_guessed(self):
        for missing in (None, float("nan"), pd.NA, "", "  ", "No disponible"):
            self.assertEqual(self.pp.legal_kind_label(missing), "No identificado")
        self.assertEqual(self.pp.legal_kind_label("Otro tipo nuevo"), "Otro tipo nuevo")

    def test_every_value_in_the_real_registry_is_mapped(self):
        files = list(DATA_DIR.glob("*_proveedores.parquet"))
        if not files:
            self.skipTest("registry files not present")
        raw = pd.concat([pd.read_parquet(f, columns=["tipo proveedor"]) for f in files])["tipo proveedor"]
        for value in raw.dropna().unique():
            self.assertIsNotNone(self.pp.legal_kind(value), f"unmapped SICOP value: {value}")


class RegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pp = _pp()
        cls.registry = registry_frame(cls.pp)

    def test_registry_is_unique_by_cedula_with_full_names(self):
        self.assertTrue(self.registry.index.is_unique)
        self.assertEqual(self.registry.loc["3101000001", "tipo proveedor"], "Persona jurídica nacional")
        self.assertEqual(self.registry.loc["3101000001", "tipo proveedor (SICOP)"], "Nacional Jurídico")

    def test_attach_keeps_rows_and_fills_gaps_without_inferring_from_the_name(self):
        frame = pd.DataFrame({
            "cédula proveedor": ["3101000001", "3102000002", "7777777777", None],
            "nombre proveedor": ["UNO SOCIEDAD ANONIMA", "DOS SOCIEDAD DE RESPONSABILIDAD LIMITADA", "X", "Y"],
            "monto_crc": [10.0, 0.0, 5.0, 1.0],
        })
        out = self.pp.attach(frame, self.registry)
        self.assertEqual(len(out), len(frame))
        self.assertEqual(out["monto_crc"].sum(), frame["monto_crc"].sum())
        self.assertEqual(out["tipo proveedor"].tolist(), [
            "Persona jurídica nacional", "No identificado", "No identificado", "No identificado",
        ])
        self.assertEqual(out["provincia"].tolist()[:2], ["San José", "No identificado"])
        self.assertFalse(out[list(self.pp.PROFILE_COLUMNS)].isna().any().any())

    def test_real_data_enrichment_does_not_change_rows_or_amounts(self):
        path = DATA_DIR / "3014042053_adjudicatarios.parquet"
        if not path.exists() or not list(DATA_DIR.glob("*_proveedores.parquet")):
            self.skipTest("data not present")
        awards = pd.read_parquet(path)
        out = self.pp.attach(awards, self.pp.load_registry(DATA_DIR))
        self.assertEqual(len(out), len(awards))
        self.assertEqual(out["monto adjudicado crc"].fillna(-1).sum(), awards["monto adjudicado crc"].fillna(-1).sum())
        self.assertGreater((out["tipo proveedor"] != "No identificado").mean(), 0.9)


class FilterAndProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pp = _pp()
        cls.frame = pd.DataFrame({
            "cédula proveedor": ["3101000001", "0102030405", "9000000001", "3102000002"],
            "nombre proveedor": ["Constructora Ñandú", "MARÍA PÉREZ", "FOREIGN LLC", "OTRA"],
            "tipo proveedor": ["Persona jurídica nacional", "Persona física nacional",
                               "Persona jurídica extranjera", "No identificado"],
        })

    def test_options_are_the_values_present_with_not_identified_last(self):
        options = self.pp.kind_options(self.frame)
        self.assertEqual(options[-1], "No identificado")
        self.assertEqual(set(options), set(self.frame["tipo proveedor"]))

    def test_filter_by_kind_and_by_text(self):
        kinds = self.pp.filter_providers(self.frame, ["Persona física nacional"], "")
        self.assertEqual(kinds["cédula proveedor"].tolist(), ["0102030405"])
        by_name = self.pp.filter_providers(self.frame, [], "nandu")  # accent-insensitive
        self.assertEqual(by_name["cédula proveedor"].tolist(), ["3101000001"])
        by_id = self.pp.filter_providers(self.frame, [], " 9000 ")
        self.assertEqual(by_id["cédula proveedor"].tolist(), ["9000000001"])
        self.assertEqual(len(self.pp.filter_providers(self.frame, [], "")), len(self.frame))
        self.assertTrue(self.pp.filter_providers(self.frame, ["Persona física nacional"], "foreign").empty)

    def test_related_municipalities_are_sorted_and_named(self):
        index = pd.DataFrame({
            "cédula proveedor": ["3101000001", "3101000001", "3101000002"], "institution_id": ["A", "B", "A"],
            "n_procedimientos": [2, 5, 1],
        })
        self.assertEqual(
            self.pp.related_municipalities(index, "3-101-000001", {"A": "Muni A", "B": "Muni B"}),
            [("Muni B", 5), ("Muni A", 2)],
        )
        self.assertEqual(self.pp.related_municipalities(index, "9", {}), [])

    def test_profile_states_gaps_and_never_flags_a_sanction(self):
        registry = registry_frame(self.pp)
        row = {"nombre proveedor": "FOREIGN LLC", "cédula proveedor": "9000000001",
               "monto_total": 0.0, "n_procedimientos": 3, "n_adjudicaciones": 3}
        items = {i.label: i for i in self.pp.profile_items(
            row, self.pp.registry_row(registry, "9000000001"), [], "15/06/2026", None)}
        self.assertEqual(items["Naturaleza jurídica"].value, "Persona jurídica extranjera")
        self.assertIn("Valor en SICOP: Extranjero Jurídico", items["Naturaleza jurídica"].note)
        self.assertIn("no la deduce", items["Naturaleza jurídica"].note)
        self.assertEqual(items["Ubicación (provincia · cantón · distrito)"].value, "No disponible en la fuente")
        self.assertEqual(items["Monto total adjudicado (con los filtros actuales)"].value, "₡0")  # zero stays zero
        self.assertEqual(items["Adjudicaciones únicas (con los filtros actuales)"].value, "3")
        self.assertEqual(items["Municipalidades relacionadas"].value, "No identificado")
        self.assertTrue(items["Estado de sanción o señalamiento"].value.startswith("Estado del dato desconocido"))
        self.assertEqual(items["Fecha de actualización"].value, "15/06/2026")
        for item in items.values():
            self.assertTrue(item.source.strip(), item.label)
            for word in ACCUSATORY[1:]:
                self.assertNotIn(word, (item.value + (item.note or "")).lower())

    def test_profile_for_a_supplier_missing_from_the_registry(self):
        items = {i.label: i for i in self.pp.profile_items(
            {"nombre proveedor": "X", "cédula proveedor": "1", "n_procedimientos": 1, "n_adjudicaciones": 1}, {}, [], None, None)}
        self.assertEqual(items["Naturaleza jurídica"].value, "Estado del dato desconocido")
        self.assertEqual(items["Tamaño de empresa"].value, "Estado del dato desconocido")
        self.assertEqual(items["Monto total adjudicado (con los filtros actuales)"].value, "Estado del dato desconocido")


class SuppliersViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pp = _pp()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def setUp(self):
        self.app.session_state["prov_filter_kinds"] = []
        self.app.session_state["prov_filter_text"] = ""

    def use(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_SUPPLIERS,
        })
        self.assertEqual([e.message for e in self.app.exception], [])

    def full_table(self):
        return next(d.value for d in self.app.dataframe if "Cantón" in d.value.columns)

    def metric(self, label):
        return next(m.value for m in self.app.metric if m.label == label)

    def test_table_shows_full_legal_kind_names_and_help(self):
        self.use()
        table = self.full_table()
        self.assertIn("Naturaleza jurídica", table.columns)
        self.assertNotIn("Tipo", table.columns)
        self.assertLessEqual(set(table["Naturaleza jurídica"]), {
            "Persona física nacional", "Persona jurídica nacional", "Persona física extranjera",
            "Persona jurídica extranjera", "Persona extranjera con documento migratorio (DIMEX)",
            "No identificado",
        })
        self.assertGreater((table["Naturaleza jurídica"] != "No identificado").sum(), 0)
        columns = json.loads(next(d for d in self.app.dataframe if "Cantón" in d.value.columns).proto.columns)
        self.assertIn("clasificación que sicop registra", columns["Naturaleza jurídica"]["help"].lower())

    def test_filter_by_legal_kind_keeps_context_and_can_be_cleared(self):
        self.use()
        total = self.metric("Proveedores")
        spend = self.metric("Gasto Total (₡)")
        search_total = len(self.full_table())
        options = self.app.multiselect(key="prov_filter_kinds").options
        self.assertIn("Persona jurídica nacional", options)

        self.app.multiselect(key="prov_filter_kinds").set_value(["Persona jurídica nacional"])
        self.use()
        self.assertEqual(set(self.full_table()["Naturaleza jurídica"]), {"Persona jurídica nacional"})
        self.assertLess(len(self.full_table()), search_total)
        self.assertEqual(self.metric("Proveedores"), total)
        self.assertEqual(self.metric("Gasto Total (₡)"), spend)
        self.assertIn("Filtros activos", "\n".join(m.value for m in self.app.markdown))
        self.assertIn("Naturaleza jurídica: Persona jurídica nacional", "\n".join(m.value for m in self.app.markdown))
        self.assertEqual(self.app.session_state["dashboard_institution"], INSTITUTION)

        self.app.button(key="prov_filters_clear").click()
        self.use()
        self.assertEqual(self.metric("Proveedores"), total)
        self.assertEqual(self.metric("Gasto Total (₡)"), spend)

    def test_selecting_every_kind_equals_no_filter(self):
        self.use()
        spend = self.metric("Gasto Total (₡)")
        self.app.multiselect(key="prov_filter_kinds").set_value(self.app.multiselect(key="prov_filter_kinds").options)
        self.use()
        self.assertEqual(self.metric("Gasto Total (₡)"), spend)

    def test_text_search_and_empty_result_message(self):
        self.use()
        name = self.full_table().iloc[0]["Proveedor"]
        self.app.text_input(key="prov_filter_text").set_value(name)
        self.use()
        self.assertIn(name, set(self.full_table()["Proveedor"]))
        self.app.text_input(key="prov_filter_text").set_value("zzzz-no-existe-zzzz")
        self.use()
        self.assertIn("Ningún proveedor coincide", "\n".join(i.value for i in self.app.info))

    def test_provider_profile_card_lists_the_required_fields(self):
        self.use()
        picker = self.app.selectbox(key="dashboard_selected_provider")
        picker.set_value(picker.options[0].rsplit("·", 1)[1].strip())
        self.use()
        text = next(m.value for m in self.app.markdown if "Ficha del proveedor" in m.value)
        for label in (
            "Ficha del proveedor", "Nombre del proveedor", "Identificación jurídica (cédula)",
            "Naturaleza jurídica", "Ubicación (provincia · cantón · distrito)", "Adjudicaciones únicas",
            "Monto total adjudicado", "Municipalidades relacionadas", "Estado de sanción o señalamiento",
            "Fecha de actualización", "Fuente: SICOP",
        ):
            self.assertIn(label, text)
        self.assertIn("Estado del dato desconocido: la plataforma no tiene cargada una fuente de sanciones", text)
        for word in ACCUSATORY[1:]:
            self.assertNotIn(word, text.lower())
        self.assertNotIn("sancionado", text.lower())


if __name__ == "__main__":
    unittest.main()
