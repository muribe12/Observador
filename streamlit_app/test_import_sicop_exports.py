import tempfile
import unittest
import zipfile
import json
import logging
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import import_sicop_exports as exports
from import_sicop_exports import DETAIL_COLUMNS, DETAIL_MEMBER, read_tender_details


@contextmanager
def temporary_folder():
    folder = tempfile.TemporaryDirectory()
    try:
        yield folder.name
    finally:
        for attempt in range(20):
            try:
                folder.cleanup()
                break
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32) or attempt == 19:
                    raise
                logging.warning("Retrying temporary fixture cleanup after a Windows file lock")
                time.sleep(0.25)


class TenderExportTests(unittest.TestCase):
    def read(self, institution="3014042058", procedure="2026LD-000001-0015499999"):
        row = dict.fromkeys(DETAIL_COLUMNS, "")
        row.update({
            "número sicop": "20260100227",
            "cédula": institution,
            "numero de procedimiento": procedure,
            "fecha publicación": "15/01/2026 11:13:38",
            "descripción": "Descripción legítima",
        })
        with temporary_folder() as folder:
            path = Path(folder) / "report.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr(DETAIL_MEMBER, pd.DataFrame([row]).to_csv(sep=";", index=False))
                archive.writestr("Detalles lineas.csv", "otra;tabla\n1;2\n")
            return read_tender_details(path, "3014042058")

    def test_reads_header_without_losing_first_row_and_ignores_line_report(self):
        frame = self.read()
        self.assertEqual(len(frame), 1)
        self.assertEqual(frame["número sicop"].iloc[0], "20260100227")
        self.assertEqual(frame["fecha publicación"].iloc[0], "2026-01-15 11:13:38")
        self.assertEqual(frame["descripción"].iloc[0], "Descripción legítima")

    def test_rejects_another_institution(self):
        with self.assertRaisesRegex(ValueError, "another institution"):
            self.read(institution="3014042053")

    def test_rejects_invalid_procedures(self):
        with self.assertRaisesRegex(ValueError, "invalid procedure"):
            self.read(procedure="123")

    def test_orders_remove_only_exact_duplicates_and_quarantine_unknown_procedures(self):
        procedure = "2026LD-000001-0015499999"
        row = dict.fromkeys(exports.ORDER_COLUMNS, "1")
        row["numero de procedimiento"] = procedure
        other = {**row, "numero de procedimiento": "2026LD-000001-0009100001"}
        with temporary_folder() as folder:
            data = Path(folder)
            path = data / "orders.csv"
            pd.DataFrame([row, row, other]).to_csv(path, sep=";", index=False)
            for table, key in [
                ("estados_concurso", "número procedimiento"),
                ("detalle_pliego", "número procedimiento"),
                ("adjudicaciones", "número de procedimiento"),
                ("ordenes_pedido", "número procedimiento"),
            ]:
                pd.DataFrame({key: [procedure]}).to_parquet(data / f"3014042058_{table}.parquet")
            with patch.object(exports, "DATA_DIR", data):
                verified, quarantine = exports.read_orders(path, "3014042058")
            self.assertEqual(len(verified), 1)
            self.assertEqual(len(quarantine), 1)
            self.assertEqual(verified["número procedimiento"].iloc[0], procedure)

    def test_awardee_import_retains_original_amounts_and_adds_only_missing_links(self):
        columns = [
            "número de procedimiento", "no sicop", "cédula proveedor",
            "nombre proveedor", "monto adjudicado", "moneda",
            "monto adjudicado crc", "monto consultado",
        ]
        old = pd.DataFrame([[
            "2026LD-000001-0015499999", "20260100001", "001", "Supplier",
            125.0, "CRC", 125.0, True,
        ]], columns=columns)
        new = pd.DataFrame([
            [*old.iloc[0, :4], None, None, None, False],
            ["2026LD-000002-0015499999", "20260100002", "002", None,
             None, None, None, False],
        ], columns=columns)
        with temporary_folder() as folder:
            data = Path(folder) / "app" / "data"
            data.mkdir(parents=True)
            target = data / "3014042058_adjudicatarios.parquet"
            old.to_parquet(target)
            (data / "3014042058_historical_coverage.json").write_text(
                json.dumps({"status": "partial"}), encoding="utf-8"
            )
            with patch.object(exports, "DATA_DIR", data), patch.object(
                exports, "read_awardees", return_value=new
            ):
                result = exports.import_verified_export(Path("verified.zip"), "adjudicatarios")
            saved = pd.read_parquet(target)
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved["monto adjudicado crc"].iloc[0], 125.0)
            self.assertTrue(saved["monto consultado"].iloc[0])
            self.assertFalse(saved["monto consultado"].iloc[1])
            self.assertTrue(pd.isna(saved["monto adjudicado crc"].iloc[1]))
            self.assertTrue(Path(result["backup"]).exists())


if __name__ == "__main__":
    unittest.main()
