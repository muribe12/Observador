import unittest

from streamlit_app.fetch_contraloria_reports import page_count, parse_results


HTML = """
<html><body>
<div>6 resultados encontrados. Página 1 de 1</div>
<div class="regSearch">
  <div class="regSearch-tit"><div class="detAsunto">
    <a href="https://cgrfiles.cgr.go.cr/report.pdf">Asunto: INFORME DE CONTRATACION PUBLICA</a>
  </div></div>
  <div>Fecha publicación: 19/08/2025</div>
  <div>Fecha emisión: 18/08/2025</div>
  <div>Documento: DFOE-LOC-IAD-00009-2025.pdf</div>
  <div>Institución: MUNICIPALIDAD DE MORAVIA</div>
  <div>Emite: Área de Fiscalización para el Desarrollo Local</div>
  <div>Tipo documental: INFORMES DE AUDITORIA</div>
  <div>Proceso: AUDITORIA DE CARACTER ESPECIAL</div>
  <a href="https://cgrfiles.cgr.go.cr/report.pdf">DFOE-LOC-IAD-00009-2025.pdf</a>
</div>
<div class="regSearch">
  <div>Documento: OTHER-2025.pdf</div>
  <div>Institución: MINISTERIO DE HACIENDA</div>
  <a href="https://cgrfiles.cgr.go.cr/other.pdf">OTHER-2025.pdf</a>
</div>
</body></html>
"""


class CgrParserTests(unittest.TestCase):
    def test_parse_results_keeps_only_exact_institution(self):
        rows = parse_results(HTML, "3014042055", "MUNICIPALIDAD DE MORAVIA")

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["cedula_institucion"], "3014042055")
        self.assertEqual(rows[0]["numero_informe"], "DFOE-LOC-IAD-00009-2025")
        self.assertEqual(rows[0]["titulo_informe"], "INFORME DE CONTRATACION PUBLICA")
        self.assertEqual(rows[0]["area_auditoria"], "Área de Fiscalización para el Desarrollo Local")
        self.assertEqual(rows[0]["url_oficial"], "https://cgrfiles.cgr.go.cr/report.pdf")

    def test_page_count_reads_official_summary(self):
        self.assertEqual(page_count(HTML), 1)
        self.assertEqual(page_count("<div>Página 1 de 4</div>"), 4)


if __name__ == "__main__":
    unittest.main()
