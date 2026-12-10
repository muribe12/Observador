"""Task-oriented navigation backed by the dashboard's existing tab routes."""

from dataclasses import dataclass

PAGE_SUMMARY = "📌 Resumen Ejecutivo"
PAGE_BUDGET = "🏦 CGR Presupuesto"
PAGE_SPENDING = "💰 Gasto"
PAGE_LEGAL_CONTEXT = "📊 Marco Legal y Contexto"
PAGE_DURATION = "⏱️ Duración de Procesos"
PAGE_OPEN_STAGES = "📢 Adjudicaciones abiertas por etapa"
PAGE_LEGAL_LINKS = "⚖️ Correlaciones Legales"
PAGE_GLOSSARY = "📖 Glosario"

SPENDING_AWARDS = "📊 Adjudicaciones"
SPENDING_ANOMALIES = "🚨 Anomalías"
SPENDING_SUPPLIERS = "🔎 Proveedores"


@dataclass(frozen=True)
class NavDestination:
    key: str
    label: str
    icon: str
    description: str
    page: str
    spending_view: str | None = None


PRIMARY_DESTINATIONS = (
    NavDestination(
        "budget", "Analizar presupuesto", ":material/account_balance:",
        "Consulte el presupuesto y su ejecución según la Contraloría (CGR).",
        PAGE_BUDGET,
    ),
    NavDestination(
        "awards", "Revisar contrataciones", ":material/receipt_long:",
        "Explore procedimientos, adjudicaciones y productos contratados en SICOP.",
        PAGE_SPENDING, SPENDING_AWARDS,
    ),
    NavDestination(
        "suppliers", "Investigar proveedores", ":material/storefront:",
        "Busque empresas y consulte sus adjudicaciones e identificación jurídica.",
        PAGE_SPENDING, SPENDING_SUPPLIERS,
    ),
    NavDestination(
        "anomalies", "Explorar anomalías", ":material/warning:",
        "Revise señales inusuales; no constituyen pruebas de irregularidad.",
        PAGE_SPENDING, SPENDING_ANOMALIES,
    ),
)

DESTINATIONS = PRIMARY_DESTINATIONS + (
    NavDestination(
        "summary", "Resumen ejecutivo", ":material/dashboard:",
        "Panorama general: cuánto se adjudicó y qué conviene revisar primero.",
        PAGE_SUMMARY,
    ),
    NavDestination(
        "duration", "Duración de procesos", ":material/schedule:",
        "Cuánto tarda una compra, desde que se publica hasta que se contrata.",
        PAGE_DURATION,
    ),
    NavDestination(
        "legal", "Marco legal y contexto", ":material/gavel:",
        "Leyes que aplican y comparación con otras municipalidades.",
        PAGE_LEGAL_CONTEXT,
    ),
)

SUPPORTING_PAGES = (
    PAGE_SUMMARY, PAGE_DURATION, PAGE_LEGAL_CONTEXT,
    PAGE_OPEN_STAGES, PAGE_LEGAL_LINKS, PAGE_GLOSSARY,
)

# Views that are not a shortcut themselves but belong to one of them.
_RELATED_PAGES = {
    PAGE_OPEN_STAGES: "awards",
    PAGE_LEGAL_LINKS: "legal",
}


def active_destination(page: str | None, spending_view: str | None = None) -> str | None:
    """Return the shortcut key that contains the current view, if any."""
    if page == PAGE_SPENDING:
        if spending_view == SPENDING_ANOMALIES:
            return "anomalies"
        if spending_view == SPENDING_SUPPLIERS:
            return "suppliers"
        return "awards"
    for destination in DESTINATIONS:
        if destination.page == page and destination.spending_view is None:
            return destination.key
    return _RELATED_PAGES.get(page)


def is_exact_view(destination: NavDestination, page: str | None, spending_view: str | None = None) -> bool:
    """True when the current view is the shortcut's own target, not a related view."""
    if page != destination.page:
        return False
    if destination.spending_view is None:
        return True
    shown = spending_view or SPENDING_AWARDS
    return shown == destination.spending_view


def plain_label(label: str | None) -> str:
    """Drop the leading emoji from a tab label."""
    if not label:
        return ""
    head, _, tail = label.partition(" ")
    return tail if tail and not head.isalnum() else label


def current_view_text(page: str | None, spending_view: str | None = None) -> str:
    """Human-readable location, for example ``Gasto › Anomalías``."""
    text = plain_label(page)
    if page == PAGE_SPENDING and spending_view:
        text += f" › {plain_label(spending_view)}"
    return text


def location_text(page: str | None, spending_view: str | None = None) -> str:
    """Keep the task and any deeper view visible, including supporting routes."""
    destination = next(
        (item for item in DESTINATIONS if item.key == active_destination(page, spending_view)),
        None,
    )
    parts = ["Inicio"]
    if destination:
        parts.append(destination.label)
        if not is_exact_view(destination, page, spending_view):
            parts.append(plain_label(spending_view if page == PAGE_SPENDING else page))
    else:
        parts.append(current_view_text(page, spending_view))
    return " › ".join(part for part in parts if part)


# Streamlit buttons cannot set ARIA attributes, and its Material icons would be read
# aloud as their ligature name (for example "warning Anomalías").
ACCESSIBILITY_SCRIPT = """
(function () {
  if (window.__obsNavA11y) return;
  window.__obsNavA11y = true;
  function enhance() {
    var nav = document.querySelector('.st-key-obs_main_nav');
    if (nav) {
      nav.setAttribute('role', 'navigation');
      nav.setAttribute('aria-label', 'Secciones principales');
      nav.querySelectorAll('button').forEach(function (button) {
        button.querySelectorAll('[data-testid="stIconMaterial"]').forEach(function (icon) {
          icon.setAttribute('aria-hidden', 'true');
        });
        var description = button.closest('[data-testid="stColumn"]')
          ?.querySelector('.obs-nav-desc');
        if (description && description.id) {
          button.setAttribute('aria-describedby', description.id);
        }
        if (button.getAttribute('data-testid') === 'stBaseButton-primary') {
          button.setAttribute('aria-current', 'page');
        } else {
          button.removeAttribute('aria-current');
        }
      });
    }
    var stages = document.querySelector('.st-key-obs_stage_nav');
    if (stages) {
      stages.setAttribute('role', 'group');
      stages.setAttribute('aria-label', 'Etapas del proceso');
      stages.querySelectorAll('.stButton button').forEach(function (button) {
        if (button.getAttribute('data-testid') === 'stBaseButton-primary') {
          button.setAttribute('aria-current', 'true');
        } else {
          button.removeAttribute('aria-current');
        }
      });
    }
  }
  new MutationObserver(enhance).observe(document.body, {
    childList: true, subtree: true, attributes: true,
    attributeFilter: ['data-testid', 'kind'],
  });
  enhance();
})();
"""
