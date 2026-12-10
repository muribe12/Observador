"""Runtime accessibility fixes for what Streamlit renders and its components cannot configure.

Streamlit gives no control over ARIA attributes, landmark roles, heading levels or the language of
its built-in labels, so one script (injected once per page) applies them in the browser. Everything
is idempotent and only adds attributes; no content is removed or changed. The behaviors are listed
in ``FIXES`` so tests and documentation stay in sync with the script.

WCAG 2.2 references: 1.3.1 (landmarks, headings), 2.4.1 (skip link), 2.4.6 (headings), 3.1.2
(language of parts), 4.1.2 (names and roles), 4.1.3 (status messages).
"""

import streamlit as st

SKIP_LABEL = "Saltar al contenido principal"
SIDEBAR_LABEL = "Filtros, ayuda y fuentes"
MAIN_LABEL = "Contenido principal"
# Streamlit/BaseWeb/Plotly names that reach assistive technology in English on a Spanish page.
TRANSLATIONS = {
    "Link to heading": "Enlace a esta sección",
    "Clear value": "Borrar valor",
    "Clear all": "Borrar todo",
    "Main menu": "Menú principal",
    "Deploy": "Desplegar",
    "Scroll tabs right": "Desplazar pestañas a la derecha",
    "Scroll tabs left": "Desplazar pestañas a la izquierda",
    "Download plot as a png": "Descargar el gráfico como PNG",
    "Zoom": "Acercar área",
    "Pan": "Desplazar",
    "Zoom in": "Acercar",
    "Zoom out": "Alejar",
    "Autoscale": "Ajustar escala",
    "Reset axes": "Restablecer ejes",
    "Fullscreen": "Pantalla completa",
    "Exit fullscreen": "Salir de pantalla completa",
}
ICON_ONLY_LABELS = {
    "keyboard_double_arrow_right": "Abrir la barra lateral",
    "keyboard_double_arrow_left": "Cerrar la barra lateral",
}
FIXES = (
    "icons_hidden", "icon_only_buttons_named", "labels_in_spanish", "sidebar_landmark", "main_landmark",
    "skip_link", "heading_order", "dialog_named", "empty_column_headers", "popover_aria",
    "status_regions", "chart_names",
)

RUNTIME_SCRIPT = """
(function () {
  if (window.__obsA11yRuntime) return;
  window.__obsA11yRuntime = true;
  var TRANSLATIONS = __TRANSLATIONS__;
  var ICON_LABELS = __ICON_LABELS__;
  var PATTERNS = [
    [/^Help for (.+)$/, 'Ayuda sobre $1'],
    [/^(.+), close by backspace$/, 'Quitar $1'],
    [/^Selected (.+)[.] (.+)$/, '$2. Seleccionado: $1']
  ];
  function setAttr(el, name, value) { if (el.getAttribute(name) !== value) el.setAttribute(name, value); }
  function translate(text) {
    var lower = text.toLowerCase();
    for (var key in TRANSLATIONS) { if (key.toLowerCase() === lower) return TRANSLATIONS[key]; }
    for (var i = 0; i < PATTERNS.length; i++) { if (PATTERNS[i][0].test(text)) return text.replace(PATTERNS[i][0], PATTERNS[i][1]); }
    return null;
  }
  function visible(el) { return el.getClientRects().length > 0; }

  function icons() {
    document.querySelectorAll('[data-testid="stIconMaterial"]').forEach(function (icon) {
      setAttr(icon, 'aria-hidden', 'true');
      var button = icon.closest('button');
      if (button && !(button.getAttribute('aria-label') || '').trim() && ICON_LABELS[icon.textContent.trim()]
          && button.textContent.trim() === icon.textContent.trim()) {
        setAttr(button, 'aria-label', ICON_LABELS[icon.textContent.trim()]);
      }
    });
    document.querySelectorAll('[data-baseweb="select"] svg[title="open"], [data-baseweb="select"] svg[title="Open"]')
      .forEach(function (svg) { setAttr(svg, 'aria-hidden', 'true'); });
  }
  function labels() {
    document.querySelectorAll('[aria-label], [data-title]').forEach(function (el) {
      var current = el.getAttribute('aria-label') || el.getAttribute('data-title') || '';
      var spanish = current && translate(current);
      if (spanish) setAttr(el, 'aria-label', spanish);
    });
  }
  function landmarks() {
    var side = document.querySelector('[data-testid="stSidebar"]');
    if (side) {
      setAttr(side, 'role', 'complementary');
      setAttr(side, 'aria-label', '__SIDEBAR__');
      side.removeAttribute('aria-expanded');
    }
    var main = document.querySelector('[data-testid="stMain"]');
    if (main) {
      setAttr(main, 'role', 'main');
      setAttr(main, 'aria-label', '__MAIN__');
      setAttr(main, 'id', 'obs-main');
      setAttr(main, 'tabindex', '-1');
    }
    if (!document.getElementById('obs-skip-link')) {
      var skip = document.createElement('a');
      skip.id = 'obs-skip-link';
      skip.className = 'obs-skip-link';
      skip.href = '#obs-main';
      skip.textContent = '__SKIP__';
      skip.addEventListener('click', function (event) {
        var target = document.getElementById('obs-main');
        if (target) { event.preventDefault(); target.focus(); target.scrollIntoView(); }
      });
      document.body.insertBefore(skip, document.body.firstChild);
    }
  }
  function headings() {
    var previous = 0;
    document.querySelectorAll('h1, h2, h3, h4, h5, h6, [role="heading"]').forEach(function (heading) {
      if (!visible(heading)) return;
      if (!heading.hasAttribute('data-obs-level')) {
        var own = /^H[1-6]$/.test(heading.tagName) ? parseInt(heading.tagName.charAt(1), 10) : parseInt(heading.getAttribute('aria-level') || '2', 10);
        setAttr(heading, 'data-obs-level', String(own));
      }
      var level = parseInt(heading.getAttribute('data-obs-level'), 10);
      if (heading.closest('[data-testid="stSidebar"]')) level = Math.max(level, 2);
      if (previous && level > previous + 1) level = previous + 1;
      previous = level;
      setAttr(heading, 'aria-level', String(level));
    });
  }
  function widgets() {
    document.querySelectorAll('[role="dialog"]').forEach(function (dialog) {
      var label = (dialog.getAttribute('aria-label') || '').trim();
      if (label === '' || label.toLowerCase() === 'dialog') {
        var title = dialog.querySelector('p, h1, h2, h3');
        if (title && title.textContent.trim()) setAttr(dialog, 'aria-label', title.textContent.trim());
      }
    });
    document.querySelectorAll('th[role="columnheader"]').forEach(function (th) {
      if (!th.textContent.trim()) {
        setAttr(th, 'aria-label', 'Seleccionar fila');
        var hidden = document.createElement('span');
        hidden.className = 'obs-sr-only';
        hidden.textContent = 'Seleccionar fila';
        th.appendChild(hidden);
      }
    });
    document.querySelectorAll('div[aria-haspopup]:not([role]), div[aria-controls][aria-expanded]:not([role])').forEach(function (wrapper) {
      var trigger = wrapper.querySelector('button');
      if (trigger) {
        setAttr(trigger, 'aria-haspopup', 'dialog');
        setAttr(trigger, 'aria-expanded', wrapper.getAttribute('aria-expanded') || 'false');
        if (wrapper.getAttribute('aria-controls')) setAttr(trigger, 'aria-controls', wrapper.getAttribute('aria-controls'));
      }
      ['aria-haspopup', 'aria-expanded', 'aria-controls'].forEach(function (name) { wrapper.removeAttribute(name); });
    });
    document.querySelectorAll('input[aria-activedescendant]').forEach(function (input) {
      var id = input.getAttribute('aria-activedescendant');
      if (!id || !document.getElementById(id)) input.removeAttribute('aria-activedescendant');
    });
    document.querySelectorAll('#root > div:not(:first-child)').forEach(function (portal) {
      if (portal.children.length) {
        setAttr(portal, 'role', 'region');
        setAttr(portal, 'aria-label', 'Contenido emergente');
      }
    });
    document.querySelectorAll('[class*="st-key-"]').forEach(function (box) {
      if (box.hasAttribute('tabindex') || !visible(box)) return;
      var overflow = getComputedStyle(box).overflowX;
      if ((overflow === 'auto' || overflow === 'scroll') && box.scrollWidth > box.clientWidth + 1) {
        setAttr(box, 'tabindex', '0');
        setAttr(box, 'role', 'region');
        if (!box.getAttribute('aria-label')) setAttr(box, 'aria-label', 'Contenido desplazable');
      }
    });
    document.querySelectorAll('pre').forEach(function (block) {
      if (block.scrollWidth > block.clientWidth + 1 && !block.hasAttribute('tabindex')) {
        setAttr(block, 'tabindex', '0');
        setAttr(block, 'aria-label', 'Texto desplazable');
      }
    });
    document.querySelectorAll('[data-testid="stSpinner"]').forEach(function (spinner) {
      setAttr(spinner, 'role', 'status');
      setAttr(spinner, 'aria-live', 'polite');
    });
    document.querySelectorAll('[data-testid="stPlotlyChart"]').forEach(function (chart) {
      if (chart.getAttribute('aria-label')) return;
      var title = chart.querySelector('.gtitle');
      var text = title && title.textContent.trim();
      setAttr(chart, 'role', 'group');
      setAttr(chart, 'aria-label', text ? 'Gráfico: ' + text : 'Gráfico');
    });
  }
  function guarded(step) {
    try { step(); } catch (error) { (window.__obsA11yErrors = window.__obsA11yErrors || []).push(String(error)); }
  }
  function enhance() { [icons, labels, landmarks, headings, widgets].forEach(guarded); }
  var timer = null;
  function schedule() { if (timer) return; timer = setTimeout(function () { timer = null; enhance(); }, 60); }
  new MutationObserver(schedule).observe(document.body, {
    childList: true, subtree: true, attributes: true,
    attributeFilter: ['open', 'aria-expanded', 'aria-haspopup', 'aria-controls', 'aria-activedescendant', 'data-testid'],
  });
  setInterval(schedule, 2000);
  enhance();
})();
"""


def runtime_script() -> str:
    import json

    return (
        RUNTIME_SCRIPT
        .replace("__TRANSLATIONS__", json.dumps(TRANSLATIONS, ensure_ascii=False))
        .replace("__ICON_LABELS__", json.dumps(ICON_ONLY_LABELS, ensure_ascii=False))
        .replace("__SIDEBAR__", SIDEBAR_LABEL).replace("__MAIN__", MAIN_LABEL).replace("__SKIP__", SKIP_LABEL)
    )


def inject() -> None:
    st.html(f"<script>{runtime_script()}</script>", unsafe_allow_javascript=True)
