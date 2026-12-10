"""Cardinality, identity and provenance regressions for procurement integration."""

import ast
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

APP_DIR = Path(__file__).parent
sys.path.append(str(APP_DIR))
from . import supplier_relationships as rel

P1 = "2025LD-000001-0015499999"
P2 = "2025LD-000002-0015499999"
A = "3101000001"
B = "3101000002"


def tables(awards=None, contracts=None, orders=None):
    return {
        "adjudicaciones": pd.DataFrame({
            rel.PROC: [P1, P2], "no sicop": ["20250100001", "20250100002"],
            "fecha adj firme": ["2025-01-10"] * 2, "monto adjudicado api": [100., 50.],
        }),
        "adjudicatarios": pd.DataFrame(awards or []),
        "contratos": pd.DataFrame(contracts or []),
        "ordenes_pedido": pd.DataFrame(orders or []),
        "detalle_pliego": pd.DataFrame(),
        "proveedores": pd.DataFrame({
            rel.ID: [A, B], rel.NAME: ["Registro A", "Registro B"],
        }),
    }


def award(proc=P1, supplier=A, name="Nombre publicado", amount=100):
    return {rel.PROC: proc, rel.ID: supplier, rel.NAME: name, "monto adjudicado crc": amount}


def contract(proc=P1, supplier=A, seq="00", number="C1", identifier="CE1"):
    return {"nro procedimiento": proc, rel.ID: supplier, "nro contrato": number,
            "identificador": identifier, "secuencia": seq}


def prepare(source):
    from display_values import normalize_numeric_series, normalize_text_series
    from procurement_status import parse_sicop_dates
    tree = ast.parse((APP_DIR / "streamlit_app.py").read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in {"prepare_data", "_join_unique_text"}]
    namespace = {
        "pd": pd, "np": np, "supplier_relationships": rel,
        "normalize_numeric_series": normalize_numeric_series,
        "normalize_text_series": normalize_text_series, "parse_sicop_dates": parse_sicop_dates,
        "categorize_description": lambda _: "Otra", "add_cgr_subaccount": lambda frame: frame,
        "reassign_other_categories": lambda frame: frame,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "streamlit_app.py", "exec"), namespace)
    return namespace["prepare_data"](source)


class IdentifierTests(unittest.TestCase):
    def test_formats_case_numeric_values_and_leading_zeroes(self):
        for value in (A, "3-101-000001", " 3 101 000001 ", 3101000001, 3101000001.0):
            self.assertEqual(rel.supplier_key(value), A)
        self.assertEqual(rel.supplier_key("ab-1234567"), "AB1234567")
        self.assertNotEqual(rel.supplier_key("03101000001"), rel.supplier_key(A))
        for value in (None, pd.NA, np.nan, "", "null", "undefined", "3-101-", "0000000000"):
            self.assertIsNone(rel.supplier_key(value))

    def test_registry_format_duplicates_do_not_multiply_rows(self):
        catalog = rel.registry_index(pd.DataFrame({
            rel.ID: ["3-101-000001", A], rel.NAME: [None, "Nombre recuperado"],
        }))
        self.assertEqual(len(catalog), 1)
        self.assertEqual(catalog.at[A, rel.NAME], "Nombre recuperado")


class AwardRelationshipsTests(unittest.TestCase):
    def links(self, source):
        return rel.integrate_tables(source)["adjudicatarios"]

    def test_single_award_without_contract_and_published_name_preserved(self):
        source = tables([award()])
        snapshot = source["adjudicatarios"].copy(deep=True)
        links = self.links(source)
        row = links[links[rel.PROC] == P1].iloc[0]
        self.assertEqual(row[rel.ID], A)
        self.assertEqual(row[rel.NAME], "Nombre publicado")
        pd.testing.assert_frame_equal(source["adjudicatarios"], snapshot)

    def test_multiple_awardees_are_not_replaced_by_one_contract_party(self):
        links = self.links(tables([award(), award(supplier=B, name=None, amount=40)], [contract()]))
        own = links[links[rel.PROC] == P1]
        self.assertEqual(set(own[rel.ID]), {A, B})
        self.assertEqual(own.loc[own[rel.ID] == B, rel.NAME].iloc[0], "Registro B")

    def test_one_supplier_multiple_awards_remains_two_procedure_links(self):
        links = self.links(tables([award(), award(P2, name="Otro nombre publicado")]))
        self.assertEqual(len(links[links[rel.ID] == A]), 2)

    def test_published_award_wins_over_different_contract_supplier(self):
        links = self.links(tables([award()], [contract(supplier=B)]))
        self.assertEqual(links.loc[links[rel.PROC] == P1, rel.ID].tolist(), [A])

    def test_missing_id_does_not_match_by_name_and_has_trace_and_log(self):
        source = tables([award(supplier=None, name="Registro A")])
        rel._issue.cache_clear()
        with self.assertLogs(rel.logger, level="WARNING") as logged:
            integrated = rel.integrate_tables(source)
        row = integrated["adjudicatarios"].query(f"`{rel.PROC}` == @P1").iloc[0]
        self.assertEqual(row[rel.NAME], rel.UNRESOLVED)
        self.assertTrue(pd.isna(row[rel.ID]))
        self.assertIn("missing_or_incomplete_supplier_id", " ".join(logged.output))
        self.assertNotIn("Registro A", " ".join(logged.output))
        trace = integrated["_supplier_trace"]
        self.assertEqual(trace.loc[trace["Fuente"].eq("adjudicatarios"), "Nombre publicado"].iloc[0], "Registro A")

    def test_partial_award_retains_the_unresolved_party(self):
        links = self.links(tables([award(), award(supplier=None, name=None, amount=None)]))
        own = links[links[rel.PROC] == P1]
        self.assertEqual(len(own), 2)
        self.assertIn(rel.UNRESOLVED, own[rel.NAME].tolist())

    def test_exact_duplicates_and_conflicting_subtotals_are_not_added_twice(self):
        source = tables([award(), award(), award(amount=101)])
        integrated = rel.integrate_tables(source)
        own = integrated["adjudicatarios"].query(f"`{rel.PROC}` == @P1")
        self.assertEqual(len(own), 1)
        self.assertTrue(pd.isna(own["monto adjudicado crc"].iloc[0]))
        self.assertEqual(int(integrated["_supplier_trace"]["Fuente"].eq("adjudicatarios").sum()), 3)

    def test_unique_tender_fallback_and_conflicting_keys(self):
        row = award(proc=None)
        row["no sicop"] = "20250100001"
        integrated = rel.integrate_tables(tables([row]))
        self.assertEqual(integrated["adjudicatarios"].query(f"`{rel.ID}` == @A")[rel.PROC].tolist(), [P1])
        row[rel.PROC] = P2
        integrated = rel.integrate_tables(tables([row]))
        self.assertFalse(integrated["adjudicatarios"][rel.ID].notna().any())
        self.assertIn("conflicting_procedure_tender", integrated["_supplier_trace"]["Razón"].tolist())

    def test_ambiguous_tender_is_not_used_as_a_foreign_key(self):
        source = tables([dict(award(proc=None), **{"no sicop": "20250100001"})])
        source["adjudicaciones"]["no sicop"] = "20250100001"
        integrated = rel.integrate_tables(source)
        self.assertFalse(integrated["adjudicatarios"][rel.ID].notna().any())
        self.assertIn("ambiguous_tender", integrated["_supplier_trace"]["Razón"].tolist())

    def test_contract_fallback_is_explicit(self):
        links = self.links(tables(contracts=[contract()]))
        own = links[links[rel.PROC] == P1].iloc[0]
        self.assertEqual(own[rel.ID], A)
        self.assertIn("contratos", own["fuente relación"])

    def test_multiple_acts_do_not_duplicate_analysis_or_erase_history(self):
        source = tables([award()])
        old = source["adjudicaciones"].iloc[[0]].copy()
        old["fecha adj firme"] = "2024-12-01"
        old["no acto"] = "1"
        source["adjudicaciones"] = pd.concat([old, source["adjudicaciones"]], ignore_index=True)
        integrated = rel.integrate_tables(source)
        enriched, *_ = prepare(integrated)
        self.assertEqual(len(enriched[enriched[rel.PROC] == P1]), 1)
        self.assertEqual(len(integrated["adjudicaciones"]), 3)
        self.assertEqual(int(integrated["_supplier_trace"]["Fuente"].eq("adjudicaciones").sum()), 3)


class OrderRelationshipsTests(unittest.TestCase):
    def test_versions_choose_exact_party_without_multiplying_lines(self):
        contracts = pd.DataFrame([contract(), contract(supplier=B, seq="01"), contract(seq="02")])
        orders = pd.DataFrame([
            {"número procedimiento": P1, "no contrato": "C1", "identificador": "CE1",
             "secuencia": seq, "monto_crc": 25.} for seq in ("0", "01", None)
        ], index=[4, 8, 12])
        out = rel.link_orders(orders, contracts, tables()["proveedores"])
        self.assertEqual(len(out), 3)
        self.assertEqual(out[rel.ID].iloc[:2].tolist(), [A, B])
        self.assertTrue(pd.isna(out[rel.ID].iloc[2]))
        self.assertEqual(out["monto_crc"].sum(), 75.)
        pd.testing.assert_index_equal(out.index, orders.index)

    def test_contract_number_alone_cannot_cross_procedures(self):
        contracts = pd.DataFrame([contract(), contract(P2, B)])
        orders = pd.DataFrame([{"número procedimiento": P2, "no contrato": "C1"}])
        out = rel.link_orders(orders, contracts, tables()["proveedores"])
        self.assertEqual(out[rel.ID].tolist(), [B])

    def test_missing_keys_never_join_other_missing_keys(self):
        contracts = pd.DataFrame([{rel.ID: A, "nro contrato": None, "nro procedimiento": None}])
        out = rel.link_orders(pd.DataFrame([{"no contrato": None}]), contracts, tables()["proveedores"])
        self.assertTrue(pd.isna(out[rel.ID].iloc[0]))
        self.assertEqual(out[rel.NAME].iloc[0], rel.UNRESOLVED)

    def test_conflicting_contract_identifier_does_not_fall_back_to_its_number(self):
        source = pd.DataFrame([{
            "número procedimiento": P1, "no contrato": "C1", "identificador": "CE2",
        }])
        out = rel.link_orders(source, pd.DataFrame([contract()]), tables()["proveedores"])
        self.assertTrue(pd.isna(out[rel.ID].iloc[0]))
        self.assertEqual(out["motivo relación"].iloc[0], "conflicting_contract_identifier")

    def test_actual_preparation_keeps_order_grain_and_correct_awardee(self):
        source = tables([award(supplier=B)], [contract(), contract(seq="01")], [
            {"número procedimiento": P1, "no contrato": "C1", "secuencia": "00",
             "monto orden pedido": 25., "tipo moneda": "CRC", "linea orden pedido": str(line)}
            for line in (1, 2, 2)
        ])
        enriched, _, _, orders, raw = prepare(source)
        own = enriched[enriched[rel.PROC] == P1].iloc[0]
        self.assertEqual(own["cedulas_prov"], B)
        self.assertEqual(own["monto_total_crc"], 50.)
        self.assertEqual(len(orders), len(raw))
        self.assertEqual(len(orders), 2)


class ConsumerTests(unittest.TestCase):
    def test_provider_search_accepts_formatted_identification(self):
        from provider_profile import filter_providers
        frame = pd.DataFrame({rel.ID: [A, B], rel.NAME: ["Mismo nombre", "Mismo nombre"]})
        found = filter_providers(frame, [], "3-101-000001")
        self.assertEqual(found[rel.ID].tolist(), [A])

    def test_related_procedures_use_ids_not_names_or_regex(self):
        from drill_through import find_related_procedures
        frame = pd.DataFrame({
            rel.PROC: [P1, P2, "P3", "P4"],
            "cedulas_prov": [A, "3-101-000001", B, None],
            "proveedores": ["ACME.*", "Otro nombre", "ACME.*", None],
        }, index=[3, 5, 7, 9])
        related = find_related_procedures(P1, frame)
        self.assertEqual(related[rel.PROC].tolist(), [P2])
        self.assertTrue(find_related_procedures("P4", frame).empty)

    def test_anomaly_and_expediente_agree_on_awardee_and_provenance(self):
        from anomaly_explainer import record_fields
        from procedure_detail import build_record
        from display_values import display_text
        source = tables([award(supplier=B, name="Adjudicatario B")], [contract()])
        enriched, *_ = prepare(source)
        row = enriched[enriched[rel.PROC] == P1].iloc[0]
        record = build_record(P1, source, enriched, "Municipalidad", "3014042058", None)
        self.assertEqual(dict(record_fields(row, "monto_total_crc"))["Proveedor(es)"], "Adjudicatario B")
        self.assertEqual(display_text(record.suppliers[0]["Proveedor"]), "Adjudicatario B")
        self.assertEqual(display_text(record.suppliers[0]["Cédula"]), B)
        self.assertFalse(record.relationship_trace.empty)


class SnapshotTests(unittest.TestCase):
    def test_local_municipalities_preserve_identities_grains_and_amounts(self):
        from provider_profile import load_registry
        root = APP_DIR / "data"
        files = sorted(root.glob("*_adjudicaciones.parquet"))
        if not files:
            self.skipTest("Local SICOP snapshots are not available")
        registry = load_registry(root)
        for path in files:
            institution = path.name.split("_")[0]
            with self.subTest(institution=institution):
                source = {}
                for table in [*rel.KEYS, "proveedores"]:
                    file = root / f"{institution}_{table}.parquet"
                    source[table] = pd.read_parquet(file) if file.exists() else pd.DataFrame()
                integrated = rel.integrate_tables(source, registry)
                enriched, _, _, orders, raw = prepare(integrated)
                self.assertTrue(enriched[rel.PROC].is_unique)
                self.assertEqual(len(orders), len(raw))
                self.assertLessEqual(len(orders), len(source["ordenes_pedido"]))
                pd.testing.assert_series_equal(orders["monto_crc"], raw["monto_crc"])
                links = integrated["adjudicatarios"]
                self.assertFalse(links.duplicated([rel.PROC, rel.ID]).any())
                original = source["adjudicatarios"].dropna(subset=[rel.PROC, rel.ID]).copy()
                original[rel.PROC] = original[rel.PROC].map(rel.key)
                original[rel.ID] = original[rel.ID].map(rel.supplier_key)
                expected = original.dropna(subset=[rel.ID]).groupby(rel.PROC)[rel.ID].agg(set)
                actual = links.groupby(rel.PROC)[rel.ID].agg(lambda values: set(values.dropna()))
                for procedure, identifiers in expected.items():
                    self.assertEqual(actual[procedure], identifiers, procedure)


if __name__ == "__main__":
    unittest.main()
