"""Capture the running local dashboard in a separate Edge DevTools session."""

import argparse
import asyncio
import base64
from io import BytesIO
import json
from pathlib import Path
import time
import urllib.request

import pandas as pd
from PIL import Image
from websockets.asyncio.client import connect
from dashboard_navigation import PRIMARY_DESTINATIONS, plain_label


VIEWPORTS = [(1920, 1080), (1440, 900), (1366, 768), (768, 1024), (390, 844)]
HOME = "📌 Resumen Ejecutivo"
GASTO = "💰 Gasto"
OPEN = "📢 Adjudicaciones abiertas por etapa"
LEGAL = "⚖️ Correlaciones Legales"
ROUTES = [
    ("executive", HOME, None, None),
    ("cgr-overview", "🏦 CGR Presupuesto", "dashboard_cgr_page_3014042053", "📈 Evolución anual"),
    ("cgr-accounts", "🏦 CGR Presupuesto", "dashboard_cgr_page_3014042053", "📋 Detalle por cuenta"),
    ("awards", GASTO, "dashboard_gasto_page", "📊 Adjudicaciones"),
    ("anomalies", GASTO, "dashboard_gasto_page", "🚨 Anomalías"),
    ("suppliers", GASTO, "dashboard_gasto_page", "🔎 Proveedores"),
    ("bidders", GASTO, "dashboard_gasto_page", "📨 Oferentes"),
    ("awards-no-contract", GASTO, "dashboard_gasto_page", "📋 Adjudicado sin Contrato"),
    ("legal-context", "📊 Marco Legal y Contexto", None, None),
    ("timing", "⏱️ Duración de Procesos", None, None),
    ("open-detail", OPEN, "dashboard_etapas_page", "📢 Sin Adjudicar"),
    ("open-recent", OPEN, "dashboard_etapas_page", "📢 Sin Adjudicar"),
    ("contract-no-order", OPEN, "dashboard_etapas_page", "📝 Contrato sin Orden de Pedido"),
    ("laws", LEGAL, "dashboard_legal_page", "📜 Leyes (SINALEVI)"),
    ("cases", LEGAL, "dashboard_legal_page", "⚖️ Casos (Nexus)"),
    ("audits", LEGAL, "dashboard_legal_page", "🔍 Informes (Contraloría)"),
    ("correlations", LEGAL, "dashboard_legal_page", "🔗 Correlaciones"),
    ("glossary", "📖 Glosario", None, None),
]

GEOMETRY = r"""(() => {
    const main=document.querySelector('[data-testid=stMain]');
    const canvas=document.querySelector('[data-testid=stMainBlockContainer]');
    const visible=e=>e.getBoundingClientRect().width>0 && e.getBoundingClientRect().height>0;
    const box=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}};
    const cards=[...document.querySelectorAll('[data-testid=stMetric],.cgr-kpi-card')].filter(visible);
    const groups=new Map();
    for(const card of cards){
        const group=card.closest('[data-testid=stHorizontalBlock],.cgr-kpi-grid');
        if(!groups.has(group))groups.set(group,[]);
        groups.get(group).push(card);
    }
    const unevenRows=[];
    for(const group of groups.values()){
        const rows=new Map();
        for(const e of group){const r=box(e),key=Math.round(r.y/3)*3;if(!rows.has(key))rows.set(key,[]);rows.get(key).push(r.h)}
        for(const heights of rows.values())if(Math.max(...heights)-Math.min(...heights)>2)unevenRows.push(heights);
    }
    const truncations=cards.flatMap(c=>[...c.querySelectorAll('[data-testid=stMetricLabel] p,[data-testid=stMetricValue] > div,[data-testid=stMetricDelta] *,.cgr-kpi-value')])
        .filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.textContent.trim());
    const outOfBounds=[...document.querySelectorAll('[data-testid=stMetric],[data-testid=stPlotlyChart],[data-testid=stDataFrame],.cgr-kpi-card')]
        .filter(visible).filter(e=>{if(e.closest('.st-key-provider_category_plot'))return false;
            const r=box(e),p=box(e.closest('[data-testid=stColumn]')||canvas);return r.x<p.x-2||r.right>p.right+2})
        .map(e=>({type:e.getAttribute('data-testid')||e.className,box:box(e)}));
    const chartIssues=[];
    const plots=[...document.querySelectorAll('.js-plotly-plot')].filter(visible);
    for(const plot of plots){
        const r=box(plot);
        const clipped=[...plot.querySelectorAll('.gtitle,.annotation-text,.ytick text,.xtick text,.bartext')].filter(visible)
            .filter(t=>{const b=box(t);return b.x<r.x-2||b.right>r.right+2||b.y<r.y-2||b.bottom>r.bottom+2})
            .map(t=>t.textContent.trim());
        const annotations=[...plot.querySelectorAll('.annotation-text')].filter(visible);
        const collisions=[];
        for(let i=0;i<annotations.length;i++)for(let j=i+1;j<annotations.length;j++){
            const a=box(annotations[i]),b=box(annotations[j]);
            if(Math.min(a.right,b.right)-Math.max(a.x,b.x)>3 && Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y)>3)
                collisions.push([annotations[i].textContent,annotations[j].textContent]);
        }
        if(plot.closest('.st-key-provider_category_plot')){
            const ticks=[...plot.querySelectorAll('.yaxislayer-above text')].filter(visible);
            for(let i=0;i<ticks.length;i++)for(let j=i+1;j<ticks.length;j++){
                if(ticks[i].parentElement.getAttribute('class')!==ticks[j].parentElement.getAttribute('class'))continue;
                const a=box(ticks[i]),b=box(ticks[j]);
                if(Math.min(a.right,b.right)-Math.max(a.x,b.x)>2 && Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y)>2)
                    collisions.push([ticks[i].textContent,ticks[j].textContent]);
            }
        }
        if(clipped.length||collisions.length)chartIssues.push({title:plot.layout?.title?.text,clipped,collisions});
    }
    const columns=[...document.querySelectorAll('[data-testid=stHorizontalBlock]')].filter(visible).map(row=>{
        const cols=[...row.children].filter(e=>e.matches('[data-testid=stColumn]')&&visible(e));
        return cols.map(box);
    });
    const overlappingColumns=columns.filter(row=>row.some((a,i)=>row.slice(i+1).some(b=>
        Math.min(a.right,b.right)-Math.max(a.x,b.x)>2 && Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y)>2)));
    const dialog=document.querySelector('[role=dialog]');
    return {
        viewport:{width:innerWidth,height:innerHeight},
        documentOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+2,
        mainOverflow:main.scrollWidth>main.clientWidth+2,
        cards:cards.length,plots:plots.length,tables:[...document.querySelectorAll('[data-testid=stDataFrame]')].filter(visible).length,
        unevenRows,truncations,outOfBounds,chartIssues,overlappingColumns,
        fixedLogo:getComputedStyle(document.getElementById('fa-footer-logo')||document.body).position==='fixed',
        dialog:dialog?box(dialog):null,
        error:document.querySelector('[data-testid=stException]')?.innerText.slice(0,200),
        columns
    };
})()"""


class Browser:
    def __init__(self, socket):
        self.socket = socket
        self.sequence = 0

    async def command(self, method, params=None):
        self.sequence += 1
        await self.socket.send(json.dumps({"id": self.sequence, "method": method, "params": params or {}}))
        while True:
            response = json.loads(await self.socket.recv())
            if response.get("id") == self.sequence:
                if "error" in response:
                    raise RuntimeError(response["error"])
                return response.get("result", {})

    async def evaluate(self, expression):
        response = await self.command("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        if "exceptionDetails" in response:
            raise RuntimeError(response["exceptionDetails"])
        return response.get("result", {}).get("value")

    async def settle(self):
        deadline = time.monotonic() + 120
        stable = None
        while time.monotonic() < deadline:
            ready = await self.evaluate(
                "document.querySelector('.stApp')?.getAttribute('data-test-script-state')==='notRunning'"
                "&&document.querySelector('.stApp')?.getAttribute('data-test-connection-state')==='CONNECTED'"
            )
            if ready:
                stable = stable or time.monotonic()
                if time.monotonic() - stable > 0.8:
                    error = await self.evaluate("document.querySelector('[data-testid=stException]')?.innerText")
                    if error:
                        raise RuntimeError(error)
                    return
            else:
                stable = None
            await asyncio.sleep(0.1)
        raise TimeoutError("Dashboard did not finish rendering")

    async def tab(self, label, key=None):
        scope = f".st-key-{key} [role=tablist]" if key else "[data-testid=stMain] [role=tablist]"
        changed = await self.evaluate(
            "(() => {const scope=" + json.dumps(scope) + ",name=" + json.dumps(label)
            + ";const lists=[...document.querySelectorAll(scope)];"
            "const t=lists.flatMap(l=>[...l.querySelectorAll('[role=tab]')])"
            ".find(e=>e.textContent.trim()===name&&e.getBoundingClientRect().width>0);"
            "if(!t)throw Error('Tab not found: '+name);if(t.getAttribute('aria-selected')==='true')return false;"
            "t.click();return true;})()"
        )
        if changed:
            await asyncio.sleep(0.15)
            await self.settle()

    async def route(self, route):
        name, page, key, subpage = route
        destination = next((item for item in PRIMARY_DESTINATIONS if item.page == page), None)
        if destination:
            await self.evaluate(
                "document.querySelector(" + json.dumps(f".st-key-nav_{destination.key} button") + ").click()"
            )
        else:
            await self.evaluate(
                "document.querySelector('.st-key-dashboard_page_shortcut input').focus()"
            )
            for kind in ("keyDown", "keyUp"):
                await self.command("Input.dispatchKeyEvent", {
                    "type": kind, "key": "ArrowDown", "code": "ArrowDown", "windowsVirtualKeyCode": 40,
                })
            await asyncio.sleep(0.2)
            await self.evaluate(
                "(() => {const option=[...document.querySelectorAll('[role=option]')]"
                ".find(e=>e.textContent.trim()===" + json.dumps(plain_label(page)) + ");"
                "if(!option)throw Error('Supporting view not found');option.click();})()"
            )
        await asyncio.sleep(0.2)
        await self.settle()
        if subpage:
            await self.tab(subpage, key)
        if name in ("open-detail", "open-recent"):
            await self.tab("🆕 Procedimientos Recientes" if name == "open-recent" else "📋 Detalle")

    async def screenshot(self):
        result = await self.command("Page.captureScreenshot", {"format": "png"})
        return Image.open(BytesIO(base64.b64decode(result["data"]))).convert("RGB")

    async def button(self, label):
        await self.evaluate(
            "(() => {const button=[...document.querySelectorAll('button')]"
            ".find(e=>e.textContent.trim()===" + json.dumps(label)
            + "&&e.getBoundingClientRect().width>0);"
            "if(!button)throw Error('Button not found');button.focus();})()"
        )
        await self.command("Input.dispatchKeyEvent", {
            "type": "keyDown", "key": "Enter", "code": "Enter", "text": "\r",
            "unmodifiedText": "\r", "windowsVirtualKeyCode": 13,
        })
        await self.command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter"})
        await asyncio.sleep(0.2)
        await self.settle()

    async def input(self, key, value):
        await self.evaluate(
            "(() => {const input=document.querySelector(" + json.dumps(f".st-key-{key} input")
            + ");if(!input)throw Error('Input not found');"
            "input.scrollIntoView({block:'center'});input.focus();})()"
        )
        await self.command("Input.dispatchKeyEvent", {
            "type": "keyDown", "key": "a", "code": "KeyA", "modifiers": 2, "windowsVirtualKeyCode": 65,
        })
        await self.command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "a", "code": "KeyA"})
        await self.command("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Backspace", "windowsVirtualKeyCode": 8})
        await self.command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Backspace", "windowsVirtualKeyCode": 8})
        if value:
            await self.command("Input.insertText", {"text": value})
        await self.command("Input.dispatchKeyEvent", {
            "type": "keyDown", "key": "Enter", "code": "Enter", "text": "\r",
            "unmodifiedText": "\r", "windowsVirtualKeyCode": 13,
        })
        await self.command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter"})
        await asyncio.sleep(0.3)
        await self.settle()

    async def panels(self, output, width, height):
        await self.route(ROUTES[0])
        results = []

        async def record(name):
            await asyncio.sleep(0.8)
            image = await self.screenshot()
            image.save(output / f"{name}-{width}x{height}.png")
            result = await self.evaluate(GEOMETRY)
            result.update(view=name, width=width, height=height)
            results.append(result)

        async def dismiss():
            await self.command("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape"})
            await self.command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape"})
            await asyncio.sleep(0.2)
            await self.settle()

        async def show_lookup():
            await self.evaluate(
                "document.querySelector('[data-testid=stExpandSidebarButton]')?.click()"
            )
            await asyncio.sleep(0.8)
            await self.evaluate(r"""(() => {
                const s=[...document.querySelectorAll('[data-testid=stSidebar] summary')]
                    .find(e=>e.textContent.includes('Investigar Procedimiento'));
                if(!s.closest('details').open)s.click();
            })()""")

        async def hide_sidebar():
            await self.evaluate(
                "(() => {const s=document.querySelector('[data-testid=stSidebar]');"
                "if(s?.getAttribute('aria-expanded')==='true')"
                "s.querySelector('[data-testid=stSidebarCollapseButton] button')?.click();})()"
            )
            await asyncio.sleep(0.8)

        await hide_sidebar()
        await self.button("Guía Rápida")
        await asyncio.sleep(2)
        await record("quick-guide")
        guide = await self.evaluate(r"""(() => {
            const f=document.querySelector('.st-key-quick_guide_content iframe'),d=f.contentDocument;
            return {sections:[...d.querySelectorAll('main section')].map(e=>e.id),
                overflow:d.documentElement.scrollWidth>d.documentElement.clientWidth+2,
                width:d.documentElement.clientWidth};
        })()""")
        results[-1]["embeddedGuide"] = guide
        menu_visible = await self.evaluate(r"""(() => {
            const d=document.querySelector('.st-key-quick_guide_content iframe').contentDocument;
            const button=[...d.querySelectorAll('button')].find(e=>e.textContent.trim()==='Menú');
            return !!button&&button.getBoundingClientRect().width>0;
        })()""")
        if menu_visible:
            await self.evaluate(
                "[...document.querySelector('.st-key-quick_guide_content iframe').contentDocument"
                ".querySelectorAll('button')].find(e=>e.textContent.trim()==='Menú').click()"
            )
            await record("guide-menu")
            results[-1]["embeddedGuide"] = await self.evaluate(r"""(() => {
                const d=document.querySelector('.st-key-quick_guide_content iframe').contentDocument;
                const links=[...d.querySelectorAll('#menu a')].map(e=>e.getBoundingClientRect());
                if(d.querySelector('.menu-toggle').getAttribute('aria-expanded')!=='true'
                    ||!links.length||links.some(r=>!r.width||!r.height))
                    throw Error('Guide menu did not expand');
                return {visibleLinks:links.length,overflow:
                    d.documentElement.scrollWidth>d.documentElement.clientWidth+2
                    ||links.some(r=>r.left<0||r.right>d.documentElement.clientWidth+2)};
            })()""")
            await self.evaluate(
                "[...document.querySelector('.st-key-quick_guide_content iframe').contentDocument"
                ".querySelectorAll('button')].find(e=>e.textContent.trim()==='Menú').click()"
            )
        for section in guide["sections"][1:]:
            await self.evaluate(
                "document.querySelector('.st-key-quick_guide_content iframe').contentDocument"
                ".getElementById(" + json.dumps(section) + ").scrollIntoView({block:'start',behavior:'instant'})"
            )
            await record(f"guide-{section}")
        await self.evaluate(
            "[...document.querySelector('.st-key-quick_guide_content iframe').contentDocument"
            ".querySelectorAll('#faq details')].filter(e=>!e.open)"
            ".forEach(e=>e.querySelector('summary').click())"
        )
        await record("guide-faq-expanded")
        await dismiss()
        await self.button("Preguntar al dashboard")
        await record("assistant-empty")
        await self.button("Preguntar sugerencia")
        if await self.evaluate("document.querySelectorAll('[data-testid=stChatMessage]').length") < 2:
            raise RuntimeError("The suggested question did not produce a conversation response")
        await record("assistant-answer")
        await self.button("Limpiar conversacion")
        await dismiss()
        await self.evaluate(
            "document.querySelector('[data-testid=stExpandSidebarButton]')?.click()"
        )
        await asyncio.sleep(0.8)
        await self.evaluate("document.querySelector('[data-testid=stSidebarContent]').scrollTop=0")
        await record("sidebar-filters")
        for needle, name in [("Guardar/Cargar Vistas", "sidebar-save-view"),
                             ("Fuentes, cobertura y alcance", "sidebar-sources")]:
            expression = (
                "[...document.querySelectorAll('[data-testid=stSidebar] summary')]"
                ".find(e=>e.textContent.includes(" + json.dumps(needle) + "))"
            )
            await self.evaluate(
                "(() => {const s=" + expression
                + ";if(!s.closest('details').open)s.click();"
                "s.scrollIntoView({block:'start',behavior:'instant'});})()"
            )
            await record(name)
            if name == "sidebar-save-view":
                await self.evaluate(
                    "(() => {const d=(" + expression + ").closest('details');"
                    "[...d.querySelectorAll('label')].find(e=>e.textContent.includes('Cargar vista guardada')).click();})()"
                )
                await self.settle()
                await record("sidebar-load-view")
                await self.evaluate(
                    "(() => {const d=(" + expression + ").closest('details');"
                    "[...d.querySelectorAll('label')].find(e=>e.textContent.includes('Guardar vista actual')).click();})()"
                )
                await self.settle()
            await self.evaluate("(" + expression + ").click()")
        await self.evaluate(r"""(() => {
            const s=[...document.querySelectorAll('[data-testid=stSidebar] summary')]
                .find(e=>e.textContent.includes('Guía de Lectura'));
            if(!s)throw Error('Help expander not found');if(!s.closest('details').open)s.click();
        })()""")
        for label, name in [("📚 Guías", "sidebar-guides"), ("📖 Glosario", "sidebar-glossary"),
                            ("🚨 Escalación", "sidebar-escalation")]:
            await self.evaluate(
                "(() => {const t=[...document.querySelectorAll('[data-testid=stSidebar] [role=tab]')]"
                ".find(e=>e.textContent.trim()===" + json.dumps(label)
                + ");t.click();t.scrollIntoView({block:'center'});})()"
            )
            await asyncio.sleep(0.2)
            await record(name)
            if name == "sidebar-glossary":
                await self.evaluate(r"""(() => {
                    const category=[...document.querySelectorAll('[data-testid=stSidebar] summary')]
                        .find(e=>e.textContent.includes('📂'));
                    if(!category.closest('details').open)category.click();
                    const term=category.closest('details').querySelector('details summary');
                    if(term&&!term.closest('details').open)term.click();
                    category.scrollIntoView({block:'start',behavior:'instant'});
                })()""")
                await record("sidebar-glossary-expanded")
                await self.input("glossary_search", "concentración")
                await record("sidebar-glossary-search")
                await self.input("glossary_search", "")
        procedures = pd.read_parquet(
            Path(__file__).parent / "data" / "3014042053_adjudicaciones.parquet",
            columns=["número de procedimiento"],
        )["número de procedimiento"].dropna()
        procedure = next(value for value in procedures if value.startswith("2025"))
        await show_lookup()
        await self.input("proc_lookup_input", procedure)
        found = await self.evaluate(
            "document.body.innerText.includes('Detalles de Procedimiento')"
            "&&!document.body.innerText.includes('No se encontró procedimiento')"
        )
        if not found:
            raise RuntimeError("Manual procedure detail did not open")
        await hide_sidebar()
        for label, name in [
            ("📋 Información General", "procedure-general"),
            ("📅 Línea de Tiempo", "procedure-timeline"),
            ("🚩 Banderas de Riesgo", "procedure-risks"),
            ("🔗 Procedimientos Relacionados", "procedure-related"),
        ]:
            await self.tab(label)
            await hide_sidebar()
            await self.evaluate(
                "[...document.querySelectorAll('h2')].find(e=>e.textContent.includes('Detalles de Procedimiento'))"
                "?.scrollIntoView({block:'start'})"
            )
            await asyncio.sleep(0.2)
            await record(name)
        await show_lookup()
        await self.input("proc_lookup_input", "LAYOUT-NOT-FOUND")
        await hide_sidebar()
        await record("procedure-not-found")
        await show_lookup()
        await self.input("proc_lookup_input", "")
        await hide_sidebar()
        return results

    async def capture(self, path):
        """Scroll the actual main canvas and stitch screenshots, without changing its layout."""
        segments = []
        desired = 0
        for _ in range(65):
            position = await self.evaluate(
                f"(() => {{const m=document.querySelector('[data-testid=stMain]');m.scrollTop={desired};"
                "const r=m.getBoundingClientRect();return {top:m.scrollTop,height:m.clientHeight,"
                "total:m.scrollHeight,y:r.y,width:innerWidth,"
                "header:document.querySelector('[data-testid=stHeader]')?.getBoundingClientRect().bottom||r.y};})()"
            )
            await asyncio.sleep(0.25)
            image = await self.screenshot()
            scale = image.width / position["width"]
            segments.append((position, image))
            if position["top"] + position["height"] >= position["total"] - 2:
                break
            desired = position["top"] + max(160, position["height"] - 80)
        else:
            raise RuntimeError(f"Canvas exceeds screenshot sweep limit: {path.name}")
        last = segments[-1][0]
        canvas = Image.new("RGB", (segments[0][1].width, round((last["total"] + last["y"]) * scale)), "white")
        for position, image in segments:
            y = round((position["header"] if position["top"] else position["y"]) * scale)
            canvas.paste(image.crop((0, y, image.width, image.height)),
                         (0, round(position["top"] * scale) + y))
        first = segments[0][1]
        header = round(segments[0][0]["y"] * scale)
        if header:
            canvas.paste(first.crop((0, 0, first.width, header)), (0, 0))
        canvas.save(path, compress_level=3)
        result = await self.evaluate(GEOMETRY)
        result["screenshot"] = path.name
        result["screenshotSize"] = list(canvas.size)
        result["segments"] = len(segments)
        await self.evaluate("document.querySelector('[data-testid=stMain]').scrollTop=0")
        return result


async def validate(args):
    targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{args.port}/json/list", timeout=10))
    target = next(item for item in targets if item["type"] == "page" and item["url"].startswith("http://127.0.0.1:8527"))
    output = Path(args.output) / args.phase
    output.mkdir(parents=True, exist_ok=True)
    results = json.loads((output / "results.json").read_text(encoding="utf-8")) if args.merge else []
    async with connect(target["webSocketDebuggerUrl"], proxy=None, max_size=64 * 1024 * 1024) as socket:
        browser = Browser(socket)
        await browser.command("Page.bringToFront")
        await browser.command("Emulation.setFocusEmulationEnabled", {"enabled": True})
        await browser.settle()
        if await browser.evaluate("!!document.querySelector('[role=dialog]')"):
            await browser.command("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape"})
            await browser.command("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape"})
            await asyncio.sleep(0.3)
            await browser.settle()
        routes = [route for route in ROUTES if not args.views or route[0] in args.views.split(",")]
        viewports = [viewport for viewport in VIEWPORTS
                     if not args.widths or viewport[0] in [int(value) for value in args.widths.split(",")]]
        for width, height in viewports:
            await browser.command("Emulation.setDeviceMetricsOverride",
                                  {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
            await asyncio.sleep(0.4)
            actual = await browser.evaluate("({width:innerWidth,height:innerHeight})")
            if actual != {"width": width, "height": height}:
                raise RuntimeError(f"Viewport mismatch: expected {width}x{height}, got {actual}")
            if args.panels:
                panels = await browser.panels(output, width, height)
                replacements = {(panel["view"], panel["width"]) for panel in panels}
                results = [existing for existing in results
                           if (existing["view"], existing["width"]) not in replacements]
                results.extend(panels)
                (output / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"Captured supplementary panels at {width}x{height}", flush=True)
                continue
            for route in routes:
                await browser.route(route)
                if args.expand:
                    await browser.evaluate(
                        "[...document.querySelectorAll('[data-testid=stMain] details')]"
                        ".filter(e=>!e.open).forEach(e=>e.querySelector('summary')?.click())"
                    )
                    await asyncio.sleep(0.3)
                result = await browser.capture(output / f"{route[0]}-{width}x{height}.png")
                result.update(view=route[0], width=width, height=height)
                results = [existing for existing in results
                           if (existing["view"], existing["width"]) != (route[0], width)]
                results.append(result)
                (output / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                print(
                    f"{route[0]} {width}x{height}: "
                    f"overflow={result['documentOverflow'] or result['mainOverflow']}, "
                    f"bounds={len(result['outOfBounds'])}, chartIssues={len(result['chartIssues'])}, "
                    f"unevenCards={len(result['unevenRows'])}, truncatedCards={len(result['truncations'])}",
                    flush=True,
                )
    print(f"Captured {len(results)} view/viewport combinations in {output}", flush=True)
    if args.strict:
        failures = [
            result for result in results
            if any(result.get(key) for key in (
                "documentOverflow", "mainOverflow", "outOfBounds", "chartIssues",
                "unevenRows", "truncations", "overlappingColumns", "fixedLogo", "error",
            )) or (result.get("embeddedGuide") or {}).get("overflow") or (result.get("dialog") and (
                result["dialog"]["x"] < 0 or result["dialog"]["y"] < 0
                or result["dialog"]["right"] > result["width"] + 2
                or result["dialog"]["bottom"] > result["height"] + 2
            ))
        ]
        if failures:
            raise RuntimeError(f"Layout checks failed for {len(failures)} captures; inspect results.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=9237)
    parser.add_argument("--phase", default="after")
    parser.add_argument("--output", default=str(Path("docs") / "ux-assessment" / "layout-validation"))
    parser.add_argument("--views", help="Comma-separated route IDs")
    parser.add_argument("--widths", help="Comma-separated viewport widths")
    parser.add_argument("--panels", action="store_true", help="Capture dialogs, sidebar help and procedure details")
    parser.add_argument("--expand", action="store_true", help="Include expanded detail tables and explanations")
    parser.add_argument("--merge", action="store_true", help="Replace selected results in an existing capture matrix")
    parser.add_argument("--strict", action="store_true", help="Exit unsuccessfully on measured layout defects")
    asyncio.run(validate(parser.parse_args()))
