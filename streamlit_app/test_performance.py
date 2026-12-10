"""Output-equivalence and cache-invalidation regressions for load optimizations."""

import ast
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import numpy as np
import pandas as pd
import streamlit as st

from .timeline_analysis import _parse_dates, parse_date
from .display_values import normalize_text_series
from .test_dashboard_assistant_app import APP, run_dashboard
from streamlit.testing.v1 import AppTest


def application_functions(*names):
    tree = ast.parse(APP.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {
        "__name__": __name__, "pd": pd, "st": st, "Path": Path,
        "DATA_DIR": APP.parent / "data",
        "normalize_text_series": normalize_text_series,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP), "exec"), namespace)
    return namespace


class TextAggregationTests(unittest.TestCase):
    def test_nulls_duplicates_empty_groups_and_order_are_equivalent(self):
        join = application_functions("_join_unique_text")["_join_unique_text"]
        frames = [
            pd.DataFrame({"key": ["b", "a", "a", "a", "b", "c", None],
                          "text": ["Z", "Y", "A", "A", None, None, "Ignored"]}),
            pd.DataFrame({"key": pd.Series(dtype="str"), "text": pd.Series(dtype="str")}),
            pd.DataFrame({"key": ["a", "b"], "text": [None, None]}),
            pd.DataFrame({"key": ["a", "b"], "text": [np.nan, np.nan]}),
        ]
        for frame in frames:
            with self.subTest(frame=frame.to_dict()):
                expected = frame.groupby("key")["text"].agg(
                    lambda values: " | ".join(sorted(values.dropna().unique()))
                )
                pd.testing.assert_series_equal(join(frame, "key", "text"), expected)

    def test_all_institution_supplier_snapshots_match_original_aggregation(self):
        join = application_functions("_join_unique_text")["_join_unique_text"]
        for path in sorted((APP.parent / "data").glob("*_adjudicatarios.parquet")):
            with self.subTest(source=path.name):
                frame = pd.read_parquet(path)
                for column in ("nombre proveedor", "cédula proveedor"):
                    expected = frame.groupby("número de procedimiento")[column].agg(
                        lambda values: " | ".join(sorted(values.dropna().unique()))
                    )
                    pd.testing.assert_series_equal(
                        join(frame, "número de procedimiento", column), expected
                    )
        for path in sorted((APP.parent / "data").glob("*_contratos.parquet")):
            providers = path.with_name(path.name.replace("_contratos", "_proveedores"))
            if not providers.exists():
                continue
            with self.subTest(source=path.name):
                frame = pd.read_parquet(path).merge(
                    pd.read_parquet(providers)[["cédula proveedor", "nombre proveedor"]],
                    on="cédula proveedor", how="left",
                )
                for column in ("nombre proveedor", "cédula proveedor"):
                    expected = frame.groupby("nro procedimiento")[column].agg(
                        lambda values: " | ".join(sorted(values.dropna().unique()))
                    )
                    pd.testing.assert_series_equal(join(frame, "nro procedimiento", column), expected)


class DateParsingTests(unittest.TestCase):
    def test_scalar_semantics_index_dtype_and_nulls_are_preserved(self):
        for values in (
            ["2025-01-01", "2025-01-01", "2025-01-02 12:00:00", "invalid", "", None],
            [pd.Timestamp("2025-01-01"), None, pd.NaT, pd.Timestamp("2025-01-01")],
            ["01/02/2025", "2025-01-01T03:00:00Z", pd.NA, np.nan, 42],
            [], [None, pd.NA, np.nan],
        ):
            series = pd.Series(values, dtype="object", name="date")
            series.index = series.index * 2
            with self.subTest(values=values):
                pd.testing.assert_series_equal(_parse_dates(series), series.apply(parse_date))

    def test_duplicate_dates_are_parsed_once(self):
        values = pd.Series(["2025-01-01"] * 50 + [None] * 10)
        with patch("streamlit_app.timeline_analysis.parse_date", wraps=parse_date) as parser:
            _parse_dates(values)
        self.assertEqual(parser.call_count, 1)

    def test_all_snapshot_date_columns_match_scalar_parser(self):
        columns = {
            "adjudicaciones": "fecha adj firme",
            "contratos": "fecha notificación",
            "detalle_pliego": "fecha publicación",
        }
        for table, column in columns.items():
            for path in sorted((APP.parent / "data").glob(f"*_{table}.parquet")):
                with self.subTest(source=path.name):
                    values = pd.read_parquet(path, columns=[column])[column]
                    pd.testing.assert_series_equal(_parse_dates(values), values.apply(parse_date))


class PreparedCacheTests(unittest.TestCase):
    def setUp(self):
        self.namespace = application_functions("load_prepared_data")
        self.prepare = Mock(side_effect=lambda tables: (tables["input"].copy(),))
        self.namespace["prepare_data"] = self.prepare
        self.load = self.namespace["load_prepared_data"]
        self.load.clear()
        self.addCleanup(self.load.clear)
        self.tables = {"input": pd.DataFrame({"value": [7]})}
        self.key = ("institution", (("source.parquet", 1),), (("cgr.parquet", 2),), (3, 4, 5))

    def test_hit_and_copy_isolation(self):
        result = self.load(*self.key, self.tables)
        result[0].iloc[0, 0] = 99
        pd.testing.assert_frame_equal(self.load(*self.key, self.tables)[0], self.tables["input"])
        self.assertEqual(self.prepare.call_count, 1)

    def test_every_institution_snapshot_catalog_and_rule_version_invalidates(self):
        self.load(*self.key, self.tables)
        alternatives = [
            ("another-institution", *self.key[1:]),
            (self.key[0], (("source.parquet", 9),), *self.key[2:]),
            (*self.key[:2], (("cgr.parquet", 9),), self.key[3]),
        ]
        for index in range(3):
            rules = list(self.key[3])
            rules[index] += 1
            alternatives.append((*self.key[:3], tuple(rules)))
        for key in alternatives:
            self.load(*key, self.tables)
        self.assertEqual(self.prepare.call_count, 1 + len(alternatives))

    def test_failures_are_not_cached(self):
        self.prepare.side_effect = ValueError("Source failure")
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "Source failure"):
                self.load(*self.key, self.tables)
        self.assertEqual(self.prepare.call_count, 2)

    def test_capacity_is_bounded(self):
        for index in range(4):
            self.load(str(index), *self.key[1:], self.tables)
        self.load("0", *self.key[1:], self.tables)
        self.assertEqual(self.prepare.call_count, 5)


class ObservedCycleCacheTests(unittest.TestCase):
    def test_duration_view_finishes_without_caught_processing_errors(self):
        app = AppTest.from_file(str(APP), default_timeout=120).run()
        run_dashboard(app, {"dashboard_active_page": "⏱️ Duración de Procesos"})
        self.assertEqual([item.message for item in app.exception], [])
        self.assertEqual([item.value for item in app.error], [])

    def test_hits_versions_copy_isolation_and_missing_source_errors(self):
        namespace = application_functions("load_observed_cycles")
        load = namespace["load_observed_cycles"]
        load.clear()
        self.addCleanup(load.clear)
        data = pd.DataFrame({"days": [7]})
        tables = {name: data for name in
                  ("adjudicaciones", "contratos", "ordenes_pedido", "detalle_pliego")}
        with patch("timeline_analysis.calculate_cycle_times", return_value=data) as calculate:
            with patch("timeline_analysis.calculate_sla_status", side_effect=lambda frame, **kw: frame.copy()):
                first = load("3014042053", (1,), 1, tables)
                first.iloc[0, 0] = 99
                pd.testing.assert_frame_equal(load("3014042053", (1,), 1, tables), data)
                load("3014042053", (2,), 1, tables)
                load("3014042053", (2,), 2, tables)
                self.assertEqual(calculate.call_count, 3)
        for _ in range(2):
            with self.assertRaises(FileNotFoundError):
                load("missing-institution", (), 1, {})


if __name__ == "__main__":
    unittest.main()
