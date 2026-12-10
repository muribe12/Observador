"""Nine regidor journeys end to end in a real browser (desktop, tablet and mobile), with console checks.

Needs a running app, Playwright and Chromium (not runtime dependencies):

    streamlit run streamlit_app/streamlit_app.py --server.port 8501
    python streamlit_app/validate_user_journeys.py --url http://localhost:8501 [escritorio tableta movil]

Journeys: municipality + anomalies, process duration, open stages from the summary, stage filter +
expediente, supplier legal nature, why an anomaly was flagged, atypical durations, sources/period/update
date (checked against data/data_manifest.json) and going back to the summary keeping municipality and
year. Exit code 1 when any check fails or the browser console reports errors.
"""

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from dashboard_navigation import DESTINATIONS, PRIMARY_DESTINATIONS, plain_label

BASE = "http://localhost:8501"
MANIFEST = Path(__file__).parent / "data" / "data_manifest.json"
VIEWPORTS = (("escritorio", 1366, 900), ("tableta", 820, 1180), ("movil", 390, 844))
MUNI = "Desamparados"
RESULTS = []
CONSOLE = {}


def settle(page, extra=1200):
    page.wait_for_timeout(1200)
    try:
        page.wait_for_function("document.querySelectorAll('[data-stale=true]').length === 0", timeout=60000)
    except Exception:
        pass
    page.wait_for_timeout(extra)


class Rec:
    def __init__(self, viewport, scenario):
        self.v, self.s = viewport, scenario

    def __call__(self, step, ok, detail=""):
        RESULTS.append((self.v, self.s, step, bool(ok), str(detail)[:230]))


def nav(page, key):
    destination = next(item for item in DESTINATIONS if item.key == key)
    if destination in PRIMARY_DESTINATIONS:
        page.locator(f".st-key-nav_{key} button").click()
    else:
        page.locator(".st-key-dashboard_page_shortcut [data-baseweb=select]").click()
        page.get_by_role("option", name=plain_label(destination.page), exact=True).click()
    settle(page)


def open_sidebar(page):
    opener = page.get_by_role("button", name="Abrir la barra lateral")
    if opener.count() and opener.first.is_visible():
        opener.first.click(); page.wait_for_timeout(800)
        return True
    return False


def close_sidebar(page):
    closer = page.get_by_role("button", name="Cerrar la barra lateral")
    if closer.count() and closer.first.is_visible() and page.viewport_size["width"] < 800:
        closer.first.click(); page.wait_for_timeout(600)


def select_institution(page, fragment):
    open_sidebar(page)
    page.locator(".st-key-dashboard_institution [data-baseweb=select]").first.click()
    page.wait_for_timeout(500)
    page.get_by_role("option", name=re.compile(fragment)).first.click()
    settle(page)
    close_sidebar(page)


def pick_year(page, year):
    open_sidebar(page)
    box = page.locator(".st-key-dashboard_years")
    clear = box.get_by_role("button", name="Borrar todo")
    if clear.count():
        clear.first.click(); page.wait_for_timeout(800)
    box.locator("[data-baseweb=select]").first.click()
    page.wait_for_timeout(500)
    page.get_by_role("option", name=str(year), exact=True).first.click()
    page.keyboard.press("Escape")
    settle(page)
    close_sidebar(page)


def institution_in_header(page):
    return page.locator(".observador-header").first.inner_text().replace("\n", " ")


def active_nav(page):
    btn = page.locator(".st-key-obs_main_nav button[aria-current=page]")
    if btn.count():
        return btn.first.locator("p").first.inner_text().strip()
    key = page.locator(".obs-nav-status").get_attribute("data-active-destination")
    return next((item.label for item in DESTINATIONS if item.key == key), None)


def frame_rows(page):
    return page.evaluate("""() => [...document.querySelectorAll('[data-testid=stDataFrame] table[aria-rowcount]')]
        .map(t => parseInt(t.getAttribute('aria-rowcount'), 10) - 1)""")


def banner_text(page):
    b = page.locator(".st-key-obs_drill_banner .obs-drill-banner")
    return b.first.inner_text().replace("\n", " | ") if b.count() else ""


def number_in(text):
    m = re.search(r"([\d,]+)", text)
    return int(m.group(1).replace(",", "")) if m else None


def dialog_text(page):
    d = page.locator("[role=dialog]")
    return d.first.inner_text().replace("\n", " | ") if d.count() else ""


def scenario_1(page, R):
    select_institution(page, MUNI)
    R("seleccionar municipalidad", MUNI in institution_in_header(page), institution_in_header(page)[:80])
    nav(page, "anomalies")
    R("menú activo = Anomalías", active_nav(page) == "Explorar anomalías", active_nav(page))
    heading = page.get_by_role("heading", name=re.compile("Estadísticamente Inusuales"))
    R("sección de anomalías visible", heading.count() > 0 and heading.first.is_visible())
    R("tabla de anomalías con filas", any(n > 0 for n in frame_rows(page)), frame_rows(page)[:4])
    # keyboard: back to summary and reach Anomalías with Tab/Enter only
    nav(page, "summary")
    page.locator(".st-key-obs_main_nav").get_by_role("button", name="Explorar anomalías", exact=True).first.focus()
    page.keyboard.press("Enter"); settle(page)
    R("teclado: Enter en 'Anomalías'", active_nav(page) == "Explorar anomalías", active_nav(page))


def scenario_2(page, R):
    nav(page, "duration")
    R("menú activo = Duración", active_nav(page) == "Duración de procesos", active_nav(page))
    R("sección de plazos", page.get_by_text("Procesos que requieren atención por su plazo").first.is_visible())
    counters = page.evaluate("""() => [...document.querySelectorAll('[data-testid=stMetricLabel]')].map(e => e.innerText).filter(t => /Plazo|rango|referencia|evaluado/.test(t))""")
    R("contadores por clase de plazo", len(counters) >= 6, counters)
    R("explicación del criterio", page.get_by_text("¿Cómo se clasifica el plazo?").first.is_visible())


def scenario_3(page, R):
    nav(page, "summary")
    btn = page.get_by_role("button", name=re.compile(r"^Desierto: [\d,]+")).first
    ok = btn.count() > 0
    R("indicador de etapa abierta en el Resumen", ok, btn.inner_text() if ok else "no encontrado")
    if not ok:
        return None
    n = number_in(btn.inner_text().split(":")[-1])
    btn.scroll_into_view_if_needed(); btn.focus(); page.keyboard.press("Enter"); settle(page, 2200)
    text = banner_text(page)
    R("llega a Adjudicaciones abiertas por etapa", "Estado: Desierto" in text, text[:140])
    R("la municipalidad se mantiene", MUNI in institution_in_header(page))
    rows = [r for r in frame_rows(page) if r > 0]
    R(f"registros individuales = {n}", n in rows, f"filas visibles {rows}")
    return n


def scenario_4(page, R):
    stage_nav = page.locator(".st-key-obs_stage_nav button")
    R("selector de etapas visible", stage_nav.count() >= 3, stage_nav.count())
    labels = [stage_nav.nth(i).inner_text().strip() for i in range(stage_nav.count())]
    other = next((i for i, l in enumerate(labels) if re.match(r"^(Infructuoso|Sin efecto|Adjudicado)", l) and not l.endswith(": 0")), None)
    if other is None:
        R("cambiar de etapa sin volver al resumen", False, labels); return
    n = number_in(labels[other].split(":")[-1])
    stage_nav.nth(other).click(); settle(page, 2000)
    R("cambió de etapa sin volver al resumen", active_nav(page) == "Revisar contrataciones" or page.get_by_text("Estado:").first.is_visible(), active_nav(page))
    R(f"tabla con {n} registros", n in [r for r in frame_rows(page) if r > 0], frame_rows(page)[:4])
    pick = page.locator(".st-key-obs_open_sin_adjudicar")
    R("acceso al expediente (selector accesible)", pick.count() > 0)
    page.get_by_role("button", name="Ver detalle del procedimiento").first.click(); settle(page, 2200)
    d = dialog_text(page)
    R("se abre el expediente", "Detalles" in d and "Volver a los resultados" in d, d[:100])
    R("expediente indica etapa y estado", "Etapa:" in d and "Estado oficial:" in d)
    page.keyboard.press("Escape"); settle(page)
    R("Esc cierra y conserva la vista", page.locator("[role=dialog]").count() == 0 and MUNI in institution_in_header(page))


def scenario_5(page, R):
    nav(page, "suppliers")
    R("menú activo = Proveedores", active_nav(page) == "Investigar proveedores", active_nav(page))
    ficha = page.locator("section.obs-detail-group", has_text="Ficha del proveedor").first
    name = ficha.locator("dd").first.inner_text().split("\n")[0].strip()
    word = next((w for w in name.split() if len(w) > 4), name)
    box = page.get_by_label("Buscar proveedor")
    box.fill(word); box.press("Enter"); settle(page, 2200)
    chip = page.get_by_text("Filtros activos").first
    R("filtro de búsqueda activo", chip.count() > 0 and chip.is_visible(), word)
    ficha = page.locator("section.obs-detail-group", has_text="Ficha del proveedor").first
    text = ficha.inner_text().replace("\n", " | ")
    kinds = ("Persona física nacional", "Persona jurídica nacional", "Persona física extranjera",
             "Persona jurídica extranjera", "DIMEX", "No identificado")
    kind = next((k for k in kinds if "Naturaleza jurídica | " + k in text or ("Naturaleza jurídica" in text and k in text)), None)
    R("ficha muestra naturaleza jurídica", kind is not None, kind)
    R("ficha muestra fuente y fecha", "Fuente: SICOP" in text and "Fecha de actualización" in text)
    R("sanción sin fuente no se marca", "Sin información" in text and "sancionado" not in text.lower())
    page.get_by_role("button", name="Limpiar filtros de proveedores").first.click(); settle(page)
    R("limpiar filtro de búsqueda", page.get_by_label("Buscar proveedor").input_value() == "")


def scenario_6(page, R):
    nav(page, "anomalies")
    btn = page.get_by_role("button", name="¿Por qué se marcó?").first
    R("botón '¿Por qué se marcó?' presente", btn.count() > 0)
    btn.focus(); page.keyboard.press("Enter"); settle(page, 2500)
    panel = page.locator(".obs-explain").first
    t = panel.inner_text().replace("\n", " | ") if panel.count() else ""
    R("panel de explicación", "Este registro fue señalado porque" in t, t[:100])
    R("lenguaje neutral (alerta, no confirmación)", "no es una confirmación de irregularidad" in t)
    R("valor observado, referencia y regla", all(k in t for k in ("Valor observado", "Referencia", "Regla aplicada")))
    page.get_by_role("button", name=re.compile("Abrir expediente")).first.click(); settle(page, 2500)
    d = dialog_text(page)
    R("abre el expediente relacionado", "Detalles" in d, d[:80])
    page.locator("[role=dialog]").get_by_role("tab", name="Alertas", exact=True).click(); page.wait_for_timeout(1200)
    d = dialog_text(page)
    R("el expediente repite la explicación", "Este registro fue señalado porque" in d)
    page.locator("[role=dialog]").get_by_role("button", name=re.compile("Volver a los resultados")).first.click(); settle(page)
    R("volver conserva la vista de anomalías", active_nav(page) == "Explorar anomalías" and page.locator("[role=dialog]").count() == 0, active_nav(page))


def scenario_7(page, R):
    nav(page, "summary")
    btn = page.get_by_role("button", name=re.compile(r"^Ver los [\d,]+ procesos con plazo atípico"))
    ok = btn.count() > 0
    R("tarjeta de plazos atípicos con acceso", ok)
    if not ok:
        return None
    n = number_in(btn.first.inner_text())
    btn.first.focus(); page.keyboard.press("Enter"); settle(page, 2500)
    R("llega a Duración con filtro", "plazo atípico" in banner_text(page).lower(), banner_text(page)[:120])
    R(f"{n} procesos listados", n in [r for r in frame_rows(page) if r > 0], frame_rows(page)[:4])
    page.get_by_role("button", name="Ver detalle del procedimiento").first.click(); settle(page, 2500)
    d = dialog_text(page)
    R("detalle con bloque 'Plazo del proceso'", "Plazo del proceso" in d and "Clasificación del plazo" in d, d[:60])
    R("fechas de inicio y fin del cálculo", "Calculada del" in d)
    page.keyboard.press("Escape"); settle(page)
    return n


def scenario_8(page, R):
    nav(page, "summary")
    block = page.locator(".st-key-obs_provenance_resumen")
    text = block.locator(".obs-prov").inner_text().replace("\n", " ")
    R("fuentes y fecha en la vista", "Fuentes:" in text and "Datos actualizados:" in text, text[:120])
    R("aviso de contraste con expedientes oficiales", "no sustituye el expediente oficial" in text)
    block.locator("summary").first.click(); page.wait_for_timeout(900)
    table = block.locator("table").first.inner_text().replace("\n", " ")
    R("tabla con período y actualización", "Período cubierto" in table and "Última actualización" in table)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    from datetime import datetime
    moment = datetime.fromisoformat(manifest["3014042048_adjudicaciones.parquet"]["updated_at"])
    R("fecha coincide con el registro de descargas", f"{moment:%d/%m/%Y %H:%M}" in table, f"{moment:%d/%m/%Y %H:%M}")
    R("nota metodológica visible", block.get_by_text("Nota metodológica").first.is_visible())
    page.get_by_role("tab", name="📖 Glosario", exact=True).first.click(); settle(page)
    R("Glosario lista las fuentes", page.get_by_text("Contraloría General de la República").first.count() > 0)


def scenario_9(page, R):
    pick_year(page, 2024)
    nav(page, "summary")
    chips = page.locator(".obs-filter-summary").first.inner_text()
    R("filtro de año aplicado", "Años: 2024" in chips, chips.replace("\n", " ")[:100])
    btn = page.get_by_role("button", name=re.compile(r"^Ver los [\d,]+ procesos con plazo atípico"))
    if btn.count() == 0:
        btn = page.get_by_role("button", name=re.compile(r"^Ver las [\d,]+ adjudicaciones")).first
    else:
        btn = btn.first
    btn.click(); settle(page, 2500)
    back = page.get_by_role("button", name="← Volver al Resumen Ejecutivo")
    R("botón de regreso visible", back.count() > 0 and back.first.is_visible())
    back.first.focus(); page.keyboard.press("Enter"); settle(page, 2500)
    R("regresa al Resumen", active_nav(page) == "Resumen ejecutivo", active_nav(page))
    R("municipalidad conservada", MUNI in institution_in_header(page))
    chips = page.locator(".obs-filter-summary").first.inner_text()
    R("año conservado", "Años: 2024" in chips, chips.replace("\n", " ")[:100])


def keyboard_pass(page, R):
    page.goto(BASE, wait_until="domcontentloaded")
    page.wait_for_selector(".st-key-obs_main_nav", timeout=180000); settle(page)
    seen, stuck = [], 0
    for _ in range(35):
        page.keyboard.press("Tab")
        info = page.evaluate("document.activeElement ? document.activeElement.tagName + '|' + (document.activeElement.getAttribute('aria-label') || document.activeElement.innerText || '').slice(0, 30) : ''")
        if seen and info == seen[-1]:
            stuck += 1
        seen.append(info)
    R("Tab recorre 35 elementos sin trampa", stuck < 3 and len(set(seen)) > 20, f"únicos={len(set(seen))}")
    R("primer Tab = enlace de salto", seen[0].startswith("A|Saltar"), seen[0])


def run_viewport(browser, name, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:160]))
    page.on("console", lambda m: errors.append("console." + m.type + ": " + m.text[:160]) if m.type in ("error",) else None)
    page.on("requestfailed", lambda r: errors.append("requestfailed: " + r.url[:100]) if "stream" not in r.url else None)
    page.goto(BASE, wait_until="domcontentloaded")
    page.wait_for_selector(".st-key-obs_main_nav", timeout=180000); settle(page)
    steps = [("E1 municipalidad y anomalías", scenario_1), ("E2 duración de procesos", scenario_2),
             ("E3 adjudicaciones abiertas", scenario_3), ("E4 etapa y expediente", scenario_4),
             ("E5 proveedor", scenario_5), ("E6 anomalía explicada", scenario_6),
             ("E7 plazos atípicos", scenario_7), ("E8 fuentes", scenario_8), ("E9 regreso", scenario_9)]
    for title, fn in steps:
        R = Rec(name, title)
        try:
            fn(page, R)
        except Exception as exc:
            R("EXCEPCIÓN", False, str(exc).splitlines()[0][:200])
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
    # separate keyboard pass in a fresh load
    keyboard_pass(page, Rec(name, "Teclado"))
    overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
    Rec(name, "Responsivo")("sin desbordamiento horizontal", not overflow)
    CONSOLE[name] = errors
    page.close()


def main():
    global BASE
    args = sys.argv[1:]
    if "--url" in args:
        BASE = args[args.index("--url") + 1].rstrip("/")
        args = [a for i, a in enumerate(args) if a != "--url" and (i == 0 or args[i - 1] != "--url")]
    only = set(args)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, w, h in VIEWPORTS:
            if only and name not in only:
                continue
            run_viewport(browser, name, w, h)
        browser.close()
    for v, s, step, ok, detail in RESULTS:
        print(f"{v:<10}|{s:<30}|{'OK  ' if ok else 'FAIL'}|{step}|{detail}")
    print("\nCONSOLA")
    for v, errs in CONSOLE.items():
        print(v, len(errs), sorted(set(errs))[:6])
    fails = [r for r in RESULTS if not r[3]]
    print(f"\nTOTAL {len(RESULTS)} verificaciones, {len(fails)} fallidas")
    return 1 if fails or any(CONSOLE.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
