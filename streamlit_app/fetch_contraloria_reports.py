"""Download official CGR fiscalization reports by municipality."""

import argparse
import logging
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    import data_manifest
except ModuleNotFoundError:  # imported as part of the streamlit_app package
    from streamlit_app import data_manifest


SEARCH_URL = "https://cgrbuscador.cgr.go.cr/BuscadorWebCGR/queryGET"
DATA_PATH = Path(__file__).parent / "data" / "contraloria_informes.csv"
INSTITUTIONS = {
    "3014042048": "MUNICIPALIDAD DE DESAMPARADOS",
    "3014042051": "MUNICIPALIDAD DE GOICOECHEA",
    "3014042052": "MUNICIPALIDAD DE LEON CORTES",
    "3014042053": "MUNICIPALIDAD DE MONTES DE OCA",
    "3014042055": "MUNICIPALIDAD DE MORAVIA",
    "3014042056": "MUNICIPALIDAD DE PEREZ ZELEDON",
    "3014042058": "MUNICIPALIDAD DE SAN JOSE",
    "3014042090": "MUNICIPALIDAD DE BELEN",
    "3014042092": "MUNICIPALIDAD DE HEREDIA",
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)


def _field(text: str, label: str) -> str | None:
    match = re.search(rf"(?:^|\n){re.escape(label)}:\s*([^\n]+)", text, re.IGNORECASE)
    return match.group(1).strip() if match else None


def parse_results(page: str, cedula: str, institution: str) -> list[dict]:
    soup = BeautifulSoup(page, "html.parser")
    rows = []
    for result in soup.select("div.regSearch"):
        text = result.get_text("\n", strip=True)
        published_institution = _field(text, "Institución")
        if published_institution != institution:
            continue

        document = _field(text, "Documento")
        document_number = re.sub(r"\.pdf$", "", document or "", flags=re.IGNORECASE)
        main_link = next(
            (
                anchor
                for anchor in result.select("a[href]")
                if anchor.get_text(" ", strip=True).lower() == (document or "").lower()
            ),
            None,
        )
        if main_link is None:
            main_link = next(
                (anchor for anchor in result.select("a[href]") if anchor.get("href", "").lower().endswith(".pdf")),
                None,
            )
        if not document_number or main_link is None:
            continue

        title_link = result.select_one("div.detAsunto a[href]")
        title = title_link.get_text(" ", strip=True) if title_link else ""
        title = re.sub(r"^Asunto:\s*", "", title, flags=re.IGNORECASE).strip()
        publication_date = _field(text, "Fecha publicación")
        issue_date = _field(text, "Fecha emisión")
        rows.append({
            "id": f"CGR_{cedula}_{document_number}",
            "numero_informe": document_number,
            "titulo_informe": title,
            "tipo_auditoria": _field(text, "Tipo documental"),
            "area_auditoria": _field(text, "Emite"),
            "cedula_institucion": cedula,
            "nombre_institucion": institution,
            "fecha_informe": issue_date,
            "periodo_fiscal": issue_date[-4:] if issue_date and len(issue_date) >= 4 else None,
            "numero_hallazgo": None,
            "titulo_hallazgo": title,
            "descripcion_hallazgo": None,
            "severidad": None,
            "monto_observado": None,
            "moneda": None,
            "recomendacion": None,
            "estado_disposicion": None,
            "fecha_limite": None,
            "texto_completo": None,
            "leyes_citadas": None,
            "procedimientos_relacionados": None,
            "etiquetas": None,
            "fecha_publicacion": publication_date,
            "proceso": _field(text, "Proceso"),
            "url_oficial": urljoin(SEARCH_URL, main_link.get("href")),
        })
    return rows


def page_count(page: str) -> int:
    match = re.search(r"Página\s+\d+\s+de\s+(\d+)", BeautifulSoup(page, "html.parser").get_text(" "))
    return int(match.group(1)) if match else 1


def fetch_institution(session: requests.Session, cedula: str, institution: str) -> list[dict]:
    params = {
        "searchFacet": f"institucion:{institution}",
        "searchFacetString": "",
        "tipoFacet": "",
        "searchText": institution.title(),
        "searchText1": "",
        "searchText2": "",
        "select1": "+",
        "select2": "+",
        "fInicio": "",
        "fFinal": "",
        "recurrido": "",
        "searchEsp": "BeIF",
        "pageAct": 1,
    }
    response = session.get(SEARCH_URL, params=params, timeout=120)
    response.raise_for_status()
    response.encoding = "utf-8"
    rows = parse_results(response.text, cedula, institution)
    total_pages = page_count(response.text)

    for page_number in range(2, total_pages + 1):
        params["searchFacet"] = ""
        params["searchFacetString"] = f"institucion:{institution}|"
        params["pageAct"] = page_number
        time.sleep(0.25)
        response = session.get(SEARCH_URL, params=params, timeout=120)
        response.raise_for_status()
        response.encoding = "utf-8"
        rows.extend(parse_results(response.text, cedula, institution))

    unique = {row["url_oficial"]: row for row in rows}
    return list(unique.values())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cedula", action="append", choices=INSTITUTIONS)
    args = parser.parse_args()
    selected = args.cedula or list(INSTITUTIONS)

    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0 (compatible; ObservatorioMunicipal/1.0)"
    rows = []
    for cedula in selected:
        institution = INSTITUTIONS[cedula]
        institution_rows = fetch_institution(session, cedula, institution)
        rows.extend(institution_rows)
        log.info("%s: %d official reports", institution, len(institution_rows))

    frame = pd.DataFrame(rows).drop_duplicates(subset=["cedula_institucion", "url_oficial"])
    frame["fecha_informe"] = pd.to_datetime(frame["fecha_informe"], dayfirst=True, errors="coerce")
    frame["fecha_publicacion"] = pd.to_datetime(frame["fecha_publicacion"], dayfirst=True, errors="coerce")
    frame = frame.sort_values(
        ["cedula_institucion", "fecha_informe", "numero_informe"],
        ascending=[True, False, True],
    )
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(DATA_PATH, sep=";", index=False, encoding="utf-8")
    data_manifest.stamp(DATA_PATH)
    log.info("Saved %s with %d reports", DATA_PATH, len(frame))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
