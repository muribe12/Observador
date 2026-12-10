"""Reading cards must show exactly the values the original visualizations show."""

import json
from pathlib import Path
import re
import sys
import unittest

from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

HOME = nav.PAGE_SUMMARY
INSTITUTIONS = (
    "Municipalidad de Montes de Oca (3014042053)",
    "Municipalidad de San José (3014042058)",
    "Municipalidad de Belén (3014042090)",
)
JARGON = ("desviación", "percentil", "correlación", "distribución", "outlier", "σ")


def _reading_card():
    sys.path.append(str(Path(APP).parent))
    import reading_card
    return reading_card


class CardComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc = _reading_card()

    def test_level_is_text_plus_shape_never_color_only(self):
        self.assertEqual(self.rc.level_badge("ALTO"), ("▲", "Atención alta", "high"))
        self.assertEqual(self.rc.level_badge("MEDIO")[1], "Atención media")
        self.assertEqual(self.rc.level_badge("BAJO")[1], "Atención baja")
        self.assertIsNone(self.rc.level_badge(None))
        self.assertIsNone(self.rc.level_badge("otro"))

    def test_card_has_title_value_description_and_level(self):
        html = self.rc.card_html("Título", "5.5%", "Una oración.", "MEDIO", "ref", "16 de 290")
        for text in ("Título", "5.5%", "Una oración.", "Atención media", "ref", "16 de 290", 'role="group"'):
            self.assertIn(text, html)

    def test_card_without_level_or_comparison_omits_them(self):
        html = self.rc.card_html("T", "1", "D")
        self.assertNotIn("Atención", html)
        self.assertNotIn("Referencia", html)
        self.assertIn("obs-card--none", html)

    def test_card_escapes_content(self):
        html = self.rc.card_html("<b>x</b>", "1", "<script>alert(1)</script>")
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>", html)

    def test_visible_card_text_avoids_statistical_jargon(self):
        sources = [
            Path(APP).read_text(encoding="utf-8"),
        ]
        text = sources[0]
        calls = re.findall(r"render_reading_card\((.*?)\n\s*\)\n", text, flags=re.S)
        self.assertGreaterEqual(len(calls), 5)
        for call in calls:
            strings = re.findall(r'"([^"]+)"', call)
            # Arguments in order: key, title, value, description, definition, ...
            visible = [s for s in strings[1:] if not s.startswith("Una adjudicación")]
            for value in visible[:3]:
                for word in JARGON:
                    self.assertNotIn(word, value.lower(), value)


class CardValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(Path(APP).parent))
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def use(self, institution, page=HOME, **extra):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": institution, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {"dashboard_active_page": page, **extra})
        self.assertEqual([e.message for e in self.app.exception], [])

    def cards(self):
        cards = {}
        for markdown in self.app.markdown:
            if 'class="obs-card ' not in markdown.value:
                continue
            html = markdown.value
            title = re.search(r'obs-card-title">([^<]+)<', html)[1]
            cards[title] = {
                "value": re.search(r'obs-card-value">([^<]+)<', html)[1],
                "detail": (re.search(r'obs-card-detail">([^<]+)<', html) or [None, None])[1],
                "level": (re.search(r'obs-card-level"><span[^>]*>[^<]*</span> ([^<]+)<', html) or [None, None])[1],
            }
        return cards

    def gauge_values(self):
        values = []
        for chart in self.app.get("plotly_chart"):
            data = json.loads(chart.proto.spec)["data"]
            if data and data[0].get("type") == "indicator":
                values.append(data[0]["value"])
        return values

    def metric(self, label):
        return next(m.value for m in self.app.metric if m.label == label)

    def test_summary_cards_match_original_gauges_and_metrics(self):
        for institution in INSTITUTIONS:
            with self.subTest(institution=institution):
                self.use(institution)
                cards = self.cards()
                gauges = self.gauge_values()
                self.assertEqual(len(gauges), 3)
                conc, anom, backlog = gauges
                self.assertEqual(cards["Gasto concentrado en pocos proveedores"]["value"], f"{conc:.1f}%")
                self.assertEqual(cards["Adjudicaciones con montos fuera de lo habitual"]["value"], f"{anom:.1f}%")
                self.assertEqual(cards["Procedimientos esperando ofertas"]["value"], f"{backlog:.1f}%")
                # Counts shown in the cards are the same figures as the executive metrics.
                anomaly_card = cards["Adjudicaciones con montos fuera de lo habitual"]
                self.assertTrue(anomaly_card["detail"].startswith(f"{self.metric('🚨 Anomalías')} de "))
                backlog_detail = cards["Procedimientos esperando ofertas"]["detail"]
                self.assertTrue(backlog_detail.startswith(f"{self.metric('📢 Recepción de ofertas')} de "))

    def test_attention_levels_follow_the_existing_thresholds(self):
        self.use(INSTITUTIONS[0])
        cards = self.cards()
        conc, anom, backlog = self.gauge_values()

        def level(value, warn, critical):
            return "Atención alta" if value >= critical else "Atención media" if value >= warn else "Atención baja"

        self.assertEqual(cards["Gasto concentrado en pocos proveedores"]["level"], level(conc, 45, 60))
        self.assertEqual(cards["Adjudicaciones con montos fuera de lo habitual"]["level"], level(anom, 5, 10))
        self.assertEqual(cards["Procedimientos esperando ofertas"]["level"], level(backlog, 30, 50))

    def test_original_gauges_are_still_available_for_detail(self):
        self.use(INSTITUTIONS[0])
        self.assertEqual(len(self.gauge_values()), 3)
        self.assertGreaterEqual(len([e for e in self.app.expander if e.label == "Ver gráfico de apoyo"]), 3)

    def test_anomaly_views_cards_match_their_metrics_and_keep_charts(self):
        for institution in INSTITUTIONS[:2]:
            with self.subTest(institution=institution):
                self.use(
                    institution, nav.PAGE_SPENDING, dashboard_gasto_page=nav.SPENDING_ANOMALIES,
                )
                cards = self.cards()
                self.assertEqual(
                    cards["Adjudicaciones con montos fuera de lo habitual"]["value"],
                    self.metric("Anomalías detectadas"),
                )
                self.assertEqual(
                    cards["Procesos con duración atípica"]["value"],
                    self.metric("Anomalías de plazo detectadas"),
                )
                labels = [e.label for e in self.app.expander]
                for expected in (
                    "Ver gráfico: monto de cada adjudicación en el tiempo",
                    "Ver gráfico: plazo y monto de cada proceso",
                    "Ver gráfico: duración habitual por tipo de procedimiento",
                ):
                    self.assertIn(expected, labels)
                self.assertGreaterEqual(len(self.app.get("plotly_chart")), 3)

    def test_reading_text_in_anomaly_view_has_no_unexplained_jargon(self):
        self.use(INSTITUTIONS[0], nav.PAGE_SPENDING, dashboard_gasto_page=nav.SPENDING_ANOMALIES)
        captions = " ".join(c.value for c in self.app.caption).lower()
        for word in ("outlier", "2σ global", "umbral 2σ:"):
            self.assertNotIn(word, captions)


if __name__ == "__main__":
    unittest.main()
