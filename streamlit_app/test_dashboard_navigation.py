import ast
from pathlib import Path
import unittest


class DashboardNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name("streamlit_app.py")
        cls.tree = ast.parse(path.read_text(encoding="utf-8"))

    def tab_labels(self, target_name):
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Assign):
                continue
            if not any(
                isinstance(target, ast.Tuple)
                and any(
                    isinstance(item, ast.Name) and item.id == target_name
                    for item in target.elts
                )
                for target in node.targets
            ):
                continue
            labels = node.value.args[0]
            if isinstance(labels, ast.Name):
                labels = next(
                    item.value for item in self.tree.body
                    if isinstance(item, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == labels.id
                            for target in item.targets)
                )
            return ast.literal_eval(labels)
        self.fail(f"Tab assignment not found: {target_name}")

    def test_legal_tabs_preserve_non_ai_views(self):
        self.assertEqual(
            self.tab_labels("sub_laws"),
            [
                "📜 Leyes (SINALEVI)", "⚖️ Casos (Nexus)",
                "🔍 Informes (Contraloría)", "🔗 Correlaciones",
            ],
        )

    def test_main_tabs_are_preserved(self):
        self.assertEqual(
            self.tab_labels("tab_exec"),
            [
                "📌 Resumen Ejecutivo", "🏦 CGR Presupuesto", "💰 Gasto",
                "📊 Marco Legal y Contexto", "⏱️ Duración de Procesos",
                "📢 Adjudicaciones abiertas por etapa", "⚖️ Correlaciones Legales",
                "📖 Glosario",
            ],
        )

    def test_dashboard_has_no_external_model_provider_imports(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom):
                self.assertNotIn(node.module, {"openai", "dotenv"})
            elif isinstance(node, ast.Import):
                self.assertTrue(
                    all(alias.name not in {"openai", "dotenv"} for alias in node.names)
                )

    def test_main_tabs_track_active_context(self):
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr == "tabs":
                keywords = {kw.arg: kw.value for kw in node.keywords}
                if "key" in keywords and ast.literal_eval(keywords["key"]) == "dashboard_active_page":
                    self.assertEqual(ast.literal_eval(keywords["on_change"]), "rerun")
                    return
        self.fail("Main navigation does not publish active-page state")

    def test_assistant_launcher_is_below_quick_guide_in_same_column(self):
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.With):
                continue
            if not any(
                isinstance(item.context_expr, ast.Name) and item.context_expr.id == "_guide_col"
                for item in node.items
            ):
                continue
            guide_buttons = [
                call for call in ast.walk(node)
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and call.func.attr == "button" and call.args
                and isinstance(call.args[0], ast.Constant)
                and call.args[0].value == "Guía Rápida"
            ]
            launcher = next(
                statement for statement in node.body
                if isinstance(statement, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id == "_assistant_launcher"
                    for target in statement.targets
                )
            )
            self.assertTrue(guide_buttons)
            self.assertGreater(launcher.lineno, max(button.lineno for button in guide_buttons))
            return
        self.fail("Assistant launcher is not in the quick-guide column")


if __name__ == "__main__":
    unittest.main()
