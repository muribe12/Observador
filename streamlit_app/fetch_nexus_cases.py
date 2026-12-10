"""Download judicial resolutions from Nexus PJ that involve the monitored municipalities.

Nexus (https://nexuspj.poder-judicial.go.cr) exposes a public JSON search API used by
its own web frontend. Its robots.txt asks for a one second crawl delay, which this
script respects. Only metadata is stored (case number, court, date, cited laws, SICOP
procedures mentioned and the official link). Resolution text, party names and personal
identifiers are intentionally not saved.
"""

from __future__ import annotations

import argparse
import logging
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

try:
    import data_manifest
except ModuleNotFoundError:  # imported as part of the streamlit_app package
    from streamlit_app import data_manifest
DATA_DIR = Path(__file__).parent / "data"
OUTPUT_PATH = DATA_DIR / "nexus_cases.csv"
LAW_CATALOG_PATH = DATA_DIR / "sinalevi_sample.csv"

NEXUS_API = "https://nexuspj.poder-judicial.go.cr/api/search"
NEXUS_DOCUMENT_URL = "https://nexuspj.poder-judicial.go.cr/document"
CRAWL_DELAY_SECONDS = 1.1
# Nexus advances pages by ten results even when a larger size is requested.
PAGE_SIZE = 10
MAX_RETRIES = 5

MUNICIPALITIES = {
    "3014042048": ("Municipalidad de Desamparados", ["Municipalidad de Desamparados"]),
    "3014042051": ("Municipalidad de Goicoechea", ["Municipalidad de Goicoechea"]),
    "3014042052": (
        "Municipalidad de León Cortés",
        ["Municipalidad de León Cortés", "Municipalidad de León Cortés Castro"],
    ),
    "3014042053": ("Municipalidad de Montes de Oca", ["Municipalidad de Montes de Oca"]),
    "3014042055": ("Municipalidad de Moravia", ["Municipalidad de Moravia"]),
    "3014042056": ("Municipalidad de Pérez Zeledón", ["Municipalidad de Pérez Zeledón"]),
    "3014042058": (
        "Municipalidad de San José",
        ["Municipalidad de San José", "Municipalidad del Cantón Central de San José"],
    ),
    "3014042090": ("Municipalidad de Belén", ["Municipalidad de Belén"]),
    "3014042092": ("Municipalidad de Heredia", ["Municipalidad de Heredia"]),
}

PROCUREMENT_TERMS = [
    "contratación administrativa",
    "contratación pública",
    "licitación pública",
    "licitación abreviada",
    "licitación reducida",
    "contratación directa",
    "Ley de Contratación Administrativa",
    "Ley General de Contratación Pública",
    "SICOP",
]

# (pattern on the court name, jurisdiction label)
RELEVANT_COURTS = [
    (re.compile(r"contencioso administrativo", re.IGNORECASE), "contencioso-administrativo"),
    (re.compile(r"sala primera", re.IGNORECASE), "civil-administrativo"),
    (re.compile(r"sala constitucional", re.IGNORECASE), "constitucional"),
    (re.compile(r"sala tercera", re.IGNORECASE), "penal"),
]

NAMED_LAWS = {
    "ley general de contratacion publica": "Ley 9986",
    "ley de contratacion administrativa": "Ley 7494",
    "reglamento a la ley de contratacion administrativa": "Decreto 33411",
    "ley organica de la contraloria general de la republica": "Ley 7428",
    "ley de la administracion financiera de la republica": "Ley 8131",
    "ley contra la corrupcion y el enriquecimiento ilicito": "Ley 8422",
}

SPANISH_MONTHS = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}

SICOP_PROCEDURE = re.compile(r"\b\d{4}[A-Z]{2}-\d{6}-\d{10}\b")
LAW_NUMBER = re.compile(r"\bley\s*(?:n[o°º\.]*\s*)?(\d{1,2}[\.,]?\d{3})\b")
DECREE_NUMBER = re.compile(r"\bdecreto\s*(?:ejecutivo\s*)?(?:n[o°º\.]*\s*)?(\d{4,5})\b")

CASE_COLUMNS = [
    "id", "id_documento", "numero_expediente", "numero_resolucion", "tribunal", "jurisdiccion",
    "tipo_caso", "fecha_interposicion", "fecha_resolucion", "estado", "demandante", "demandado",
    "cedula_institucion", "nombre_institucion", "materia", "resumen_resolucion",
    "texto_completo", "monto_disputado", "moneda", "leyes_citadas", "procedimiento_sicop",
    "etiquetas", "url_nexus",
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
log = logging.getLogger(__name__)


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def fold(text: object) -> str:
    """Lowercase and remove accents so that matching ignores spelling variants."""
    return strip_accents(str(text or "")).lower()


def build_query(name_variants: list[str]) -> str:
    names = " OR ".join(f'"{name}"' for name in name_variants)
    terms = " OR ".join(f'"{term}"' for term in PROCUREMENT_TERMS)
    return f"({names}) AND ({terms})"


def format_expediente(raw: object) -> str:
    """190024581027CA -> 19-002458-1027-CA (falls back to the raw value)."""
    value = str(raw or "").strip()
    match = re.fullmatch(r"(\d{2})(\d{6})(\d{4})([A-Z]{2})", value)
    return "-".join(match.groups()) if match else value


def parse_nexus_date(raw: object) -> str:
    """15-Abr-2016 -> 2016-04-15 (empty string when it cannot be parsed)."""
    match = re.fullmatch(r"(\d{1,2})-([A-Za-zñÑ]{3})-(\d{4})", str(raw or "").strip())
    if not match:
        return ""
    month = SPANISH_MONTHS.get(fold(match.group(2)))
    if not month:
        return ""
    try:
        return datetime(int(match.group(3)), month, int(match.group(1))).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def jurisdiction_for(court: object) -> str | None:
    for pattern, jurisdiction in RELEVANT_COURTS:
        if pattern.search(str(court or "")):
            return jurisdiction
    return None


def load_law_numbers(catalog_path: Path = LAW_CATALOG_PATH) -> set[str]:
    """Law and decree identifiers (for example 'Ley 7494') in the legal catalog."""
    if not catalog_path.exists():
        return set()
    catalog = pd.read_csv(catalog_path, sep=";", dtype=str)
    return set(catalog["numero_ley"].dropna().str.strip())


def extract_laws(text: object, known_laws: set[str]) -> list[str]:
    folded = fold(text)
    found = set()
    for number in LAW_NUMBER.findall(folded):
        label = f"Ley {re.sub(r'[.,]', '', number)}"
        if label in known_laws:
            found.add(label)
    for number in DECREE_NUMBER.findall(folded):
        label = f"Decreto {number}"
        if label in known_laws:
            found.add(label)
    for name, label in NAMED_LAWS.items():
        if name in folded and label in known_laws:
            found.add(label)
    return sorted(found)


def extract_sicop_procedures(text: object, limit: int = 5) -> list[str]:
    return sorted(set(SICOP_PROCEDURE.findall(str(text or ""))))[:limit]


def matched_terms(text: object) -> list[str]:
    folded = fold(text)
    return [term for term in PROCUREMENT_TERMS if fold(term) in folded]


def mentions_municipality(text: object, name_variants: list[str]) -> bool:
    folded = fold(text)
    return any(fold(variant) in folded for variant in name_variants)


def build_case_row(
    hit: dict, cedula: str, institution_name: str, name_variants: list[str],
    known_laws: set[str],
) -> dict | None:
    """Convert one Nexus hit into a case row, or None when it is not relevant."""
    if str(hit.get("tipoInformacion", "")) != "Resolución Judicial":
        return None
    court = hit.get("despacho", "")
    jurisdiction = jurisdiction_for(court)
    if jurisdiction is None:
        return None

    content = hit.get("content", "")
    terms = matched_terms(content)
    if not mentions_municipality(content, name_variants) or not terms:
        return None

    document_id = str(hit.get("idDocument", "")).strip()
    descriptors = hit.get("descriptores") or ""
    if isinstance(descriptors, list):
        descriptors = ", ".join(str(item) for item in descriptors)
    document_type = str(hit.get("tipoDocumento", "")).upper()

    return {
        "id": f"{document_id}:{cedula}",
        "id_documento": document_id,
        "numero_expediente": format_expediente(hit.get("expediente")),
        "numero_resolucion": str(hit.get("numeroDocumento", "")).strip(),
        "tribunal": court,
        "jurisdiccion": jurisdiction,
        "tipo_caso": "extracto de jurisprudencia" if document_type == "EXT" else "sentencia",
        "fecha_interposicion": "",
        "fecha_resolucion": parse_nexus_date(hit.get("date")),
        "estado": "resolución publicada",
        "demandante": "",
        "demandado": "",
        "cedula_institucion": cedula,
        "nombre_institucion": institution_name,
        "materia": str(descriptors),
        "resumen_resolucion": "",
        "texto_completo": "",
        "monto_disputado": "",
        "moneda": "",
        "leyes_citadas": ",".join(extract_laws(content, known_laws)),
        "procedimiento_sicop": ",".join(extract_sicop_procedures(content)),
        "etiquetas": ",".join(terms),
        "url_nexus": f"{NEXUS_DOCUMENT_URL}/{document_id}" if document_id else "",
    }


def search_page(session: requests.Session, query: str, page: int) -> dict:
    body = {
        "q": query, "nq": "", "advanced": False, "facets": "", "size": PAGE_SIZE,
        "page": page, "exp": "", "isFav": False, "isCart": False,
        "sort": {"field": "fecha", "order": "desc"},
    }
    for attempt in range(1, MAX_RETRIES + 1):
        response = session.post(NEXUS_API, json=body, timeout=120)
        time.sleep(CRAWL_DELAY_SECONDS)
        if response.status_code in {429, 500, 502, 503, 504}:
            delay = 10 * attempt
            log.warning("Nexus HTTP %d; retrying in %ds", response.status_code, delay)
            time.sleep(delay)
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError("Nexus kept returning errors")


def fetch_institution_cases(
    session: requests.Session, cedula: str, known_laws: set[str]
) -> list[dict]:
    institution_name, variants = MUNICIPALITIES[cedula]
    query = build_query(variants)
    rows: dict[str, dict] = {}
    collected = 0
    page = 1
    while True:
        payload = search_page(session, query, page)
        hits = payload.get("hits") or []
        total = int(payload.get("total") or 0)
        for hit in hits:
            row = build_case_row(hit, cedula, institution_name, variants, known_laws)
            if row:
                rows[row["id"]] = row
        collected += len(hits)
        log.info(
            "  %s page %d: %d hits (%d/%d collected, %d relevant)",
            institution_name, page, len(hits), collected, total, len(rows),
        )
        if not hits or collected >= total:
            break
        page += 1
    return list(rows.values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cedula", help="Fetch a single institution")
    args = parser.parse_args()

    cedulas = [args.cedula] if args.cedula else list(MUNICIPALITIES)
    unknown = [cedula for cedula in cedulas if cedula not in MUNICIPALITIES]
    if unknown:
        parser.error(f"Unknown institution(s): {', '.join(unknown)}")

    known_laws = load_law_numbers()
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "User-Agent": "observatorio-gasto-publico/1.0 (public procurement transparency research)",
    })

    fetched: dict[str, list[dict]] = {}
    for cedula in cedulas:
        log.info("Fetching %s (%s)", MUNICIPALITIES[cedula][0], cedula)
        fetched[cedula] = fetch_institution_cases(session, cedula, known_laws)

    new_cases = pd.DataFrame(
        [row for rows in fetched.values() for row in rows], columns=CASE_COLUMNS
    )
    if OUTPUT_PATH.exists() and args.cedula:
        existing = pd.read_csv(OUTPUT_PATH, sep=";", dtype=str, keep_default_na=False)
        existing = existing[~existing["cedula_institucion"].isin(cedulas)]
        new_cases = pd.concat([existing, new_cases], ignore_index=True)

    if new_cases.empty:
        raise SystemExit("Nexus returned no relevant cases; keeping the existing file")

    new_cases = new_cases.sort_values(
        ["cedula_institucion", "fecha_resolucion"], ascending=[True, False]
    )
    temporary_path = OUTPUT_PATH.with_suffix(".tmp")
    new_cases[CASE_COLUMNS].to_csv(temporary_path, sep=";", index=False, encoding="utf-8")
    temporary_path.replace(OUTPUT_PATH)
    data_manifest.stamp(OUTPUT_PATH)
    log.info("Saved %d cases to %s", len(new_cases), OUTPUT_PATH.name)
    log.info("\n%s", new_cases["nombre_institucion"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
