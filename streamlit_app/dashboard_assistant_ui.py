import logging

import streamlit as st

from dashboard_assistant import Context, answer


logger = logging.getLogger(__name__)


def render_assistant(context: Context) -> None:
    st.caption(
        f"{context.page} · Solo datos visibles. Sin modelos externos ni inferencias legales."
    )
    previous = st.session_state.get("dashboard_assistant_context")
    if previous != context.fingerprint:
        st.session_state["dashboard_assistant_context"] = context.fingerprint
        st.session_state["dashboard_assistant_messages"] = []
        if previous is not None:
            st.info("La vista, filtros o datos cambiaron. Se inicio una nueva conversacion.")
    if st.button("Limpiar conversacion", key="dashboard_assistant_clear"):
        st.session_state["dashboard_assistant_messages"] = []
    suggestions = ["¿Que informacion se muestra actualmente?"]
    suggestions.extend(f"¿Cual es el valor de {metric.aliases[0]}?" for metric in context.metrics[:3])
    suggestion_col, ask_col = st.columns([3, 1], vertical_alignment="bottom")
    with suggestion_col:
        suggested = st.selectbox("Preguntas sugeridas", suggestions, key="dashboard_assistant_suggestion")
    with ask_col:
        selected_question = suggested if st.button(
            "Preguntar sugerencia", key="dashboard_assistant_ask_suggestion"
        ) else None
    typed_question = st.chat_input(
        "Pregunta por un KPI, ranking o periodo (YYYY-MM)...",
        key="dashboard_assistant_question", max_chars=600,
    )
    question = typed_question or selected_question
    if question:
        with st.spinner("Consultando los resultados del dashboard..."):
            try:
                response = answer(question, context)
            except (ValueError, TypeError, ArithmeticError) as exc:
                logger.exception("Dashboard assistant result validation failed")
                st.error(
                    "No fue posible validar los resultados. Revisa la seleccion "
                    "o contacta al equipo de datos."
                )
                st.caption(f"Tipo de error: {type(exc).__name__}")
                return
        messages = st.session_state["dashboard_assistant_messages"]
        text = response.text
        if response.status == "unavailable":
            text += (
                "\n\nNo puedo determinarlo con los resultados de esta vista. "
                "Usa una pregunta sugerida, el nombre de un indicador disponible "
                "o cambia a la vista correspondiente. No se consultaron fuentes externas."
            )
        messages.extend([("user", question), ("assistant", text)])
        st.session_state["dashboard_assistant_messages"] = messages[-40:]
    with st.container(height=260, autoscroll=True, key="dashboard_assistant_history"):
        messages = st.session_state["dashboard_assistant_messages"]
        if not messages:
            st.info("Escribe tu pregunta o selecciona una sugerencia para comenzar.")
        for role, text in messages:
            with st.chat_message(role):
                st.text(text)


def _close_assistant_dialog() -> None:
    st.session_state["dashboard_assistant_visible"] = False


@st.dialog("Preguntar al dashboard", width="large", on_dismiss=_close_assistant_dialog)
def _show_assistant_dialog(context: Context) -> None:
    render_assistant(context)


@st.fragment
def render_assistant_launcher(context: Context) -> None:
    if st.button(
        "Preguntar al dashboard", key="dashboard_assistant_open", width="stretch",
        help="Pregunta sobre los resultados de la vista y los filtros actuales.",
    ):
        st.session_state["dashboard_assistant_visible"] = True
    if st.session_state.get("dashboard_assistant_visible", False):
        _show_assistant_dialog(context)
