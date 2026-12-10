"""Presentation-only regression checks for shared dashboard layouts."""

import json
import sys
import unittest

import plotly.graph_objects as go
from streamlit.testing.v1 import AppTest

from .dashboard_presentation import style_dashboard_figure, wrap_chart_label
from .test_dashboard_assistant_app import APP, run_dashboard


class DashboardLayoutTests(unittest.TestCase):
    def test_wrapping_keeps_all_words_and_existing_breaks(self):
        label = "TRANSFERENCIAS CORRIENTES AL SECTOR PUBLICO"
        wrapped = wrap_chart_label(label, 18)
        self.assertEqual(wrapped.replace("<br>", " "), label)
        self.assertIn("<br>", wrapped)
        self.assertEqual(wrap_chart_label("Primero<br>Segundo"), "Primero<br>Segundo")

    def test_missing_title_is_explicitly_empty(self):
        figure = go.Figure(go.Indicator(mode="number", value=12))
        style_dashboard_figure(figure)
        self.assertEqual(figure.layout.title.text, "")
        self.assertEqual(figure.data[0].value, 12)

    def test_compact_gauges_keep_a_readable_plot_area(self):
        figure = go.Figure(go.Indicator(mode="gauge+number", value=62.7))
        figure.update_layout(height=145, margin=dict(l=4, r=4, t=30, b=10))
        style_dashboard_figure(figure)
        self.assertGreaterEqual(
            figure.layout.height - figure.layout.margin.t - figure.layout.margin.b, 130
        )
        self.assertEqual(figure.data[0].value, 62.7)
        first = figure.to_json()
        style_dashboard_figure(figure)
        self.assertEqual(figure.to_json(), first)

    def test_outside_bar_values_are_not_axis_clipped(self):
        figure = go.Figure(go.Bar(x=[1049], y=["Etapa"], orientation="h",
                                 text=[1049], textposition="outside"))
        style_dashboard_figure(figure)
        self.assertFalse(figure.data[0].cliponaxis)
        self.assertGreaterEqual(figure.layout.margin.r, 64)
        self.assertEqual(tuple(figure.data[0].text), ("1049",))

    def test_numeric_data_ranges_and_reference_lines_are_unchanged(self):
        label = "Proveedor con un nombre completo extenso"
        figure = go.Figure(go.Bar(
            x=[120, 450], y=[label, "Otro"], orientation="h",
            customdata=[["p1"], ["p2"]], hovertemplate="%{y}: %{x}",
        ))
        figure.update_xaxes(range=[0, 500])
        figure.update_layout(height=520, showlegend=False)
        figure.add_hline(y=250, line_color="red")
        trace = figure.data[0].to_plotly_json()
        shapes = tuple(shape.to_plotly_json() for shape in figure.layout.shapes)
        style_dashboard_figure(figure)
        for field in ("x", "y", "orientation", "customdata", "hovertemplate"):
            self.assertEqual(figure.data[0].to_plotly_json()[field], trace[field])
        self.assertEqual(tuple(shape.to_plotly_json() for shape in figure.layout.shapes), shapes)
        self.assertEqual(figure.layout.xaxis.range, (0, 500))
        self.assertEqual(figure.layout.height, 520)
        self.assertFalse(figure.layout.showlegend)
        self.assertEqual(figure.layout.yaxis.labelalias[label].replace("<br>", " "), label)

    def test_shared_styles_are_idempotent(self):
        figure = go.Figure(go.Scatter(x=[1, 2], y=[3, 5], name="Serie"))
        figure.update_layout(title="Distribucion anual de procedimientos de contratacion municipal")
        style_dashboard_figure(figure)
        first = figure.to_json()
        style_dashboard_figure(figure)
        self.assertEqual(figure.to_json(), first)

    def test_real_supplier_facets_have_independent_readable_rows(self):
        sys.path.append(str(APP.parent))
        app = AppTest.from_file(str(APP), default_timeout=120).run()
        run_dashboard(app, {
            "dashboard_active_page": "💰 Gasto", "dashboard_gasto_page": "🔎 Proveedores",
        })
        self.assertFalse(app.exception)
        figures = [json.loads(chart.proto.spec) for chart in app.get("plotly_chart")]
        figure = next(item for item in figures
                      if item["layout"].get("title", {}).get("text", "").startswith("Top 5 Proveedores por Categoría"))
        layout = figure["layout"]
        drawing_height = layout["height"] - layout["margin"]["t"] - layout["margin"]["b"]
        for trace in figure["data"]:
            self.assertLessEqual(len(trace["y"]), 5)
            axis = layout["yaxis" + trace.get("yaxis", "y")[1:]]
            self.assertIsNone(axis.get("matches"))
            label_lines = max(wrap_chart_label(label, 20).count("<br>") + 1 for label in trace["y"])
            self.assertGreaterEqual(
                (axis["domain"][1] - axis["domain"][0]) * drawing_height,
                len(trace["y"]) * label_lines * 15,
            )


if __name__ == "__main__":
    unittest.main()
