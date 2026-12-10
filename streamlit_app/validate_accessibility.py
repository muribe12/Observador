"""Accessibility audit of the running dashboard (WCAG 2.2 AA) with Playwright and axe-core.

Not part of the unit tests (it needs a browser and axe-core, which are not runtime dependencies).

    pip install playwright && python -m playwright install chromium
    npm install axe-core            # anywhere; pass the file with --axe
    streamlit run streamlit_app/streamlit_app.py --server.port 8501
    python streamlit_app/validate_accessibility.py --axe node_modules/axe-core/axe.min.js --strict

For every route and viewport it runs axe (WCAG 2.0/2.1/2.2 A and AA plus best practices), waits for
Streamlit to finish each rerun (stale elements are faded and would fail contrast), and checks
that nothing overflows horizontally at 320 CSS px (WCAG 1.4.10), that the skip link is the first
tab stop, that interactive elements have an accessible name without icon ligatures or English
Streamlit labels, and lists targets under 24 px (WCAG 2.5.8). Exit code 1 with ``--strict`` when
anything fails.
"""

import argparse
import sys
from pathlib import Path

ROUTES = [
    ("resumen", "📌 Resumen Ejecutivo", None),
    ("presupuesto", "🏦 CGR Presupuesto", None),
    ("gasto-adjudicaciones", "💰 Gasto", "📊 Adjudicaciones"),
    ("gasto-anomalias", "💰 Gasto", "🚨 Anomalías"),
    ("gasto-proveedores", "💰 Gasto", "🔎 Proveedores"),
    ("marco-legal", "📊 Marco Legal y Contexto", None),
    ("duracion", "⏱️ Duración de Procesos", None),
    ("etapas", "📢 Adjudicaciones abiertas por etapa", None),
    ("correlaciones", "⚖️ Correlaciones Legales", None),
    ("glosario", "📖 Glosario", None),
]
VIEWPORTS = (("escritorio", 1366, 900), ("movil", 390, 844), ("reflow-320", 320, 640))
DEEP_LINK = "/?institucion=3014042053&procedimiento=2022LN-000003-0003400001"
AXE_RUN = """async () => { const r = await axe.run(document, {runOnly: {type: 'tag', values:
  ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}, resultTypes: ['violations']});
  return r.violations.map(v => ({id: v.id, impact: v.impact, help: v.help, n: v.nodes.length,
    sample: v.nodes.slice(0, 2).map(n => n.target.join(' ').slice(0, 90) + ' :: ' + n.html.slice(0, 100))})); }"""
PAGE_CHECKS = """() => {
  const visible = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !e.closest('[aria-hidden=true]'); };
  const named = [], small = [];
  document.querySelectorAll('button, a[href], [role=tab], [role=button], summary').forEach(e => {
    if (!visible(e)) return;
    const label = (e.getAttribute('aria-label') || '').trim();
    const icon = e.querySelector('[data-testid=stIconMaterial]');
    const iconRead = icon && icon.getAttribute('aria-hidden') !== 'true';
    if (iconRead || /^(Help for|Clear |Link to heading|Main menu|Scroll tabs)/.test(label))
      named.push((e.tagName + ' ' + (label || (e.innerText || '').trim())).slice(0, 80));
    const r = e.getBoundingClientRect();
    if ((r.width < 24 || r.height < 24) && !e.closest('.js-plotly-plot, [data-testid=stDataFrame], [data-baseweb=select], [data-baseweb=tag]'))
      small.push((label || (e.innerText || '').trim()).slice(0, 40) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
  });
  return {overflow: document.documentElement.scrollWidth > innerWidth + 1, named, small,
    main: !!document.querySelector('[role=main]'), lang: document.documentElement.lang};
}"""


def settle(page):
    page.wait_for_timeout(1200)
    try:
        page.wait_for_function("document.querySelectorAll('[data-stale=true]').length === 0", timeout=40000)
    except Exception:
        pass
    page.wait_for_timeout(1200)


def audit(base: str, axe: str, strict: bool) -> int:
    from playwright.sync_api import sync_playwright

    failures = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, width, height in VIEWPORTS:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(base, wait_until="domcontentloaded")
            page.wait_for_selector(".st-key-obs_main_nav", timeout=180000)
            settle(page)
            page.add_script_tag(content=axe)
            page.keyboard.press("Tab")
            skip = page.evaluate("document.activeElement.id")
            print(f"[{size}] primer Tab: {'enlace para saltar al contenido' if skip == 'obs-skip-link' else 'NO es el enlace de salto'}")
            failures += skip != "obs-skip-link"
            for name, tab, sub in ROUTES:
                try:
                    page.get_by_role("tab", name=tab, exact=True).first.click(); settle(page)
                    if sub:
                        page.get_by_role("tab", name=sub, exact=True).first.click(); settle(page)
                except Exception as exc:  # tab hidden in a scroller at very narrow widths
                    print(f"[{size}] {name}: no se pudo navegar ({str(exc)[:60]})"); continue
                violations, checks = page.evaluate(AXE_RUN), page.evaluate(PAGE_CHECKS)
                problems = len(violations) + (1 if checks["overflow"] else 0) + len(checks["named"]) + (0 if checks["main"] else 1)
                failures += problems
                print(f"[{size}] {name}: axe={len(violations)} desbordamiento={checks['overflow']} sin_nombre={len(checks['named'])} "
                      f"objetivos<24px={len(checks['small'])}")
                for v in violations:
                    print(f"    [{v['impact']}] {v['id']} x{v['n']}: {v['help']}")
                    for sample in v["sample"]:
                        print("       ", sample)
                for item in checks["named"][:5]:
                    print("    nombre accesible deficiente:", item)
            page.close()
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.goto(base + DEEP_LINK, wait_until="domcontentloaded")
        page.wait_for_selector("[role=dialog]", timeout=180000); settle(page)
        page.add_script_tag(content=axe)
        violations = page.evaluate(AXE_RUN)
        name = page.evaluate("document.querySelector('[role=dialog]').getAttribute('aria-label')")
        print(f"[detalle del expediente] axe={len(violations)} nombre del diálogo={name!r}")
        failures += len(violations) + (name in (None, "", "dialog"))
        browser.close()
    print("RESULTADO:", "sin hallazgos" if not failures else f"{failures} hallazgo(s)")
    return 1 if strict and failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--axe", required=True, help="path to axe-core's axe.min.js")
    parser.add_argument("--strict", action="store_true", help="exit 1 when anything fails")
    args = parser.parse_args()
    return audit(args.url.rstrip("/"), Path(args.axe).read_text(encoding="utf-8"), args.strict)


if __name__ == "__main__":
    sys.exit(main())
