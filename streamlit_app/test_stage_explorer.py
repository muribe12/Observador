"""Coverage for the stage selector in "Adjudicaciones abiertas por etapa"."""

from pathlib import Path
import re
import sys
import unittest

from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

HOME = nav.PAGE_SUMMARY
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
OTHER_INSTITUTION = "Municipalidad de San José (3014042058)"


def _modules():
    sys.path.append(str(Path(APP).parent))
    import executive_drilldown
    import stage_explorer
    return executive_drilldown, stage_explorer


class StageModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dd, cls.se = _modules()
        cls.counts = {
            "awards": 50, "anomalies": 3, "no_order": 4,
            "stage": {"Infructuoso": 7, "Adjudicado": 12, "Estado raro": 1},
        }

    def test_options_come_from_supplied_counts(self):
        options = self.se.build_stage_options(self.counts)
        by_label = {option.label: option for option in options}
        self.assertEqual(options[0].key, self.se.ALL_KEY)
        self.assertEqual(options[0].count, 7 + 12 + 1)
        self.assertEqual(options[-1].label, self.dd.NO_ORDER_STAGE)
        self.assertEqual(options[-1].count, 4)
        self.assertEqual([o.label for o in options[1:4]], ["Adjudicado", "Infructuoso", "Estado raro"])
        # Stages users expect are listed even with no records, so the empty state is explicit.
        self.assertEqual(by_label["Recepción de ofertas"].count, 0)
        self.assertEqual(by_label["Desierto"].count, 0)

    def test_every_stage_has_a_description_and_unconfirmed_ones_get_the_generic_help(self):
        for option in self.se.build_stage_options(self.counts):
            self.assertTrue(option.description.endswith("."), option.label)
        by_label = {o.label: o for o in self.se.build_stage_options(self.counts)}
        self.assertEqual(by_label["Estado raro"].description, self.se.GENERIC_HELP)
        # Statuses whose meaning the repository cannot confirm must not get an invented definition.
        self.assertEqual(by_label["Infructuoso"].description, self.se.GENERIC_HELP)
        self.assertNotEqual(by_label["Recepción de ofertas"].description, self.se.GENERIC_HELP)
        self.assertNotEqual(by_label[self.dd.NO_ORDER_STAGE].description, self.se.GENERIC_HELP)

    def test_active_stage_follows_state(self):
        self.assertEqual(self.se.active_stage_key({}), self.se.ALL_KEY)
        self.assertEqual(self.se.active_stage_key({"of_status": "Desierto"}), "status:Desierto")
        self.assertEqual(
            self.se.active_stage_key({"dashboard_etapas_page": self.dd.ETAPAS_NO_ORDER}),
            self.se.NO_ORDER_KEY,
        )

    def test_active_filters_name_municipality_stage_and_local_filters(self):
        state = {"of_status": "Desierto", "of_tipos": ["Licitación"], "of_cats": []}
        self.assertEqual(
            self.se.active_filters(state, "Belén"),
            ["Institución: Belén", "Etapa: Desierto", "Tipo: Licitación"],
        )
        self.assertEqual(
            self.se.active_filters({}, "Belén"),
            ["Institución: Belén", "Etapa: todos los estados"],
        )
        no_order = {"dashboard_etapas_page": self.dd.ETAPAS_NO_ORDER, "of_tipos": ["x"]}
        self.assertEqual(
            self.se.active_filters(no_order, "Belén"),
            ["Institución: Belén", f"Etapa: {self.dd.NO_ORDER_STAGE}"],
        )

    def test_filters_are_active(self):
        self.assertFalse(self.se.filters_are_active({}, main_filters_active=True))
        self.assertTrue(self.se.filters_are_active({"of_status": "Desierto"}, False))
        self.assertTrue(self.se.filters_are_active({"of_cats": ["x"]}, False))
        no_order = {"dashboard_etapas_page": self.dd.ETAPAS_NO_ORDER}
        self.assertTrue(self.se.filters_are_active(no_order, True))
        self.assertFalse(self.se.filters_are_active(no_order, False))


class StageAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dd, cls.se = _modules()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def setUp(self):
        self.use(INSTITUTION)

    def use(self, institution, years=None):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": institution, "years": years or [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state.filtered_state.pop(self.dd.STATE_KEY, None)
        run_dashboard(self.app, {"dashboard_active_page": HOME})
        self.assert_clean()
        self.summary_stages = {
            b.label.rsplit(": ", 1)[0]: self.number(b.label.rsplit(": ", 1)[1])
            for b in self.app.button if b.key and b.key.startswith("drill_open_stage_")
        }
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_OPEN_STAGES,
            "dashboard_etapas_page": self.dd.ETAPAS_UNAWARDED,
        })
        self.assert_clean()
        # Local widgets keep their state between tests; start each test from "all stages".
        self.app.radio(key="of_status").set_value("Todos")
        self.app.multiselect(key="of_tipos").set_value([])
        self.app.multiselect(key="of_cats").set_value([])
        run_dashboard(self.app)
        self.assert_clean()

    def assert_clean(self):
        self.assertEqual([item.message for item in self.app.exception], [])

    def number(self, text):
        return int(re.search(r"([\d,]+)", text)[1].replace(",", ""))

    def panel(self):
        return {
            b.key.removeprefix("stage_pick_"): b
            for b in self.app.button if b.key and b.key.startswith("stage_pick_")
        }

    def click(self, key):
        self.app.button(key=key).click()
        run_dashboard(self.app)
        self.assert_clean()

    def chips(self):
        html = next(
            m.value for m in self.app.markdown if 'aria-label="Filtros activos"' in m.value
            and "Etapa:" in m.value
        )
        return re.findall(r'obs-filter-chip">([^<]+)<', html)

    def shown(self):
        return self.number(next(c.value for c in self.app.caption if c.value.startswith("Mostrando")))

    def test_each_stage_lists_its_name_and_the_summary_count(self):
        buttons = self.panel()
        self.assertIn(self.se.ALL_KEY, buttons)
        for stage, count in self.summary_stages.items():
            if stage == self.dd.NO_ORDER_STAGE:
                continue
            label = buttons[f"status:{stage}"].label
            self.assertEqual(label.removeprefix("✔ "), f"{stage}: {count:,}")

    def test_selecting_stage_filters_records_and_keeps_context(self):
        stage, count = max(
            ((s, c) for s, c in self.summary_stages.items() if s != self.dd.NO_ORDER_STAGE),
            key=lambda item: item[1],
        )
        self.click(f"stage_pick_status:{stage}")
        state = self.app.session_state
        self.assertEqual(state["of_status"], stage)
        self.assertEqual(state["dashboard_active_page"], nav.PAGE_OPEN_STAGES)
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertEqual(self.shown(), count)
        self.assertIn(f"Etapa: {stage}", self.chips())
        self.assertIn("Institución: Municipalidad de Montes de Oca", self.chips())
        self.assertTrue(self.panel()[f"status:{stage}"].label.startswith("✔ "))

    def test_switching_stage_needs_no_trip_to_the_summary_and_keeps_local_filters(self):
        first, second = [
            s for s, c in sorted(self.summary_stages.items(), key=lambda i: -i[1])
            if s != self.dd.NO_ORDER_STAGE
        ][:2]
        self.click(f"stage_pick_status:{first}")
        types = self.app.multiselect(key="of_tipos")
        types.set_value([types.options[0]])
        run_dashboard(self.app)
        self.click(f"stage_pick_status:{second}")
        state = self.app.session_state
        self.assertEqual(state["dashboard_active_page"], nav.PAGE_OPEN_STAGES)
        self.assertEqual(state["of_status"], second)
        self.assertEqual(state["of_tipos"], [types.options[0]])
        self.assertTrue(any(chip.startswith("Tipo: ") for chip in self.chips()))

    def test_stage_without_records_is_disabled_with_a_clear_message(self):
        empty = [key for key, b in self.panel().items() if b.label.endswith(": 0")]
        self.assertTrue(empty, "expected at least one stage with no records")
        for key in empty:
            self.assertTrue(self.panel()[key].disabled, key)
        text = " ".join(m.value for m in self.app.markdown)
        self.assertIn("Sin registros con la selección actual.", text)

    def test_clear_filters_restores_all_stages(self):
        stage = next(s for s in self.summary_stages if s != self.dd.NO_ORDER_STAGE)
        self.assertTrue(self.app.button(key="stage_clear").disabled)
        self.click(f"stage_pick_status:{stage}")
        self.assertFalse(self.app.button(key="stage_clear").disabled)
        self.click("stage_clear")
        state = self.app.session_state
        self.assertEqual((state["of_status"], state["of_tipos"], state["of_cats"]), ("Todos", [], []))
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertEqual(self.chips()[1], "Etapa: todos los estados")

    def test_contract_without_order_stage_is_selectable(self):
        if self.dd.NO_ORDER_STAGE not in self.summary_stages:
            self.skipTest("no records in this stage for the municipality")
        count = self.summary_stages[self.dd.NO_ORDER_STAGE]
        self.click(f"stage_pick_{self.se.NO_ORDER_KEY}")
        self.assertEqual(self.app.session_state["dashboard_etapas_page"], self.dd.ETAPAS_NO_ORDER)
        caption = next(c.value for c in self.app.caption if "procedimientos con contrato registrado" in c.value)
        self.assertEqual(self.number(caption), count)

    def test_back_to_summary_keeps_municipality_and_main_filters(self):
        self.use(INSTITUTION, years=[2025])
        stage = next(s for s in self.summary_stages if s != self.dd.NO_ORDER_STAGE)
        self.click(f"stage_pick_status:{stage}")
        self.click("stage_back")
        state = self.app.session_state
        self.assertEqual(state["dashboard_active_page"], HOME)
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertEqual(state["dashboard_years"], [2025])

    def test_counts_follow_the_selected_municipality(self):
        montes = {k: b.label for k, b in self.panel().items()}
        self.use(OTHER_INSTITUTION)
        san_jose = {k: b.label for k, b in self.panel().items()}
        self.assertNotEqual(montes, san_jose)
        for stage, count in self.summary_stages.items():
            if stage != self.dd.NO_ORDER_STAGE:
                self.assertEqual(
                    self.panel()[f"status:{stage}"].label.removeprefix("✔ "), f"{stage}: {count:,}"
                )


if __name__ == "__main__":
    unittest.main()
