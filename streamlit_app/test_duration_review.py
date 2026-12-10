"""Plazo review: classes read from the existing duration rules, filters, ordering and navigation."""

from pathlib import Path
import re
import sys
import unittest

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_anomaly_explanations import legacy_duration_reasons, synthetic_procedures
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
ALL_INSTITUTIONS = (
    "Municipalidad de Montes de Oca (3014042053)", "Municipalidad de San José (3014042058)",
    "Municipalidad de Desamparados (3014042048)", "Municipalidad de Pérez Zeledón (3014042056)",
    "Municipalidad de Belén (3014042090)", "Municipalidad de Heredia (Cantón Central) (3014042092)",
    "Municipalidad de Goicoechea (3014042051)", "Municipalidad de León Cortés (3014042052)",
    "Municipalidad de Moravia (3014042055)",
)
ACCUSATORY = ("corrupción", "fraude", "culpable", "delito", "ilegal ", "incumplimiento")


def _modules():
    sys.path.append(str(APP_DIR))
    import anomaly_rules
    import duration_review
    return anomaly_rules, duration_review


def with_dates(frame):
    frame = frame.copy()
    frame["fecha_adj"] = pd.Timestamp("2025-06-30")
    frame["fecha_publicacion"] = frame["fecha_adj"] - pd.to_timedelta(frame["plazo_proceso_dias"], unit="D")
    return frame


def crafted():
    """Controlled durations: one long outlier, one very short, one fast award, a lone type."""
    rows = [("A", d) for d in [10, 11, 12] * 6] + [("A", 400)]
    rows += [("B", d) for d in [29, 30, 31, 30, 29, 31, 30, 30, 29, 31, 30, 30]] + [("B", 5)]
    rows += [("C", 14)]
    frame = pd.DataFrame(rows, columns=["tipo procedimiento", "plazo_proceso_dias"])
    frame["número de procedimiento"] = [f"P{i:03d}" for i in range(len(frame))]
    frame["plazo_proceso_dias"] = frame["plazo_proceso_dias"].astype(float)
    frame["monto_total_crc"] = 1_000.0
    frame["ventana_ofertas_dias"] = 2.0
    return frame


class ClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules, cls.dr = _modules()

    def klass(self, review, number):
        return review.set_index("número de procedimiento").loc[number, "plazo_clase"]

    def test_atypical_equals_the_existing_duration_anomalies(self):
        frame = with_dates(synthetic_procedures())
        review = self.dr.classify(frame)
        old = legacy_duration_reasons(frame)
        positive = frame[frame["plazo_proceso_dias"].notna() & (frame["plazo_proceso_dias"] > 0)]
        expected = dict(zip(positive["número de procedimiento"], [bool(text) for text in old]))
        by_number = review.set_index("número de procedimiento")["plazo_atipico"]
        for number, flagged in expected.items():
            self.assertEqual(bool(by_number[number]), flagged, number)
        self.assertEqual(int(review["plazo_atipico"].sum()), sum(expected.values()))
        self.assertEqual(self.dr.counts(review)["atipicos"], sum(expected.values()))
        self.assertGreater(sum(expected.values()), 10)

    def test_each_label_is_backed_by_an_existing_rule(self):
        review = self.dr.classify(crafted())
        self.assertEqual(self.klass(review, "P018"), self.dr.PROLONGED)  # 400 days
        self.assertEqual(self.klass(review, "P031"), self.dr.SHORT)  # 5 days among ~30
        self.assertEqual(self.klass(review, "P020"), self.dr.WITHIN)  # 29 days, type B
        self.assertEqual(self.klass(review, "P032"), self.dr.NO_REFERENCE)  # lone type
        table = review.set_index("número de procedimiento")
        self.assertIn("más de dos veces la desviación típica", table.loc["P018", "plazo_criterio"])
        self.assertIn("por debajo del promedio de su tipo", table.loc["P031", "plazo_criterio"])

    def test_every_rule_maps_to_a_class(self):
        signals = self.rules.duration_signals(
            days=2, procedure_type="T", type_mean=100, type_std=10, amount=1e6, global_mean=10,
            global_std=1, offers_window=2,
        ) + self.rules.duration_signals(
            days=200, procedure_type="T", type_mean=100, type_std=10, amount=0, global_mean=10,
            global_std=1, offers_window=0,
        )
        codes = {s.code for s in signals}
        self.assertEqual(codes, set(self.dr.CODE_CLASS))

    def test_not_evaluated_cases_say_why(self):
        frame = crafted()
        frame.loc[0, "plazo_proceso_dias"] = np.nan
        frame.loc[1, "plazo_proceso_dias"] = 0.0
        review = self.dr.classify(frame).set_index("número de procedimiento")
        self.assertEqual(review.loc["P000", "plazo_clase"], self.dr.NOT_EVALUATED)
        self.assertIn("no está disponible", review.loc["P000", "plazo_criterio"])
        self.assertEqual(review.loc["P001", "plazo_clase"], self.dr.NOT_EVALUATED)
        self.assertIn("0 días", review.loc["P001", "plazo_criterio"])
        self.assertTrue(pd.isna(review.loc["P000", "plazo_dias"]))
        self.assertEqual(review.loc["P001", "plazo_dias"], 0.0)  # zero is kept, not missing
        small = self.dr.classify(crafted().head(9))
        self.assertTrue((small["plazo_clase"] == self.dr.NOT_EVALUATED).all())
        self.assertIn("menos de 10", small.iloc[0]["plazo_criterio"])

    def test_dates_and_reference_come_from_the_record(self):
        frame = with_dates(crafted())
        review = self.dr.classify(frame).set_index("número de procedimiento")
        row = review.loc["P018"]
        self.assertEqual(row["plazo_fin"], "2025-06-30")
        self.assertEqual(row["plazo_inicio"], (pd.Timestamp("2025-06-30") - pd.Timedelta(days=400)).strftime("%Y-%m-%d"))
        self.assertIn("Promedio de su tipo", row["plazo_referencia"])
        self.assertRegex(row["plazo_referencia"], r"hasta [\d.]+ días|de [\d.]+ a [\d.]+ días")
        undated = self.dr.classify(crafted()).set_index("número de procedimiento")
        self.assertIsNone(undated.loc["P018", "plazo_inicio"])  # missing stays missing

    def test_neutral_language(self):
        review = self.dr.classify(with_dates(synthetic_procedures()))
        texts = list(review["plazo_criterio"]) + list(review["plazo_referencia"])
        for _, label, explanation in self.dr.CLASSES.values():
            texts += [label, explanation]
        texts.append(self.dr.DEFINITION_NOTE)
        joined = " ".join(texts).lower()
        for word in ACCUSATORY:
            self.assertNotIn(word, joined)

    def test_filter_and_sort(self):
        frame = with_dates(crafted())
        review = self.dr.classify(frame)
        table = self.dr.display_frame(frame.assign(vigencia_dias=np.nan, descripción="x"), review)
        only = self.dr.filter_review(table, True, [])
        self.assertEqual(set(only["plazo_clase"]), {self.dr.PROLONGED, self.dr.SHORT})
        chosen = self.dr.filter_review(table, False, [self.dr.label(self.dr.SHORT)])
        self.assertEqual(chosen["número de procedimiento"].tolist(), ["P031"])
        self.assertEqual(len(self.dr.filter_review(table, False, [])), len(table))
        desc = self.dr.sort_review(table, "Mayor duración primero")["plazo_dias"].tolist()
        asc = self.dr.sort_review(table, "Menor duración primero")["plazo_dias"].tolist()
        self.assertEqual(desc, sorted(desc, reverse=True))
        self.assertEqual(asc, sorted(asc))
        self.assertTrue(self.dr.filter_review(table, True, [self.dr.label(self.dr.WITHIN)]).empty)

    def test_detail_items_cover_unawarded_and_out_of_scope(self):
        review = self.dr.classify(crafted())
        unawarded = self.dr.detail_items(review, "X", False)[0]
        self.assertEqual(unawarded.value, "No aplica: aún sin adjudicación")
        outside = self.dr.detail_items(review, "NO-ESTA", True)[0]
        self.assertIn("No evaluado con los filtros actuales", outside.value)
        items = {i.label: i for i in self.dr.detail_items(review, "P018", True)}
        self.assertEqual(items["Clasificación del plazo"].value, self.dr.label(self.dr.PROLONGED))
        self.assertTrue(items["Comparación con la referencia"].value)
        self.assertIn("no indica una irregularidad", items["Criterio aplicado"].note)


class DurationAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(APP_DIR))
        _, cls.dr = _modules()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([e.message for e in cls.app.exception])

    def setUp(self):
        self.reset()

    def reset(self, institution=INSTITUTION):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": institution, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        self.app.session_state.filtered_state.pop("dashboard_drill", None)
        self.app.session_state[self.dr.ONLY_KEY] = False
        self.app.session_state[self.dr.CLASSES_KEY] = []
        self.app.session_state[self.dr.SORT_KEY] = "Mayor duración primero"
        run_dashboard(self.app, {"dashboard_active_page": nav.PAGE_SUMMARY})
        self.clean()

    def clean(self):
        self.assertEqual([e.message for e in self.app.exception], [])

    def text(self):
        return "\n".join(m.value for m in self.app.markdown)

    def card_value(self):
        match = re.search(
            r'Procesos con plazo atípico</p><p class="obs-card-value">([\d,]+)</p>', self.text())
        return int(match.group(1).replace(",", "")) if match else None

    def metric(self, label):
        return next(m.value for m in self.app.metric if m.label == label)

    def duration_page(self):
        run_dashboard(self.app, {"dashboard_active_page": nav.PAGE_DURATION})
        self.clean()

    def table(self):
        return next(d.value for d in self.app.dataframe if "Clasificación del plazo" in d.value.columns
                    and "Fecha inicial (publicación)" in d.value.columns)

    def test_summary_card_matches_the_anomaly_table_for_every_municipality(self):
        for institution in ALL_INSTITUTIONS:
            with self.subTest(institution=institution):
                self.reset(institution)
                card = self.card_value()
                run_dashboard(self.app, {
                    "dashboard_active_page": nav.PAGE_SPENDING, "dashboard_gasto_page": nav.SPENDING_ANOMALIES,
                })
                self.clean()
                shown = [m.value for m in self.app.metric if m.label == "Anomalías de plazo detectadas"]
                if shown:
                    self.assertEqual(card, int(shown[0].replace(",", "")))
                else:  # fewer than 10 durations: the card says so and no figure is invented
                    self.assertIsNone(card)
                    self.reset(institution)
                    self.assertIn("Plazos no evaluados", "\n".join(i.value for i in self.app.info))

    def test_card_opens_the_filtered_list_keeping_the_municipality(self):
        card = self.card_value()
        self.assertGreater(card, 0)
        self.app.button(key="drill_open_duration_atypical").click()
        run_dashboard(self.app)
        self.clean()
        state = self.app.session_state
        self.assertEqual(state["dashboard_active_page"], nav.PAGE_DURATION)
        self.assertEqual(state["dashboard_institution"], INSTITUTION)
        self.assertTrue(state[self.dr.ONLY_KEY])
        text = self.text()
        self.assertIn("Solo procesos con plazo atípico", text)
        self.assertIn(f"<strong>{card:,}</strong> registros", text)
        table = self.table()
        self.assertEqual(len(table), card)
        atypical = {self.dr.label(k) for k in self.dr.ATYPICAL}
        self.assertLessEqual(set(table["Clasificación del plazo"]), atypical)
        self.assertEqual(table["Duración (días)"].tolist(), sorted(table["Duración (días)"], reverse=True))

    def test_clear_and_back_actions(self):
        self.app.button(key="drill_open_duration_atypical").click()
        run_dashboard(self.app)
        total = len(self.table())
        self.app.button(key="drill_clear").click()
        run_dashboard(self.app)
        self.clean()
        self.assertEqual(self.app.session_state["dashboard_active_page"], nav.PAGE_DURATION)
        self.assertFalse(self.app.session_state[self.dr.ONLY_KEY])
        self.assertGreater(len(self.table()), total)
        run_dashboard(self.app, {"dashboard_active_page": nav.PAGE_SUMMARY})
        self.app.button(key="drill_open_duration_atypical").click()
        run_dashboard(self.app)
        self.app.button(key="drill_back").click()
        run_dashboard(self.app)
        self.assertEqual(self.app.session_state["dashboard_active_page"], nav.PAGE_SUMMARY)
        self.assertEqual(self.app.session_state["dashboard_institution"], INSTITUTION)

    def test_table_shows_duration_dates_reference_and_every_class(self):
        self.duration_page()
        table = self.table()
        for column in ("Procedimiento", "Duración (días)", "Fecha inicial (publicación)",
                       "Fecha final (adjudicación en firme)", "Comparación con la referencia",
                       "Criterio aplicado", "Plazo publicación–cierre (días)", "Vigencia del contrato (días)"):
            self.assertIn(column, table.columns)
        labels = set(table["Clasificación del plazo"])
        self.assertTrue(labels <= {self.dr.label(k) for k in self.dr.CLASSES})
        for key in self.dr.CLASSES:  # the counters add up to the universe shown in the table
            self.assertIn(f"{self.dr.label(key)}", " ".join(m.label for m in self.app.metric))
        total = sum(int(m.value.replace(",", "")) for m in self.app.metric
                    if m.label in {self.dr.label(k) for k in self.dr.CLASSES})
        self.assertGreaterEqual(total, len(table))  # counters cover every process, the table those with a duration

    def test_filters_sort_and_empty_state(self):
        self.duration_page()
        total = len(self.table())
        self.app.toggle(key=self.dr.ONLY_KEY).set_value(True)
        run_dashboard(self.app)
        self.clean()
        atypical = len(self.table())
        self.assertLess(atypical, total)
        self.assertIn("Filtros activos", self.text())
        self.app.selectbox(key=self.dr.SORT_KEY).set_value("Menor duración primero")
        run_dashboard(self.app)
        days = self.table()["Duración (días)"].dropna().tolist()
        self.assertEqual(days, sorted(days))
        within = self.dr.label(self.dr.WITHIN)
        self.app.multiselect(key=self.dr.CLASSES_KEY).set_value([within])
        run_dashboard(self.app)
        self.clean()
        self.assertIn("Ningún proceso coincide", "\n".join(i.value for i in self.app.info))
        self.app.button(key="dur_filters_clear").click()
        run_dashboard(self.app)
        self.clean()
        self.assertEqual(len(self.table()), total)

    def test_expediente_opens_from_the_table_with_the_plazo_reading(self):
        self.duration_page()
        self.app.toggle(key=self.dr.ONLY_KEY).set_value(True)  # short lists get the keyboard selector
        run_dashboard(self.app)
        self.clean()
        self.app.button(key="duration_open").click()
        run_dashboard(self.app)
        self.clean()
        self.assertEqual(len(self.app.get("dialog")), 1)
        text = self.text()
        for fragment in ("Plazo del proceso", "Clasificación del plazo", "Comparación con la referencia",
                         "Criterio aplicado", "Indicador analítico en días enteros"):
            self.assertIn(fragment, text)
        self.assertEqual(self.app.session_state["dashboard_institution"], INSTITUTION)
        self.assertEqual(self.app.session_state["dashboard_active_page"], nav.PAGE_DURATION)


if __name__ == "__main__":
    unittest.main()
