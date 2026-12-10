# El Observador: tercera sesión de usabilidad

## Alcance y auditoría previa

Se trabaja exclusivamente sobre US-01 a US-06 aportados por la usuaria.
La respuesta a la solicitud del informe reiteró los seis hallazgos, vinculándolos
a cuatro tareas evaluadas, pero no incluyó el informe íntegro ni sus tareas y
hallazgos transversales textuales. Por ello, esta comparación cubre los requisitos
recibidos, no certifica cobertura exhaustiva de un documento no disponible.
No se incorporan hallazgos de otras sesiones.

La aplicación es Streamlit/Python. `streamlit_app.py` coordina navegación con
estado de sesión, filtros compartidos, datos Parquet y módulos especializados.
No se requieren endpoints, consultas remotas, cambios de modelo ni nuevos datos.
Las vistas ocultan sus controles al cambiar de pestaña; la aplicación ya conserva
explícitamente las claves de filtros y navegación para evitar su eliminación.
Se mantienen los estilos, las tablas, las fuentes y los patrones accesibles existentes.

| Hallazgo | Estado previo comprobado | Cambio acotado previsto |
|---|---|---|
| US-01 | Pestaña de cuentas después de los indicadores CGR; filtros de año, flujo, nivel y búsqueda existentes. | Acceso superior a la misma pestaña, sin otro cálculo presupuestario. |
| US-02 | Búsqueda por nombre/cédula, naturaleza jurídica, carga, error, vacío, resultados paginados y selector completo existentes. | Dar prioridad visual al buscador antes de información auxiliar; conservar búsqueda y servicios. |
| US-03 | Señales y panel existentes; fórmulas estadísticas dominan la primera explicación. | Explicación sencilla con observado, límite y grupo; metodología avanzada separada y alcance verificable. |
| US-04 | Foco en ficha para selección explícita; autoselección única no incrementa revisión; historial requiere otra acción. | Abrir el historial al seleccionar, esperar su render completo y enfocar el detalle del proveedor correcto. |
| US-05 | Gráficos Top 1/Top 3 y de proveedor existentes; el texto de búsqueda/naturaleza filtra también el universo mostrado como mercado. | Separar universo de mercado y búsqueda, con títulos y filtros explícitos; conservar las fórmulas. |
| US-06 | Historial y expedientes reutilizables; contratos al final del resumen del expediente. | Accesos contextuales a adjudicaciones y contratos, reutilizando las tablas y el expediente. |

### Contraste temático previo a la implementación

Esta tabla no atribuye nombres ni resultados a las cuatro tareas originales,
que no fueron suministrados.

| Requisito recibido a contrastar | Evidencia y control previsto |
|---|---|
| Año fiscal y acceso presupuestario | `cgr_budget_view.py` resuelve años disponibles y conserva el año local válido. Probar acceso superior y conservación de institución, años y filtros de cuenta. |
| Anomalías comprensibles | `anomaly_rules.py` produce señales estructuradas; `anomaly_explainer.py` las muestra. Probar paridad exacta con las reglas anteriores y separar explicación de metodología. |
| Búsqueda e historial multianual | `provider_profile.py`, `provider_search.py` y `provider_history.py` ya buscan por campos reales y paginan sin recortar el universo. Probar nombre/cédula, vacío/error, varios años y exportación completa. |
| Top 1 frente a Top 3 | El cálculo actual divide montos de los principales proveedores entre el total de su categoría. Probar que buscar/seleccionar una empresa no transforma el mercado en una sola empresa. |
| Navegación a contratos y adjudicaciones | Reutilizar `provider_history.render_history` y `procedure_detail.render_record`; no atribuir todos los contratos de un procedimiento a un único adjudicatario. |
| Transversales explícitos de la solicitud | Preservación de contexto, carga/error/vacío, foco tras carga, movimiento reducido, accesibilidad y ausencia de despliegue. Los transversales adicionales del informe quedan sin cotejar. |

### Archivos previstos e impacto

- `cgr_budget_view.py`: entrada superior; misma selección y jerarquía publicadas.
- `streamlit_app.py`: orden del buscador, universos de gráficos y apertura contextual del expediente.
- `anomaly_explainer.py`: presentación, sin modificar condiciones o umbrales.
- `provider_search.py` y `provider_history.py`: selección, disponibilidad del historial y foco.
- `procedure_detail.py`: acceso a la tabla contractual existente.
- Pruebas existentes de esos módulos y este informe: evidencia de aceptación y regresión.

Dependencia detectada: la regla heredada de adjudicación rápida compara un monto
con un promedio de duración. Se conserva su decisión por la restricción expresa
de no cambiar el algoritmo, pero no se presenta esa comparación como un umbral
monetario válido. Corregirla requiere una decisión funcional fuera de este alcance.

## Implementación y validación

Implementadas primero US-01/02/03 y después US-04/05/06. Validación local:
8 de diciembre de 2026. En esa fase no se hizo commit, push ni despliegue.
Los archivos de datos y `anomaly_rules.py` no tienen cambios respecto de `fb1e15a`.
La solicitud posterior de la usuaria, «Implementar en producción», autoriza
publicar estos cambios mediante el despliegue automático de Streamlit Cloud.
La evidencia siguiente corresponde a la validación previa a esa publicación.

### Matriz de cierre

| Hallazgo | Estado | Evidencia del criterio de aceptación |
|---|---|---|
| US-01 | Implementado y validado | El botón superior abre la pestaña existente antes de los indicadores. AppTest conserva institución, años compartidos, año local 2025, flujo, nivel y búsqueda al volver desde evolución anual. En navegador se verificó la pestaña de cuentas seleccionada, sin excepciones. |
| US-02 | Implementado y validado | Buscador de ancho completo antes de ayuda y procedencia. Pruebas por nombre y cédula con/sin guiones; carga, error con reintento, cero/uno/varios resultados. El selector conserva más de 50 resultados; se mantienen paginación y exportación completa del historial multianual. |
| US-03 | Implementado y validado | Las ocho señales tienen explicación inicial de observado, referencia y grupo, sin exigir terminología estadística. Metodología plegada y advertencia neutral. Paridad exacta de decisiones frente a los bucles originales de monto y duración. La referencia monetaria inválida se advierte también en la tabla, sin cambiar la señal. |
| US-04 | Implementado y validado | Selección explícita y coincidencia única abren el historial. Foco y desplazamiento esperan un marcador con proveedor y token de la selección cargada. Navegador: foco en el encabezado correcto, a unos 269 px en un viewport de 756 px de alto. Con teclado y movimiento reducido: mismo resultado y animación `none`. |
| US-05 | Implementado y validado | Bloques, títulos, descripciones y metadatos distinguen mercado institucional de proveedor. Top 1/Top 3 permanecen idénticos al buscar, seleccionar y filtrar naturaleza jurídica. Se conservan las fórmulas y los filtros principales; Top 3 incluye Top 1 y las barras no se suman. El asistente también distingue ambos alcances. |
| US-06 | Implementado y validado | Cada resultado ofrece Ver adjudicaciones. El historial reutiliza su selector y añade Ver contratos antes de la tabla. Abre la tabla contractual existente en la pestaña Contratos del expediente. Volver conserva proveedor, institución, años, consulta y página; en navegador el foco volvió a Ver contratos. |

### Archivos modificados

| Archivo | Cambio |
|---|---|
| [cgr_budget_view.py](cgr_budget_view.py) | Botón superior y callback que solo selecciona la pestaña de cuentas existente. |
| [streamlit_app.py](streamlit_app.py) | Prioridad visual del buscador; separación de agregados de mercado y resultados de búsqueda sin consultas nuevas; alcance explícito del proveedor; acceso al expediente contractual y coherencia del asistente. Las alertas del expediente reciben el alcance de comparación, no el año propio del registro. |
| [anomaly_explainer.py](anomaly_explainer.py) | Explicación sencilla desde los valores ya emitidos; grupo y alcance; metodología plegada; aviso de redondeo y tratamiento explícito de la comparación de unidades incompatibles. |
| [provider_search.py](provider_search.py) | Abrir historial al seleccionar, también con coincidencia única; tokens para rechazar contenido anterior; foco tras carga y desplazamiento instantáneo bajo la barra fija, sin animación con movimiento reducido. |
| [provider_history.py](provider_history.py) | Encabezado con nombre/cédula, marcador de carga al completar el historial y acceso contextual al expediente contractual. Conserva filtros, orden, paginación y exportación. |
| [procedure_detail.py](procedure_detail.py) | Selector y acciones antes de la tabla existente; botón contractual opcional; tabla de contratos trasladada, no duplicada, a una pestaña propia. Conserva el contexto de comparación de las alertas. |
| [test_cgr_account_detail.py](test_cgr_account_detail.py) | Preservación de filtros con acceso superior. Expectativas monetarias contra la cuenta publicada actual, no contra cifras fijas anteriores al refresh. |
| [test_provider_search.py](test_provider_search.py) | Nombre/cédula formateada, historial listo, invariancia Top 1/Top 3, alcance del asistente y apertura/retorno contractual. |
| [test_anomaly_explanations.py](test_anomaly_explanations.py) | Explicación inicial de las ocho señales, separación de metodología y referencia inválida no presentada como límite monetario válido. Conserva pruebas de equivalencia estadística. |
| [test_provider_history.py](test_provider_history.py) | La selección ahora activa el historial automáticamente; se mantiene la comprobación de campos, carga y lectura accesible. |
| [test_provider_profile.py](test_provider_profile.py) | Naturaleza jurídica reduce los resultados de búsqueda, pero ya no los indicadores del mercado. |
| [test_procedure_detail.py](test_procedure_detail.py) | La alerta del expediente conserva el período del conjunto de comparación, que puede ser multianual. |
| [README.md](README.md) | Guía breve de los puntos de entrada, alcances y limitación metodológica. |
| Este informe | Auditoría previa, contraste de cobertura, matriz, evidencias y riesgos. |

### Pruebas y resultados

- **Reejecución final focal: 60 pruebas, todas aprobadas**, en 592,129 segundos.
  Incluye anomalías, buscador, perfiles, activación y retorno del historial,
  expedientes y asistente del dashboard, incluidos sus cambios de página.
- **Regresión ampliada previa: 172 pruebas**, de las cuales 171 pasaron inicialmente.
  El único fallo fue la expectativa anterior de que el filtro de naturaleza
  redujera el indicador general. Se actualizó para verificar que reduce la tabla
  de búsqueda y conserva los indicadores de mercado; volvió a ejecutarse y pasó
  en la corrida final. No se cuenta esta corrida como 172 aprobadas en una sola ejecución.
- En las fases anteriores se corrigieron dos expectativas directamente vinculadas:
  importes CGR anteriores a la actualización de datos y la necesidad anterior de
  activar manualmente el historial. Se verificaron nuevamente sus casos.
- La regresión ampliada incluyó presupuesto y jerarquía, contexto analítico,
  navegación principal y contextual, drill-through, historial, perfiles,
  relaciones proveedor/procedimiento, anomalías y expedientes. No se ejecutó
  toda la suite del repositorio ni se sustituyó una sesión de prueba con usuarios.
- `py_compile` y `git diff --check`: sin errores.
- Pylance: sin errores de diagnóstico en los módulos revisados; quedan avisos
  informativos de símbolos sin uso preexistentes. Las firmas modificadas
  conservan compatibilidad con sus llamadas verificadas.

Para reproducir la corrida final desde la carpeta que contiene `streamlit_app`
y `.venv-1`, en PowerShell:

```powershell
@'
import sys
import unittest
import streamlit_app

sys.path.append("streamlit_app")
names = [
    "streamlit_app.test_anomaly_explanations",
    "streamlit_app.test_provider_search",
    "streamlit_app.test_provider_profile.SuppliersViewTests",
    "streamlit_app.test_provider_history.ProviderHistoryAppTests.test_activation_exposes_complete_fields_and_accessible_reading",
    "streamlit_app.test_provider_history.ProviderHistoryAppTests.test_open_and_both_return_actions_preserve_the_history_context",
    "streamlit_app.test_procedure_detail",
    "streamlit_app.test_dashboard_assistant_app",
]
result = unittest.TextTestRunner(verbosity=2).run(
    unittest.defaultTestLoader.loadTestsFromNames(names)
)
sys.exit(not result.wasSuccessful())
'@ | .\.venv-1\Scripts\python.exe -
```

La corrida ampliada empleó los módulos `test_cgr_account_detail`,
`test_provider_search`, `test_provider_history`, `test_anomaly_explanations`,
`test_procedure_detail`, `test_analytical_context`, `test_main_navigation`,
`test_dashboard_navigation`, `test_executive_drilldown`, `test_provider_profile`
y `test_supplier_relationships`, con el mismo runner y prefijo `streamlit_app.`.

#### Evidencia de navegador local

Servidor exclusivo de validación en `127.0.0.1:18763`, detenido al terminar.
No se usó la página de producción para estas verificaciones.

- Búsqueda `auto`: cuatro empresas en la institución de prueba. Selección de
  dos proveedores distintos llevó al encabezado y datos correspondientes.
- Cédula con guiones: un resultado, autoselección e historial enfocado.
- Consulta sin coincidencias: cero resultados, sin ficha ni marcador anterior
  al terminar la carga, sin excepciones; el panorama de mercado permanece.
- Foco y token del proveedor cargado coinciden; movimiento reducido desactiva
  la animación. Se comprobó selección mediante Enter.
- Ver contratos queda antes de la tabla de adjudicaciones. Abrió Contratos
  con `aria-selected="true"` y una fila contractual publicada en el caso probado.
  Al cerrar, se conservaron búsqueda y proveedor y el foco regresó al botón.
- Ver detalle por cuenta seleccionó la pestaña de cuentas existente.
- Una alerta real mostró monto observado de 1.265.282.862 CRC y límite de
  267.055.013 CRC, período 2020–2026 con 2026 parcial, advertencia neutral y
  metodología inicialmente cerrada. Son valores del caso probado, no constantes nuevas.

## Pendientes, decisiones y riesgos

1. **Informe original:** falta para cotejar literalmente las cuatro tareas y
   todos sus transversales. No se certifica esa cobertura documental.
2. **Adjudicación rápida:** sigue pendiente la decisión funcional sobre la regla
   que compara colones con días. No se corrige ni se recalculan sus decisiones;
   se expone la limitación sin afirmar que el monto sea alto.
3. **Cambio intencional de alcance:** la búsqueda y naturaleza jurídica filtran
   resultados, ficha e historial; no los cuatro gráficos e indicadores de mercado.
   Año, tipo, categoría e inclusión de desconocidos siguen delimitando el mercado
   institucional. No es una comparación de todo el mercado nacional.
4. **Cambio intencional de jerarquía:** los contratos están en una pestaña propia,
   no al final de Resumen. Son del procedimiento; no se atribuyen automáticamente
   al proveedor seleccionado cuando hay varios adjudicatarios.
5. **Dependencia de interfaz:** el foco usa DOM de Streamlit y marcadores
   controlados por la aplicación. Cambios futuros de Streamlit requieren repetir
   las pruebas de navegador, especialmente barra fija, teclado y movimiento reducido.
6. Permanecen advertencias deprecadas de `use_container_width` y estados de datos
   no disponibles preexistentes. No se ocultaron ni se sustituyeron por ceros.

No se añadieron datos sintéticos a las fuentes ni se cambió su modelo. Las
pruebas unitarias reutilizan fixtures aisladas para las reglas y errores, además
de snapshots reales para integración. No se solicitó ni ejecutó una nueva
extracción de datos como parte de estas seis mejoras.
