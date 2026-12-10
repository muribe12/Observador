import unittest
from unittest.mock import Mock, patch

from fetch_nexus_cases import (
    build_case_row,
    build_query,
    extract_laws,
    extract_sicop_procedures,
    format_expediente,
    jurisdiction_for,
    parse_nexus_date,
    fetch_institution_cases,
    search_page,
)

KNOWN_LAWS = {"Ley 7494", "Ley 9986", "Decreto 33411", "Ley 8131"}
VARIANTS = ["Municipalidad de Montes de Oca"]


def make_hit(**overrides):
    hit = {
        "idDocument": "sen-1-0034-989280",
        "expediente": "190024581027CA",
        "numeroDocumento": "05107",
        "despacho": "Tribunal Contencioso Administrativo Sección III",
        "tipoDocumento": "SNT",
        "tipoInformacion": "Resolución Judicial",
        "date": "04-Ago-2020",
        "descriptores": ["Contratación administrativa"],
        "content": (
            "Recurso interpuesto por JUAN PEREZ SOLANO, cédula de identidad 0111590947, "
            "contra la MUNICIPALIDAD DE MONTES DE OCA. Licitación pública 2020LN-000001-0003400001. "
            "Se aplica la Ley de Contratación Administrativa, ley N° 7.494 y el Decreto Ejecutivo 33411."
        ),
    }
    hit.update(overrides)
    return hit


class FormatTests(unittest.TestCase):
    def test_formats_expediente_with_dashes(self):
        self.assertEqual(format_expediente("190024581027CA"), "19-002458-1027-CA")
        self.assertEqual(format_expediente("sin formato"), "sin formato")

    def test_parses_spanish_nexus_dates(self):
        self.assertEqual(parse_nexus_date("15-Abr-2016"), "2016-04-15")
        self.assertEqual(parse_nexus_date("04-Ago-2020"), "2020-08-04")
        self.assertEqual(parse_nexus_date("3-Set-2021"), "2021-09-03")
        self.assertEqual(parse_nexus_date("31-Feb-2021"), "")
        self.assertEqual(parse_nexus_date(None), "")

    def test_query_combines_municipality_variants_and_procurement_terms(self):
        query = build_query(["Municipalidad de San José", "Municipalidad del Cantón Central de San José"])

        self.assertTrue(query.startswith('("Municipalidad de San José" OR "Municipalidad del'))
        self.assertIn('AND ("contratación administrativa"', query)

    def test_only_relevant_courts_have_a_jurisdiction(self):
        self.assertEqual(jurisdiction_for("Tribunal Contencioso Administrativo Sección I"), "contencioso-administrativo")
        self.assertEqual(jurisdiction_for("Sala Constitucional"), "constitucional")
        self.assertIsNone(jurisdiction_for("Sala Segunda de la Corte"))


class ExtractionTests(unittest.TestCase):
    def test_extracts_only_laws_in_the_catalog_including_named_laws(self):
        text = "Ley N° 7.494, Ley 1234, la Ley General de Contratación Pública y el Decreto Ejecutivo 33411"

        self.assertEqual(extract_laws(text, KNOWN_LAWS), ["Decreto 33411", "Ley 7494", "Ley 9986"])

    def test_extracts_sicop_procedure_numbers(self):
        text = "Véase 2020LN-000001-0003400001 y 2020LN-000001-0003400001, también 2021LA-000010-0003400001"

        self.assertEqual(
            extract_sicop_procedures(text),
            ["2020LN-000001-0003400001", "2021LA-000010-0003400001"],
        )


class BuildCaseRowTests(unittest.TestCase):
    def build(self, hit):
        return build_case_row(hit, "3014042053", "Municipalidad de Montes de Oca", VARIANTS, KNOWN_LAWS)

    def test_builds_row_with_metadata_and_official_link(self):
        row = self.build(make_hit())

        self.assertEqual(row["id"], "sen-1-0034-989280:3014042053")
        self.assertEqual(row["numero_expediente"], "19-002458-1027-CA")
        self.assertEqual(row["jurisdiccion"], "contencioso-administrativo")
        self.assertEqual(row["fecha_resolucion"], "2020-08-04")
        self.assertEqual(row["leyes_citadas"], "Decreto 33411,Ley 7494")
        self.assertEqual(row["procedimiento_sicop"], "2020LN-000001-0003400001")
        self.assertEqual(row["materia"], "Contratación administrativa")
        self.assertEqual(
            row["url_nexus"], "https://nexuspj.poder-judicial.go.cr/document/sen-1-0034-989280"
        )

    def test_does_not_store_text_parties_or_personal_identifiers(self):
        row = self.build(make_hit())

        self.assertEqual(row["texto_completo"], "")
        self.assertEqual(row["resumen_resolucion"], "")
        self.assertEqual(row["demandante"], "")
        self.assertEqual(row["demandado"], "")
        stored = " ".join(str(value) for value in row.values())
        self.assertNotIn("JUAN PEREZ", stored)
        self.assertNotIn("0111590947", stored)

    def test_ignores_irrelevant_hits(self):
        self.assertIsNone(self.build(make_hit(despacho="Sala Segunda de la Corte")))
        self.assertIsNone(self.build(make_hit(tipoInformacion="Acta de Consejo Superior")))
        self.assertIsNone(self.build(make_hit(content="Caso laboral de la Municipalidad de Montes de Oca")))
        self.assertIsNone(self.build(make_hit(content="Licitación pública de otra institución")))


class PaginationTests(unittest.TestCase):
    @patch("fetch_nexus_cases.time.sleep")
    def test_requests_the_api_ten_result_page_size(self, sleep):
        session = Mock()
        session.post.return_value.json.return_value = {"total": 0, "hits": []}

        search_page(session, "consulta", 2)

        body = session.post.call_args.kwargs["json"]
        self.assertEqual(body["size"], 10)
        self.assertEqual(body["page"], 2)
        sleep.assert_called_once_with(1.1)

    @patch("fetch_nexus_cases.time.sleep")
    def test_fetches_all_hits_when_api_page_stride_is_ten(self, sleep):
        hits = [make_hit(idDocument=f"document-{index}") for index in range(123)]
        session = Mock()

        def respond(url, *, json, timeout):
            start = (json["page"] - 1) * 10
            response = Mock()
            response.json.return_value = {
                "total": len(hits),
                "hits": hits[start:start + json["size"]],
            }
            return response

        session.post.side_effect = respond

        rows = fetch_institution_cases(session, "3014042053", KNOWN_LAWS)

        self.assertEqual(len(rows), len(hits))
        self.assertEqual({row["id_documento"] for row in rows},
                         {hit["idDocument"] for hit in hits})
        self.assertEqual(session.post.call_count, 13)
        self.assertEqual(sleep.call_count, 13)


if __name__ == "__main__":
    unittest.main()
