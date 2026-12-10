"""Single source of truth for the plain-language help shown across the dashboard.

Every entry says where its wording comes from (``evidence``). When the repository cannot
confirm a meaning, ``definition`` stays ``None`` and ``todo`` documents what must be
validated, instead of inventing a definition. The UI shows pending terms with an explicit
"pendiente de validación" note.

Statuses: ``confirmed`` (backed by code or repository documentation), ``todo_functional``
(needs a product/data owner to confirm) and ``todo_legal`` (needs legal validation).
"""

from dataclasses import dataclass

CONFIRMED, TODO_FUNCTIONAL, TODO_LEGAL = "confirmed", "todo_functional", "todo_legal"
PENDING_NOTE = "Definición pendiente de validación; no se muestra un significado sin respaldo."


@dataclass(frozen=True)
class Term:
    key: str
    label: str
    definition: str | None
    evidence: str
    status: str = CONFIRMED
    detail: str | None = None
    todo: str | None = None


def _t(key, label, definition, evidence, status=CONFIRMED, detail=None, todo=None):
    return Term(key, label, definition, evidence, status, detail, todo)


_TERMS = (
    _t("anomalia", "Anomalía",
       "Adjudicación cuyo monto se aleja mucho de lo habitual según las reglas del tablero. "
       "Es una señal para revisar, no una prueba de irregularidad.",
       "streamlit_app.py (summary_is_anomaly); APP_PLAYBOOK_GUIDE.md §16 'Anomalía / σ'",
       detail="Se marca cuando el monto supera el promedio general por más de dos veces la "
              "desviación típica (una medida de cuánto suelen variar los montos), o cuando es "
              "mucho mayor o mucho menor que lo habitual en su propio tipo de procedimiento. "
              "Solo se evalúa con al menos 10 procedimientos con monto positivo."),
    _t("plazo_atipico", "Plazo atípico (duración atípica)",
       "Proceso cuya duración está fuera del rango esperado para su tipo. Es una señal para "
       "revisar, no una prueba de incumplimiento.",
       "streamlit_app.py (sección 'Anomalías de Plazos', columna anomalía_plazo)",
       TODO_FUNCTIONAL,
       detail="Se marca cuando dura mucho más que el promedio, cuando dura mucho menos que lo "
              "habitual para su tipo, cuando se adjudicó en 3 días o menos con un monto alto, o "
              "cuando el plazo publicación–cierre ocupa casi todo el plazo.",
       todo="Validar con el responsable funcional la regla 'adjudicado en 3 días o menos con "
            "monto alto': el código compara el monto con el plazo promedio en días. No se modificó."),
    _t("clasificacion_plazo", "Clasificación del plazo",
       "Etiqueta que resume si la duración del proceso activó alguna regla de plazo de la "
       "plataforma: prolongado, breve u otra señal. «Dentro del rango»: ninguna se activó.",
       "duration_review.py; anomaly_rules.duration_signals", TODO_FUNCTIONAL,
       detail="Es una señal para revisar el contexto, no una prueba de irregularidad. Sin "
              "duración conocida, con 0 días o con menos de 10 procesos comparables, el proceso "
              "queda «No evaluado».",
       todo="Validar con el responsable funcional los límites estadísticos y la regla de "
            "adjudicación en 3 días o menos; el repositorio no documenta una norma que los respalde."),
    _t("duracion_proceso", "Duración (plazo) del proceso",
       "Días entre la publicación del procedimiento y su adjudicación en firme.",
       "streamlit_app.py (plazo_proceso_dias = fecha_adj - fecha_publicacion)"),
    _t("ciclo_contratacion", "Ciclo de contratación observado",
       "Tiempo transcurrido entre las etapas del trámite, medido con las fechas que publica "
       "SICOP; el análisis termina en la notificación del contrato.",
       "APP_PLAYBOOK_GUIDE.md ('Duración de Procesos')"),
    _t("ventana_ofertas", "Plazo publicación–cierre",
       "Días entre la publicación del procedimiento y el cierre de la recepción de ofertas.",
       "streamlit_app.py (ventana_ofertas_dias = fecha_cierre - fecha_publicacion)"),
    _t("ventana_recepcion", "Ventana de recepción de ofertas",
       "Intervalo entre el inicio y el cierre oficiales de recepción. El expediente lo calcula "
       "solo con extremos verificables y conserva la precisión horaria publicada.",
       "procedure_detail.py / procedure_timeline.py (inicio → cierre de recepción)"),
    _t("vigencia_contrato", "Vigencia del contrato",
       "Duración del contrato registrada en SICOP, convertida a días (año = 365, mes = 30).",
       "streamlit_app.py (vigencia_dias)"),
    _t("duracion_referencia", "Duración de referencia",
       "Valor configurado en la plataforma para comparar duraciones. No es un límite legal "
       "verificado.",
       "APP_PLAYBOOK_GUIDE.md §16 'SLA / duración de referencia'", TODO_LEGAL,
       todo="Validar legalmente los valores configurados (SLA por tipo de procedimiento) antes de "
            "presentarlos como plazos legales."),
    _t("etapa", "Etapa de adjudicación",
       "Punto del trámite en que está un procedimiento: publicación, adjudicación, contrato y "
       "orden de pedido.",
       "streamlit_app.py (encabezado de 'Adjudicaciones abiertas por etapa')",
       detail="«Completo» significa que ya tiene contrato y orden de pedido; no prueba que se haya "
              "pagado ni que el servicio esté terminado."),
    _t("procedimiento", "Procedimiento de contratación",
       "Trámite con el que una institución pública busca comprar bienes o servicios. En SICOP se "
       "identifica con un número de procedimiento.",
       "procurement_status.py (VALID_PROCEDURE_NUMBER); APP_PLAYBOOK_GUIDE.md §16"),
    _t("tipo_procedimiento", "Tipo de procedimiento",
       "Modalidad con la que se tramita la compra, tal como la registra SICOP.",
       "streamlit_app.py (columna 'tipo procedimiento')", TODO_LEGAL,
       todo="Validar legalmente el significado de cada tipo (licitación, contratación directa, "
            "etc.) y los montos que los definen; APP_PLAYBOOK_GUIDE.md §16 indica que las "
            "referencias a la LGCP requieren validación especializada."),
    _t("monto_adjudicado", "Monto adjudicado",
       "Valor de la contratación adjudicada. No es lo pagado ni lo ejecutado del presupuesto.",
       "streamlit_app.py (catálogo 'gasto_total'; tarjeta Gasto)",
       detail="Se toma de las órdenes de pedido cuando existen; si no, del monto de adjudicación "
              "publicado por SICOP."),
    _t("adjudicacion_firme", "Adjudicación en firme",
       "Registro de adjudicación definitiva que usan los análisis principales.",
       "APP_PLAYBOOK_GUIDE.md §16 'Adjudicación firme'"),
    _t("oferente", "Oferente",
       "Participante que presentó una oferta; no necesariamente resultó adjudicado.",
       "APP_PLAYBOOK_GUIDE.md §16 'Oferente'"),
    _t("proveedor_adjudicado", "Proveedor adjudicado",
       "Proveedor que figura como adjudicatario en la información oficial de la adjudicación.",
       "APP_PLAYBOOK_GUIDE.md §16 'Adjudicatario'"),
    _t("tipo_proveedor", "Tipo o naturaleza jurídica del proveedor",
       "Clasificación que SICOP registra para cada proveedor: persona física o jurídica, nacional "
       "o extranjera, o con documento migratorio (DIMEX). No indica la forma societaria "
       "(por ejemplo S.A. o S.R.L.).",
       "data/*_proveedores.parquet (columna 'tipo proveedor'); provider_profile.LEGAL_KINDS",
       TODO_LEGAL,
       detail="Si el dato falta, se muestra «No identificado»: no se deduce del nombre ni de la "
              "cédula. DIMEX significa Documento de Identidad Migratorio para Extranjeros.",
       todo="Confirmar con SICOP el catálogo oficial de tipos de proveedor y la lectura de "
            "«Físico/Jurídico» como persona física/jurídica; validar legalmente cualquier uso "
            "de esta clasificación más allá de informar."),
    _t("cedula_proveedor", "Cédula del proveedor",
       "Número de identificación del proveedor tal como lo publica SICOP.",
       "data/*_adjudicatarios.parquet y *_proveedores.parquet (columna 'cédula proveedor')",
       TODO_LEGAL,
       todo="Validar si la cédula de personas físicas puede mostrarse completa a cualquier "
            "usuario; hoy se muestra tal como la publica SICOP."),
    _t("tamano_proveedor", "Tamaño de empresa",
       "Categoría de tamaño que SICOP registra para el proveedor (Microemprendedor, Pequeña, "
       "Mediana, Grande o No clasificado).",
       "data/*_proveedores.parquet (columna 'tamaño proveedor')", TODO_FUNCTIONAL,
       todo="El criterio con que SICOP asigna el tamaño no está documentado en el repositorio."),
    _t("ubicacion_proveedor", "Ubicación del proveedor",
       "Provincia, cantón y distrito que SICOP registra para el proveedor. Los proveedores "
       "extranjeros no traen ubicación y las fuentes no incluyen el país.",
       "data/*_proveedores.parquet (columnas provincia, canton, distrito)"),
    _t("estado_expediente", "Estado del expediente",
       "Estado oficial del concurso publicado por SICOP.",
       "procurement_status.classify_unawarded_status",
       detail="Si SICOP no publica estado y la fecha de cierre de ofertas aún no ha pasado, se "
              "muestra «Recepción de ofertas»; si no hay ninguno de los dos, «Estado oficial no "
              "disponible»."),
    _t("estado_recepcion_ofertas", "Recepción de ofertas",
       "El plazo para presentar ofertas todavía no ha cerrado, según la fecha de cierre.",
       "procurement_status.py (RECEIVING_OFFERS)"),
    _t("estado_no_disponible", "Estado oficial no disponible",
       "SICOP no publica un estado para este procedimiento.",
       "procurement_status.py (STATUS_UNAVAILABLE)"),
    _t("contrato_sin_orden", "Contrato sin Orden de Pedido",
       "Tiene contrato registrado, pero todavía no tiene orden de pedido.",
       "streamlit_app.py (pestaña 'Contrato sin Orden de Pedido')"),
    _t("estado_desierto", "Desierto", None, "Estado oficial de SICOP", TODO_LEGAL,
       todo="Confirmar con la normativa y SICOP el significado de este estado."),
    _t("estado_infructuoso", "Infructuoso", None, "Estado oficial de SICOP", TODO_LEGAL,
       todo="Confirmar con la normativa y SICOP el significado de este estado."),
    _t("estado_sin_efecto", "Sin efecto", None, "Estado oficial de SICOP", TODO_LEGAL,
       todo="Confirmar con la normativa y SICOP el significado de este estado."),
    _t("estado_en_evaluacion", "En evaluación", None, "Estado oficial de SICOP", TODO_FUNCTIONAL,
       todo="Confirmar con SICOP el significado de este estado."),
    _t("estado_en_apertura", "En apertura", None, "Estado oficial de SICOP", TODO_FUNCTIONAL,
       todo="Confirmar con SICOP el significado de este estado."),
    _t("estado_objetado", "Objetado", None, "Estado oficial de SICOP", TODO_LEGAL,
       todo="Confirmar con la normativa y SICOP el significado de este estado."),
    _t("estado_apelacion", "Apelación o Revocación", None, "Estado oficial de SICOP", TODO_LEGAL,
       todo="Confirmar con la normativa y SICOP el significado de este estado."),
    _t("concentracion_top10", "Concentración Top 10",
       "Parte del gasto adjudicado que se llevan los 10 proveedores con mayor monto. Un valor alto "
       "no indica por sí solo una irregularidad.",
       "streamlit_app.py (summary_top10_share)"),
    _t("cartera", "Cartera de procedimientos",
       "Porcentaje de procedimientos en recepción de ofertas frente al total considerado. "
       "Mezcla alcances, por eso no debe compararse como un universo homogéneo.",
       "streamlit_app.py (summary_backlog_pct y su nota de alcance)",
       detail="Divide los procedimientos en recepción de ofertas de la institución entre la suma de "
              "las adjudicaciones con los filtros principales y todos los procedimientos sin "
              "adjudicar de la institución."),
    _t("anualizado", "Monto anualizado",
       "Monto ajustado a un año según la duración del contrato (base de 360 días). No es una "
       "proyección.",
       "streamlit_app.py (monto_anualizado); APP_PLAYBOOK_GUIDE.md §16 'Anualizado'"),
    _t("subcuenta_cgr", "Subcuenta CGR",
       "Código de cuenta de egresos del presupuesto. La asignación a cada procedimiento es una "
       "clasificación automática, no un registro contable oficial.",
       "APP_PLAYBOOK_GUIDE.md §16 'Subcuenta CGR'"),
    _t("correlacion_legal", "Correlación legal",
       "Vínculo de referencia entre leyes, casos e informes según reglas de la plataforma. No "
       "prueba causalidad ni responsabilidad legal.",
       "APP_PLAYBOOK_GUIDE.md §16 'Correlación legal'"),
    _t("sin_adjudicar", "Sin adjudicar",
       "Procedimiento publicado en SICOP que aún no cuenta con adjudicación.",
       "streamlit_app.py (subtítulo 'Procedimientos sin Adjudicar')"),
    _t("categoria_producto", "Categoría de producto",
       "Grupo de productos o servicios que la plataforma asigna a cada procedimiento a partir de "
       "su descripción. Es una clasificación automática.",
       "streamlit_app.py (categorize_description); sección 'Adjudicado por subcuenta del presupuesto CGR'"),
    _t("fuente", "Fuente de información",
       "Origen de los datos de cada vista: SICOP (compras públicas), CGR-SIPP (presupuesto), Nexus "
       "PJ (metadatos de resoluciones judiciales), SINALEVI (catálogo de leyes) e informes de la "
       "Contraloría.",
       "APP_PLAYBOOK_GUIDE.md §3 y §16; data_provenance.py (catálogo DATASETS)"),
    _t("sipp", "SIPP",
       "Sistema de Información sobre Planes y Presupuestos de la Contraloría General de la "
       "República.",
       "APP_PLAYBOOK_GUIDE.md §16 'SIPP'"),
    _t("fecha_actualizacion", "Fecha de actualización",
       "Fecha en que esta plataforma descargó o recibió cada conjunto de datos; no es la fecha de "
       "actualización de la fuente. Cada conjunto puede tener una fecha distinta.",
       "data_manifest.py; data_provenance.py (bloque «Fuentes, período, nota metodológica…»)",
       detail="Se toma del registro de descargas; si falta, de la fecha del archivo, y el bloque "
              "lo indica. Los datos de presupuesto (CGR) usan su propia fecha de consulta."),
)

TERMS: dict[str, Term] = {term.key: term for term in _TERMS}
if len(TERMS) != len(_TERMS):
    raise ValueError("Duplicate glossary key")

# Official contest statuses mapped to their glossary term.
STATUS_TERM_KEYS = {
    "Recepción de ofertas": "estado_recepcion_ofertas",
    "Estado oficial no disponible": "estado_no_disponible",
    "Contrato sin Orden de Pedido": "contrato_sin_orden",
    "Desierto": "estado_desierto",
    "Infructuoso": "estado_infructuoso",
    "Sin efecto": "estado_sin_efecto",
    "En evaluación": "estado_en_evaluacion",
    "En apertura": "estado_en_apertura",
    "Objetado": "estado_objetado",
    "Apelación o Revocación": "estado_apelacion",
}


def get(key: str) -> Term:
    return TERMS[key]


def short(key: str) -> str:
    """One-sentence definition, or the pending note when the meaning is not confirmed."""
    term = TERMS[key]
    return term.definition or f"{term.label}: {PENDING_NOTE}"


def full(key: str) -> str:
    """Definition plus extra detail, for popovers and the glossary."""
    term = TERMS[key]
    return " ".join(part for part in (short(key), term.detail) if part)


def is_pending(key: str) -> bool:
    return TERMS[key].definition is None or TERMS[key].status != CONFIRMED


def status_description(status_label: str, fallback_key: str = "estado_expediente") -> str:
    """Help for a contest status; unconfirmed statuses fall back to the generic definition."""
    key = STATUS_TERM_KEYS.get(status_label)
    if key and TERMS[key].definition:
        return TERMS[key].definition
    return TERMS[fallback_key].definition
