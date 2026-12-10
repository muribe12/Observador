"""Accessibility regression tests (WCAG 2.2 AA) that run with the current AppTest architecture.

The browser audit (axe-core) lives in ``validate_accessibility.py``; these tests cover what can be
verified without a browser: contrast of the design tokens, the runtime fixes, names and labels of
widgets, table markup and information that must not depend on color alone.
"""

from pathlib import Path
import re
import sys
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
GLOSSARY = "📖 Glosario"


def _mods():
    sys.path.append(str(APP_DIR))
    import accessibility
    import anomaly_explainer
    import anomaly_rules
    import data_provenance
    import duration_review
    import procedure_detail
    import reading_card
    return accessibility, anomaly_explainer, anomaly_rules, data_provenance, duration_review, procedure_detail, reading_card


def luminance(hex_color: str) -> float:
    channels = [int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(foreground: str, background: str) -> float:
    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def css_tokens() -> dict[str, str]:
    source = (APP_DIR / "streamlit_app.py").read_text(encoding="utf-8")
    return {name: value.upper() for name, value in re.findall(r"--(obs-[a-z-]+):\s*(#[0-9A-Fa-f]{6})", source)}


class ContrastTests(unittest.TestCase):
    def test_text_tokens_meet_aa_on_every_surface_they_are_used_on(self):
        tokens = css_tokens()
        surfaces = ("obs-canvas", "obs-card", "obs-primary-soft")
        for text in ("obs-text", "obs-muted"):
            for surface in surfaces:
                with self.subTest(text=text, surface=surface):
                    self.assertGreaterEqual(contrast(tokens[text], tokens[surface]), 4.5)
        self.assertGreaterEqual(contrast(tokens["obs-primary-dark"], tokens["obs-primary-soft"]), 4.5)
        self.assertGreaterEqual(contrast(tokens["obs-primary-dark"], tokens["obs-card"]), 4.5)

    def test_focus_indicator_has_enough_contrast_on_all_surfaces(self):
        tokens = css_tokens()
        for surface in ("obs-canvas", "obs-card", "obs-primary-soft"):
            self.assertGreaterEqual(contrast(tokens["obs-primary-dark"], tokens[surface]), 3.0)

    def test_stylesheet_has_skip_link_visible_focus_and_readable_captions(self):
        source = (APP_DIR / "streamlit_app.py").read_text(encoding="utf-8")
        for fragment in (".obs-skip-link:focus", ":focus-visible", "outline: 3px solid",
                         '[data-testid="stCaptionContainer"]', "scroll-margin-top", ".obs-sr-only"):
            self.assertIn(fragment, source)
        self.assertNotIn("outline: none", source.replace("#obs-main:focus { outline: none; }", ""))


class RuntimeScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.acc = _mods()[0]
        cls.script = cls.acc.runtime_script()

    def test_placeholders_are_filled_and_nothing_is_fetched(self):
        self.assertIsNone(re.search(r"__[A-Z_]+__", self.script))
        for forbidden in ("fetch(", "XMLHttpRequest", "eval(", "document.write", "innerHTML"):
            self.assertNotIn(forbidden, self.script)

    def test_every_documented_fix_is_implemented(self):
        markers = {
            "icons_hidden": "stIconMaterial", "icon_only_buttons_named": "ICON_LABELS",
            "labels_in_spanish": "TRANSLATIONS", "sidebar_landmark": "complementary",
            "main_landmark": "'role', 'main'", "skip_link": "obs-skip-link", "heading_order": "aria-level",
            "dialog_named": "[role=\"dialog\"]", "empty_column_headers": "columnheader",
            "popover_aria": "aria-haspopup", "status_regions": "stSpinner", "chart_names": "stPlotlyChart",
        }
        self.assertEqual(set(markers), set(self.acc.FIXES))
        for fix, marker in markers.items():
            self.assertIn(marker, self.script, fix)

    def test_translations_are_spanish_and_cover_known_english_labels(self):
        for english in ("Link to heading", "Clear value", "Clear all", "Main menu", "Zoom in", "Reset axes"):
            self.assertIn(english, self.acc.TRANSLATIONS)
        for spanish in self.acc.TRANSLATIONS.values():
            self.assertNotEqual(spanish, "")
        self.assertEqual(self.acc.SKIP_LABEL, "Saltar al contenido principal")
        self.assertIn("keyboard_double_arrow_right", self.acc.ICON_ONLY_LABELS)


class MarkupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.acc, cls.explainer, cls.rules, cls.prov, cls.dur, cls.detail, cls.card) = _mods()

    def assert_accessible_table(self, html):
        self.assertIn("<caption>", html)
        self.assertIn('<th scope="col">', html)
        for region in re.findall(r"<div[^>]*role=\"region\"[^>]*>", html):
            self.assertIn("aria-label=", region)
            if "scroll" in region:
                self.assertIn('tabindex="0"', region)

    def test_explanation_panel_labels_are_unique_per_kind_and_tables_are_semantic(self):
        signal_amount = self.rules.amount_signals(9e9, "T", 1e6, 1e5, 1e7, 1e6, 1e5)
        signal_days = self.rules.duration_signals(400, "T", 20, 5, 1e6, 20, 5, 2)
        a = self.explainer.explanation_html([("x", "y")], signal_amount)
        d = self.explainer.explanation_html([("x", "y")], signal_days)
        labels = re.findall(r'aria-label="([^"]+)"', a) + re.findall(r'aria-label="([^"]+)"', d)
        self.assertEqual(len(labels), len(set(labels)))
        for html in (a, d):
            self.assert_accessible_table(html)
            self.assertIn("no es una confirmación de irregularidad", html)

    def test_detail_and_provenance_tables_have_captions_and_scoped_headers(self):
        html = self.detail.table_html("Contratos registrados", [{"Contrato": "C1", "Vigencia": None}])
        self.assert_accessible_table(html)
        info = self.prov.Info("adjudicaciones", None, "No disponible", "", None, 1, True)
        self.assert_accessible_table(self.prov._table([info]))
        self.assertIn('<th scope="row">', self.prov._table([info]))

    def test_external_links_are_safe_and_named(self):
        info = self.prov.Info("nexus", None, "No disponible", "", None, 1, True)
        html = self.prov._table([info])
        for anchor in re.findall(r"<a [^>]*>[^<]*</a>", html):
            self.assertIn('rel="noopener noreferrer"', anchor)
            self.assertRegex(anchor, r">[^<]+</a>")

    def test_attention_levels_never_depend_on_color_alone(self):
        for level, (shape, text, _) in self.card.LEVELS.items():
            html = self.card.card_html("T", "1", "d", level)
            self.assertIn(text, html)
            self.assertIn(f'aria-hidden="true">{shape}</span>', html)
        for key in self.dur.CLASSES:
            icon, name, _ = self.dur.CLASSES[key]
            self.assertTrue(icon and name)  # shape + words in every table cell and counter
        self.assertEqual(len({self.dur.CLASSES[k][0] for k in self.dur.CLASSES}), len(self.dur.CLASSES))

    def test_description_lists_for_record_fields(self):
        item = self.detail.Item("Fecha", "2025-01-01", "SICOP")
        html = self.detail.items_html("Fechas", [item])
        self.assertRegex(html, r"<dl>.*<dt>Fecha</dt><dd>")
        self.assertIn("<h4>", html)

    def test_validator_covers_every_main_view(self):
        sys.path.append(str(APP_DIR))
        import validate_accessibility
        tabs = {tab for _, tab, _ in validate_accessibility.ROUTES}
        for page in (nav.PAGE_SUMMARY, nav.PAGE_BUDGET, nav.PAGE_SPENDING, nav.PAGE_LEGAL_CONTEXT,
                     nav.PAGE_DURATION, nav.PAGE_OPEN_STAGES, nav.PAGE_LEGAL_LINKS, GLOSSARY):
            self.assertIn(page, tabs)


class WidgetNameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([e.message for e in cls.app.exception])

    def use(self, page, **extra):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        run_dashboard(self.app, {"dashboard_active_page": page, **extra})
        self.assertEqual([e.message for e in self.app.exception], [])

    def widgets(self):
        found = []
        for kind in ("button", "toggle", "selectbox", "multiselect", "text_input", "checkbox", "slider",
                     "radio", "number_input"):
            found += [(kind, item) for item in getattr(self.app, kind)]
        return found

    def test_every_control_in_every_view_has_a_textual_label(self):
        views = [
            (nav.PAGE_SUMMARY, {}), (nav.PAGE_BUDGET, {}), (nav.PAGE_LEGAL_CONTEXT, {}), (nav.PAGE_DURATION, {}),
            (nav.PAGE_OPEN_STAGES, {}), (nav.PAGE_LEGAL_LINKS, {}), (GLOSSARY, {}),
        ] + [(nav.PAGE_SPENDING, {"dashboard_gasto_page": view}) for view in (
            nav.SPENDING_AWARDS, nav.SPENDING_ANOMALIES, nav.SPENDING_SUPPLIERS)]
        for page, extra in views:
            self.use(page, **extra)
            for kind, widget in self.widgets():
                with self.subTest(page=page, extra=extra, kind=kind, key=widget.key):
                    label = (widget.label or "").strip()
                    self.assertRegex(label, r"[A-Za-zÁÉÍÓÚÜáéíóúüñÑ]", f"{kind} without textual label")

    def test_reading_card_and_filter_status_are_exposed_as_named_groups_and_status(self):
        self.use(nav.PAGE_SUMMARY)
        text = "\n".join(m.value for m in self.app.markdown)
        self.assertIn('role="group" aria-label="Procesos con plazo atípico"', text)
        html = "\n".join(item.proto.body for item in self.app.get("html"))
        self.assertIn('aria-label="Contexto del análisis"', html)
        self.assertIn('class="obs-analysis-period" role="status"', html)
        self.assertIn('role="note" aria-label="Aviso legal"', text)
        self.assertIn('role="note" aria-label="Fuentes de los datos y aviso"', text)

    def test_empty_and_filtered_states_are_announced_with_text(self):
        self.use(nav.PAGE_DURATION)
        toggle = self.app.toggle(key="dur_only_atypical")
        toggle.set_value(True)
        run_dashboard(self.app)
        self.app.multiselect(key="dur_classes").set_value(["● Dentro del rango"])
        run_dashboard(self.app)
        self.assertIn("Ningún proceso coincide", "\n".join(i.value for i in self.app.info))
        self.assertIn('role="status"', "\n".join(m.value for m in self.app.markdown))

    def test_stage_buttons_mark_the_active_stage_with_text(self):
        self.use(nav.PAGE_OPEN_STAGES, dashboard_etapas_page="📢 Sin Adjudicar")
        labels = [b.label for b in self.app.button if b.key and "stage" in b.key]
        self.assertTrue(labels)
        self.assertTrue(any("✔" in label for label in labels), "active stage must carry a non-color marker")


if __name__ == "__main__":
    unittest.main()
