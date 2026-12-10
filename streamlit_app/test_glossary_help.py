"""Central glossary: integrity of the definitions and where the help shows up."""

import json
from pathlib import Path
import re
import sys
import unittest

from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
HOME = nav.PAGE_SUMMARY


def _modules():
    sys.path.append(str(APP_DIR))
    import glossary_terms
    import help_ui
    return glossary_terms, help_ui


class GlossaryIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt, cls.ui = _modules()

    def test_every_term_documents_its_evidence_and_pending_status(self):
        for term in self.gt.TERMS.values():
            with self.subTest(term=term.key):
                self.assertTrue(term.evidence.strip())
                if term.definition is None:
                    self.assertNotEqual(term.status, self.gt.CONFIRMED)
                if term.status != self.gt.CONFIRMED:
                    self.assertTrue(term.todo and term.todo.strip(), "missing TODO text")
                else:
                    self.assertIsNotNone(term.definition)

    def test_unconfirmed_meanings_are_not_invented(self):
        pending = [t for t in self.gt.TERMS.values() if t.definition is None]
        self.assertTrue(pending)
        for term in pending:
            self.assertIn(self.gt.PENDING_NOTE, self.gt.short(term.key))
            self.assertIn("pendiente", self.ui.tooltip(term.key).lower())

    def test_definitions_are_short_and_plain(self):
        for term in self.gt.TERMS.values():
            if not term.definition:
                continue
            with self.subTest(term=term.key):
                self.assertLessEqual(len(term.definition), 240)
                self.assertTrue(term.definition.endswith("."))
                lowered = term.definition.lower()
                for word in ("desviación", "percentil", "distribución", "σ", "outlier"):
                    self.assertNotIn(word, lowered)
                if term.detail and "desviación" in term.detail.lower():
                    self.assertIn("una medida de", term.detail)

    def test_statuses_that_need_validation_are_tooltip_flagged(self):
        self.assertIn("requiere validación", self.ui.tooltip("plazo_atipico").lower())
        self.assertIn("requiere validación", self.ui.tooltip("tipo_procedimiento").lower())
        self.assertNotIn("validación", self.ui.tooltip("duracion_proceso").lower())

    def test_requested_terms_are_documented(self):
        for key in (
            "anomalia", "duracion_proceso", "plazo_atipico", "etapa", "procedimiento",
            "monto_adjudicado", "tipo_proveedor", "estado_expediente", "fuente",
            "fecha_actualizacion",
        ):
            self.assertIn(key, self.gt.TERMS)

    def test_status_labels_map_to_terms(self):
        for label, key in self.gt.STATUS_TERM_KEYS.items():
            self.assertEqual(self.gt.get(key).label, label)
        self.assertEqual(
            self.gt.status_description("Infructuoso"), self.gt.get("estado_expediente").definition
        )

    def test_glossary_dataframe_lists_every_term_with_its_status(self):
        frame = self.ui.glossary_dataframe()
        self.assertEqual(len(frame), len(self.gt.TERMS))
        self.assertEqual(
            set(frame["Estado de la definición"]), set(self.ui.STATUS_LABELS.values())
        )


class GlossaryUsageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt, cls.ui = _modules()
        cls.source = "\n".join(
            (APP_DIR / name).read_text(encoding="utf-8")
            for name in ("streamlit_app.py", "duration_review.py", "procedure_detail.py")
        )

    def used_keys(self):
        keys = set(re.findall(
            r'help_ui\.(?:tooltip|popover_text|term_popover)\("([a-z_0-9]+)"', self.source
        ))
        for block in re.findall(r"help_ui\.term_row\(\[(.*?)\]\)", self.source, flags=re.S):
            keys |= set(re.findall(r'"([a-z_0-9]+)"', block))
        for block in re.findall(r"column_help\(\{(.*?)\}\)", self.source, flags=re.S):
            keys |= set(re.findall(r':\s*"([a-z_0-9]+)"', block))
        for block in re.findall(r"^[A-Z_]+_COLUMN_HELP = \{(.*?)^\}", self.source, flags=re.S | re.M):
            keys |= set(re.findall(r':\s*"([a-z_0-9]+)"', block))
        return keys

    def test_every_key_used_in_the_app_exists(self):
        used = self.used_keys()
        self.assertGreaterEqual(len(used), 15)
        self.assertEqual(used - set(self.gt.TERMS), set())

    def test_no_documented_term_is_orphaned(self):
        status_keys = set(self.gt.STATUS_TERM_KEYS.values())
        orphans = set(self.gt.TERMS) - self.used_keys() - status_keys
        self.assertEqual(orphans, set())


class GlossaryAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt, cls.ui = _modules()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def use(self, page, **extra):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {"dashboard_active_page": page, **extra})
        self.assertEqual([e.message for e in self.app.exception], [])

    def markdown_text(self):
        return "\n".join(m.value for m in self.app.markdown)

    def test_summary_metrics_carry_the_central_help(self):
        self.use(HOME)
        helps = {m.label: m.proto.help for m in self.app.metric}
        self.assertEqual(helps["💰 Gasto"], self.ui.tooltip("monto_adjudicado"))
        self.assertEqual(helps["🚨 Anomalías"], self.ui.tooltip("anomalia"))
        self.assertEqual(helps["📢 Recepción de ofertas"], self.ui.tooltip("estado_recepcion_ofertas"))

    def test_summary_and_header_show_term_popovers(self):
        self.use(HOME)
        text = self.markdown_text()
        for key in ("monto_adjudicado", "anomalia", "proveedor_adjudicado", "etapa", "estado_expediente",
                    "fecha_actualizacion", "fuente", "procedimiento"):
            self.assertIn(self.gt.full(key), text, key)

    def test_filters_explain_procedure_type_and_category(self):
        self.use(HOME)
        self.assertEqual(
            self.app.multiselect(key="dashboard_types").proto.help, self.ui.tooltip("tipo_procedimiento")
        )
        self.assertEqual(
            self.app.multiselect(key="dashboard_categories").proto.help,
            self.ui.tooltip("categoria_producto"),
        )

    def test_pending_definitions_are_marked_in_the_popover(self):
        self.use(HOME)
        self.use(nav.PAGE_SPENDING, dashboard_gasto_page=nav.SPENDING_ANOMALIES)
        text = self.markdown_text()
        self.assertIn("Pendiente de validación", text)  # plazo atípico carries a functional TODO
        self.assertIn(self.gt.get("plazo_atipico").todo, text)

    def test_supplier_type_help_explains_the_legal_kind_column(self):
        self.use(nav.PAGE_SPENDING, dashboard_gasto_page=nav.SPENDING_SUPPLIERS)
        self.assertIn(self.gt.get("tipo_proveedor").definition, self.markdown_text())
        table = next(d for d in self.app.dataframe if "Cédula" in d.value.columns and "Provincia" in d.value.columns)
        columns = json.loads(table.proto.columns)
        self.assertIn(self.ui.tooltip("tipo_proveedor"), columns["Naturaleza jurídica"]["help"])
        self.assertIn(self.ui.tooltip("ubicacion_proveedor"), columns["Provincia"]["help"])

    def test_table_headers_have_help(self):
        self.use(nav.PAGE_SPENDING, dashboard_gasto_page=nav.SPENDING_ANOMALIES)
        table = next(d for d in self.app.dataframe if "Razón" in d.value.columns)
        columns = json.loads(table.proto.columns)
        self.assertEqual(columns["Razón"]["help"], self.ui.tooltip("anomalia"))

    def test_stage_view_uses_central_definitions_not_invented_ones(self):
        self.use(nav.PAGE_OPEN_STAGES, dashboard_etapas_page="📢 Sin Adjudicar")
        text = self.markdown_text()
        self.assertIn(self.gt.get("contrato_sin_orden").definition, text)
        self.assertNotIn("ninguna cumplió", text)

    def test_glossary_view_lists_validation_status(self):
        self.use("📖 Glosario")
        table = next(d.value for d in self.app.dataframe if "Estado de la definición" in d.value.columns)
        self.assertEqual(len(table), len(self.gt.TERMS))
        self.assertIn("Requiere validación legal", set(table["Estado de la definición"]))


if __name__ == "__main__":
    unittest.main()
