import unittest

from fetch_sicop_proveedores import (
    is_valid_cartel_no,
    parse_awarded_suppliers,
    parse_sicop_amount,
)


class AwardedSupplierParserTests(unittest.TestCase):
    def test_parse_sicop_amount(self):
        self.assertEqual(parse_sicop_amount("4.255.713"), 4255713.0)
        self.assertEqual(parse_sicop_amount("83.218,92"), 83218.92)

    def test_cartel_number_must_be_numeric(self):
        self.assertTrue(is_valid_cartel_no("20260802028"))
        self.assertFalse(is_valid_cartel_no("525976"))
        self.assertFalse(is_valid_cartel_no("No Acto"))
        self.assertFalse(is_valid_cartel_no("Det Proveedores Adj"))

    def test_crc_subtotals_are_assigned_to_each_supplier(self):
        page = """
        <table>
          <tr><td>Adjudicatario PROVEEDOR UNO</td></tr>
          <tr><td>Identificación del adjudicatario 3101000001</td></tr>
          <tr><td>SUB TOTAL CRC CRC 4.255.713</td></tr>
          <tr><td>Adjudicatario PROVEEDOR DOS</td></tr>
          <tr><td>Identificación del adjudicatario 3101000002</td></tr>
          <tr><td>SUB TOTAL CRC CRC 4.255.713</td></tr>
          <tr><td>MONTO TOTAL CRC CRC 8.511.426</td></tr>
        </table>
        """

        rows = parse_awarded_suppliers(page, 8511426.0)

        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(row["monto adjudicado crc"] for row in rows), 8511426.0)
        self.assertTrue(all(row["moneda"] == "CRC" for row in rows))

    def test_foreign_currency_is_reconciled_to_api_crc_total(self):
        page = """
        <table>
          <tr><td>Adjudicatario PROVEEDOR USD</td></tr>
          <tr><td>Identificación del adjudicatario 3101000001</td></tr>
          <tr><td>SUB TOTAL USD USD 411,58</td></tr>
          <tr><td>Adjudicatario PROVEEDOR CRC</td></tr>
          <tr><td>Identificación del adjudicatario 3101000002</td></tr>
          <tr><td>SUB TOTAL CRC CRC 83.218,92</td></tr>
          <tr><td>MONTO TOTAL USD USD 411,58</td></tr>
          <tr><td>MONTO TOTAL CRC CRC 83.218,92</td></tr>
        </table>
        """

        rows = parse_awarded_suppliers(page, 335970.198)

        self.assertAlmostEqual(
            sum(row["monto adjudicado crc"] for row in rows),
            335970.198,
            places=6,
        )
        usd = next(row for row in rows if row["moneda"] == "USD")
        self.assertAlmostEqual(usd["monto adjudicado crc"], 252751.278, places=6)

    def test_unrealistic_exchange_rate_is_not_used(self):
        page = """
        <table>
          <tr><td>Adjudicatario PROVEEDOR USD</td></tr>
          <tr><td>Identificación del adjudicatario 3101000001</td></tr>
          <tr><td>SUB TOTAL USD USD 100</td></tr>
          <tr><td>MONTO TOTAL USD USD 100</td></tr>
        </table>
        """

        rows = parse_awarded_suppliers(page, 5000000.0)

        self.assertIsNone(rows[0]["monto adjudicado crc"])

    def test_absolutely_annulled_supplier_block_is_excluded(self):
        page = """
        <table>
          <tr><td>Adjudicatario PROVEEDOR VIGENTE</td></tr>
          <tr><td>Identificación del adjudicatario 3101000001</td></tr>
          <tr><td>[Partida1]</td></tr>
          <tr><td>SUB TOTAL CRC CRC 92.403.518</td></tr>
          <tr><td>Adjudicatario PROVEEDOR ANULADO</td></tr>
          <tr><td>Identificación del adjudicatario 3101000002</td></tr>
          <tr><td>[Partida2] Anulada absoluta Motivo de anulación</td></tr>
          <tr><td>SUB TOTAL CRC CRC 37.506.465</td></tr>
          <tr><td>MONTO TOTAL CRC CRC 129.909.983</td></tr>
        </table>
        """

        rows = parse_awarded_suppliers(page, 92403518.0)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["cédula proveedor"], "3101000001")
        self.assertEqual(rows[0]["monto adjudicado crc"], 92403518.0)


if __name__ == "__main__":
    unittest.main()
