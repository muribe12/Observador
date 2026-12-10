"""Anomaly explanations: same flags as before, now with the values behind each one."""

from pathlib import Path
import re
import sys
import unittest

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from . import dashboard_navigation as nav
from .test_dashboard_assistant_app import APP, run_dashboard

APP_DIR = Path(APP).parent
INSTITUTION = "Municipalidad de Montes de Oca (3014042053)"
FORBIDDEN = ("corrupción", "fraude", "culpable", "delito", "sanción")


def _modules():
    sys.path.append(str(APP_DIR))
    import anomaly_explainer
    import anomaly_rules
    from dashboard_presentation import fmt_crc
    return anomaly_rules, anomaly_explainer, fmt_crc


def legacy_amount_reasons(frame, amount_col, fmt_crc):
    """Verbatim copy of the loop that existed before the rules were moved to anomaly_rules."""
    mean_amt = frame[amount_col].mean()
    std_amt = frame[amount_col].std()
    threshold_high = mean_amt + 2 * std_amt
    type_stats = frame.groupby("tipo procedimiento")[amount_col].agg(["mean", "std"]).reset_index()
    type_stats.columns = ["tipo procedimiento", "type_mean", "type_std"]
    frame = frame.merge(type_stats, on="tipo procedimiento", how="left")
    frame["type_std"] = frame["type_std"].fillna(0)
    flags = []
    for _, row in frame.iterrows():
        reasons = []
        amt = row[amount_col]
        if amt > threshold_high:
            reasons.append(f"Monto excede 2σ global (>{fmt_crc(threshold_high)})")
        if row["type_std"] > 0 and amt > row["type_mean"] + 2 * row["type_std"]:
            reasons.append(f"Monto excede 2σ para {row['tipo procedimiento']}")
        if row["type_std"] > 0 and amt < row["type_mean"] - 1.5 * row["type_std"] and amt > 0:
            reasons.append("Monto inusualmente bajo para su tipo")
        flags.append(" | ".join(reasons) if reasons else "")
    return flags


def legacy_duration_reasons(frame):
    plazo_anom = frame[
        frame["plazo_proceso_dias"].notna() & (frame["plazo_proceso_dias"] > 0)
    ].copy()
    stats = (
        plazo_anom.groupby("tipo procedimiento")["plazo_proceso_dias"]
        .agg(["mean", "std", "median"]).reset_index()
    )
    stats.columns = ["tipo procedimiento", "plazo_mean", "plazo_std", "plazo_median"]
    plazo_anom = plazo_anom.merge(stats, on="tipo procedimiento", how="left")
    plazo_anom["plazo_std"] = plazo_anom["plazo_std"].fillna(0)
    global_mean = plazo_anom["plazo_proceso_dias"].mean()
    global_std = plazo_anom["plazo_proceso_dias"].std()
    flags = []
    for _, row in plazo_anom.iterrows():
        reasons = []
        d = row["plazo_proceso_dias"]
        if d > global_mean + 2 * global_std:
            reasons.append(f"Plazo excede 2σ global (>{global_mean + 2*global_std:.0f} días)")
        if row["plazo_std"] > 0 and d > row["plazo_mean"] + 2 * row["plazo_std"]:
            reasons.append(f"Plazo excede 2σ para {row['tipo procedimiento']}")
        if row["plazo_std"] > 0 and d < row["plazo_mean"] - 1.5 * row["plazo_std"] and d > 0:
            reasons.append("Plazo inusualmente corto para su tipo")
        if d <= 3 and row["monto_total_crc"] > global_mean:
            reasons.append(f"Adjudicado en {d:.0f} días con monto alto")
        v = row.get("ventana_ofertas_dias")
        if pd.notna(v) and v > 0 and d > 0 and v / d > 0.9:
            reasons.append("Ventana de ofertas ≈ plazo total (adjudicación casi inmediata)")
        flags.append(" | ".join(reasons) if reasons else "")
    return flags


def synthetic_procedures(rows=600, seed=7):
    rng = np.random.default_rng(seed)
    types = ["Licitación A", "Licitación B", "Directa", "Única"]
    frame = pd.DataFrame({
        "número de procedimiento": [f"2025LD-{i:06d}-0000000001" for i in range(rows)],
        "tipo procedimiento": rng.choice(types, rows),
        "monto_total_crc": np.round(rng.lognormal(16, 1.6, rows)),
        "plazo_proceso_dias": rng.integers(0, 150, rows).astype(float),
        "ventana_ofertas_dias": rng.integers(0, 150, rows).astype(float),
        "descripción": "x", "proveedores": "p", "fecha_adj": pd.Timestamp("2025-01-01"),
    })
    frame.loc[frame.sample(30, random_state=1).index, "plazo_proceso_dias"] = rng.integers(1, 4, 30)
    frame.loc[frame.sample(6, random_state=3).index, "plazo_proceso_dias"] = 3000.0
    frame.loc[frame.sample(20, random_state=2).index, "ventana_ofertas_dias"] = np.nan
    frame.loc[frame["tipo procedimiento"] == "Única", "monto_total_crc"] = 5_000_000.0
    frame.loc[frame["tipo procedimiento"] == "Única", "plazo_proceso_dias"] = 20.0
    return frame


class RuleEquivalenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules, cls.explainer, fmt = _modules()
        cls.fmt_crc = staticmethod(fmt)
        cls.frame = synthetic_procedures()

    def test_amount_flags_are_identical_to_the_original_loop(self):
        context = self.rules.amount_context(self.frame, "monto_total_crc")
        new = [self.rules.legacy_text(s) for s in self.rules.flag_amounts(context, "monto_total_crc")]
        positive = self.frame[self.frame["monto_total_crc"].fillna(0) > 0].copy()
        old = legacy_amount_reasons(positive, "monto_total_crc", self.fmt_crc)
        self.assertEqual(new, old)
        self.assertGreater(sum(1 for text in old if text), 10)

    def test_duration_flags_are_identical_to_the_original_loop(self):
        context = self.rules.duration_context(self.frame)
        new = [self.rules.legacy_text(s) for s in self.rules.flag_durations(context)]
        old = legacy_duration_reasons(self.frame)
        self.assertEqual(new, old)
        joined = " ".join(old)
        for fragment in ("global", "para", "con monto alto", "casi inmediata"):
            self.assertIn(fragment, joined)

    def test_small_samples_are_not_evaluated(self):
        small = self.frame.head(9)
        self.assertIsNone(self.rules.amount_context(small, "monto_total_crc"))
        self.assertIsNone(self.rules.duration_context(small))


class SignalContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules, cls.explainer, cls.fmt_crc = _modules()
        frame = synthetic_procedures()
        context = cls.rules.amount_context(frame, "monto_total_crc")
        flags = cls.rules.flag_amounts(context, "monto_total_crc")
        cls.monto = next(s for s in flags if s)
        dctx = cls.rules.duration_context(frame)
        cls.plazo = [s for sig in cls.rules.flag_durations(dctx) for s in sig]

    def test_every_signal_reports_value_reference_and_rule(self):
        for signal in [*self.monto, *self.plazo]:
            with self.subTest(code=signal.code):
                for text in (signal.title, signal.factor, signal.observed, signal.reference, signal.rule):
                    self.assertTrue(text.strip())
                self.assertIn(signal.kind, ("monto", "plazo"))

    def test_statistical_term_is_explained_where_used(self):
        for signal in [*self.monto, *self.plazo]:
            if "desviación" in signal.rule:
                self.assertIn("medida de cuánto suelen variar", signal.rule)

    def test_questionable_rule_carries_a_validation_note(self):
        rapid = [s for s in self.plazo if s.code == "adjudicacion_rapida"]
        self.assertTrue(rapid)
        self.assertTrue(all(s.validation_note for s in rapid))
        others = [s for s in self.plazo if s.code != "adjudicacion_rapida"]
        self.assertTrue(all(s.validation_note is None for s in others))

    def test_panel_is_neutral_and_does_not_simulate_missing_fields(self):
        html = self.explainer.explanation_html([("Procedimiento", "X")], self.monto)
        text = html.lower().replace(self.rules.ALERT_NOTE.lower(), "")
        for word in FORBIDDEN:
            self.assertNotIn(word, text)
        self.assertIn("no es una confirmación de irregularidad", html)
        self.assertIn("Este registro fue señalado porque", html)
        self.assertIn("No disponible", html)  # normative basis
        self.assertIn("No definido para cada registro", html)  # attention level
        for header in ("Tipo de anomalía", "Factor", "Valor observado", "Referencia", "Regla aplicada"):
            self.assertIn(f'<th scope="col">{header}</th>', html)

    def test_panel_escapes_record_values(self):
        html = self.explainer.explanation_html([("Descripción", "<script>x</script>")], self.monto)
        self.assertNotIn("<script>", html)

    def test_plain_explanation_precedes_collapsed_methodology_for_every_rule(self):
        signals = [
            *self.rules.amount_signals(1000, "Compra", 100, 10, 200, 100, 50),
            *self.rules.amount_signals(1, "Compra", 100, 10, 200, 100, 50),
            *self.rules.duration_signals(100, "Compra", 10, 2, 1000, 10, 2, 95),
            *self.rules.duration_signals(1, "Compra", 10, 2, 1000, 10, 2, 1),
        ]
        self.assertEqual(len({signal.code for signal in signals}), 8)
        for signal in signals:
            with self.subTest(code=signal.code):
                html = self.explainer.explanation_html(
                    [("Tipo de procedimiento", "Compra")], [signal],
                )
                plain = re.search(r'<ol class="obs-explain-simple">(.*?)</ol>', html, re.S).group(1)
                self.assertIn(signal.observed, plain)
                self.assertNotRegex(plain, r"desviación|σ|promedio")
                if "_tipo_" in signal.code:
                    self.assertIn("Compra", plain)
                if signal.validation_note:
                    self.assertIn("unidades distintas", plain)
                    self.assertNotIn(signal.reference, html)
                elif signal.code != "ventana_casi_total":
                    limit = signal.reference.partition(" (")[0]
                    self.assertIn(limit.removeprefix("mayor que ").removeprefix("menor que "), plain)
                self.assertIn("<details><summary>Detalles metodológicos avanzados</summary>", html)
                self.assertLess(html.index('class="obs-explain-simple"'), html.index("<details>"))

    def test_summary_columns(self):
        headline, observed, reference = self.explainer.primary_signal_columns(self.monto)
        self.assertEqual(observed, self.monto[0].observed)
        self.assertEqual(reference, self.monto[0].reference)
        self.assertTrue(headline.startswith(self.monto[0].title))
        self.assertEqual(self.explainer.primary_signal_columns([]), ("", "", ""))

    def test_invalid_monetary_reference_is_not_a_valid_limit_in_the_summary_table(self):
        rapid = next(s for s in self.plazo if s.code == "adjudicacion_rapida")
        headline, observed, reference = self.explainer.primary_signal_columns([rapid])
        self.assertIn("pendiente de validación", headline)
        self.assertEqual(observed, rapid.observed)
        self.assertNotEqual(reference, rapid.reference)
        self.assertIn("unidades incompatibles", reference)

    def test_procedure_lookup_uses_the_same_contexts(self):
        frame = synthetic_procedures()
        context = self.rules.amount_context(frame, "monto_total_crc")
        flagged = next(
            number for number, sig in zip(
                context.frame["número de procedimiento"], self.rules.flag_amounts(context, "monto_total_crc")
            ) if sig
        )
        result = self.rules.signals_for_procedure(frame, flagged)
        self.assertTrue(result["in_scope"])
        self.assertTrue(result["monto"]["signals"])
        missing = self.rules.signals_for_procedure(frame, "no-existe")
        self.assertFalse(missing["in_scope"])


class AnomalyAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.append(str(APP_DIR))
        cls.rules, cls.explainer, cls.fmt_crc = _modules()
        cls.app = AppTest.from_file(str(APP), default_timeout=180).run()
        if cls.app.exception:
            raise AssertionError([item.message for item in cls.app.exception])

    def setUp(self):
        self.app.session_state["_pending_saved_filters"] = {
            "institution": INSTITUTION, "years": [], "categories": [],
            "procedure_types": [], "include_unknown": True,
        }
        for key in ("anomaly_explain_monto", "anomaly_explain_plazo", "proc_lookup_input",
                    "procedure_dialog_open"):
            self.app.session_state.filtered_state.pop(key, None)
        run_dashboard(self.app, {
            "dashboard_active_page": nav.PAGE_SPENDING,
            "dashboard_gasto_page": nav.SPENDING_ANOMALIES,
        })
        self.assertEqual([e.message for e in self.app.exception], [])
        # Panels from previous tests live in session state; start every test with them closed.
        for kind in ("monto", "plazo"):
            close = [b for b in self.app.button if b.key == f"anomaly_explain_{kind}_close"]
            if close:
                close[0].click()
                run_dashboard(self.app)
        lookup = self.app.text_input(key="proc_lookup_input")
        if lookup.value:
            lookup.set_value("")
            run_dashboard(self.app)
        self.assertEqual(self.panels(), [])

    def table(self, marker):
        return next(d.value for d in self.app.dataframe if marker in d.value.columns)

    def panels(self):
        return [m.value for m in self.app.markdown if 'class="obs-explain"' in m.value]

    def click(self, key):
        self.app.button(key=key).click()
        run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])

    def test_tables_keep_their_rows_and_gain_explanation_columns(self):
        monto = self.table("Razón")
        for column in ("Anomalía detectada", "Valor observado", "Referencia", "Razón", "Procedimiento"):
            self.assertIn(column, monto.columns)
        metric = next(m.value for m in self.app.metric if m.label == "Anomalías detectadas")
        self.assertEqual(len(monto), int(metric.replace(",", "")))
        self.assertTrue((monto["Anomalía detectada"] != "").all())
        self.assertTrue((monto["Valor observado"] != "").all())

    def test_explain_button_opens_neutral_panel_for_the_chosen_record(self):
        self.assertEqual(self.panels(), [])
        monto = self.table("Razón")
        self.click("anomaly_explain_monto_button")
        panels = self.panels()
        self.assertEqual(len(panels), 1)
        panel = panels[0]
        selected = self.app.session_state["anomaly_explain_monto"]
        self.assertIn(selected, panel)
        self.assertIn("no es una confirmación de irregularidad", panel)
        row = monto[monto["Procedimiento"] == selected].iloc[0]
        self.assertIn(row["Valor observado"].replace("₡", "₡"), panel)

    def test_choosing_another_record_explains_that_one(self):
        select = next(s for s in self.app.selectbox if s.label == "Procedimiento señalado" and "monto" in s.key)
        other = select.options[1]
        select.select(other)
        run_dashboard(self.app)
        self.click("anomaly_explain_monto_button")
        number = other.split(" · ")[0]
        self.assertEqual(self.app.session_state["anomaly_explain_monto"], number)
        self.assertIn(number, self.panels()[0])

    def test_open_file_and_close_actions(self):
        self.click("anomaly_explain_monto_button")
        target = self.app.session_state["anomaly_explain_monto"]
        self.click("anomaly_explain_monto_close")
        self.assertEqual(self.panels(), [])
        self.click("anomaly_explain_monto_button")
        self.click("anomaly_explain_monto_open")
        self.assertEqual(self.app.session_state["proc_lookup_input"], target)
        self.assertTrue(self.app.session_state["procedure_dialog_open"])

    def test_duration_table_explains_with_observed_days(self):
        table = self.table("Plazo Proceso (días)")
        for column in ("Anomalía detectada", "Valor observado", "Referencia", "Razón"):
            self.assertIn(column, table.columns)
        self.click("anomaly_explain_plazo_button")
        panel = self.panels()[0]
        self.assertIn("Duración", panel)
        self.assertIn(self.app.session_state["anomaly_explain_plazo"], panel)

    def test_procedure_detail_shows_the_same_explanation(self):
        number = str(self.table("Razón").iloc[0]["Procedimiento"])
        self.app.text_input(key="proc_lookup_input").set_value(number)
        run_dashboard(self.app)
        self.assertEqual([e.message for e in self.app.exception], [])
        text = "\n".join(m.value for m in self.app.markdown)
        self.assertIn("Señales de anomalía estadística", text)
        self.assertIn(number, text)
        self.assertIn("Este registro fue señalado porque", text)


if __name__ == "__main__":
    unittest.main()
