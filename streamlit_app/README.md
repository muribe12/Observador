# SICOP Adjudicaciones Dashboard

Interactive dashboard analyzing procurement (adjudicaciones) data from Costa Rica's SICOP open data portal.

## Institutions covered
- Municipalidad de Pérez Zeledón (3014042056)
- Municipalidad de Heredia (Cantón Central) (3014042092)
- Municipalidad de Belén (3014042090)
- Municipalidad de Desamparados (3014042048)
- Municipalidad de Goicoechea (3014042051)
- Municipalidad de León Cortés (3014042052)
- Municipalidad de Moravia (3014042055)
- Municipalidad de San José (3014042058)
- Municipalidad de Montes de Oca (3014042053)

## Navegación por tareas

Debajo del encabezado hay una sola navegación principal, con presupuesto como
primera tarea. Reutiliza las rutas existentes; no crea módulos ni elimina vistas.

| Tarea | Destino existente |
|---|---|
| Analizar presupuesto | CGR Presupuesto: presupuesto y ejecución |
| Revisar contrataciones | Gasto > Adjudicaciones: procedimientos y productos contratados |
| Investigar proveedores | Gasto > Proveedores: búsqueda, fichas e historial |
| Explorar anomalías | Gasto > Anomalías: señales para revisión |

Cada acción incluye icono, descripción y botón nativo accesible por teclado.
El módulo activo tiene un borde y fondo diferenciados, además de `aria-current`;
**Ubicación actual: Inicio › …** identifica también las vistas de apoyo y los
submódulos. El resumen ejecutivo sigue siendo la pantalla inicial.

**Otras vistas**, dentro del mismo menú y disponible en todos los tamaños,
conserva resumen ejecutivo, duración de procesos, marco legal y contexto,
adjudicaciones abiertas por etapa, correlaciones legales y glosario. Sustituye
el selector móvil duplicado; la fila general de pestañas se oculta, no sus paneles
ni rutas. Las pestañas contextuales de Gasto siguen dando acceso a Oferentes y
Adjudicado sin Contrato, además de adjudicaciones, proveedores y anomalías.

Institución y años se mantienen al navegar. Categoría de producto, tipo y
registros sin fecha/dimensión se conservan para SICOP, pero no filtran presupuesto.
Por eso la barra persistente distingue los filtros CGR aplicados de la selección
SICOP guardada pero no aplicada. No se reinician filtros
al elegir una tarea o una vista de apoyo.

### Tercera sesión de usabilidad (US-01 a US-06)

El presupuesto ofrece **Ver detalle por cuenta** antes de sus indicadores.
El buscador de proveedores aparece al inicio del módulo; seleccionar un resultado
abre y enfoca su historial cargado. Los accesos al expediente y a **Ver contratos**
están junto al selector de procedimiento; los contratos conservan su tabla en una
pestaña propia. Los gráficos de mercado no usan búsqueda, naturaleza jurídica ni
selección de proveedor. La concentración Top 1/Top 3 se consulta en la tabla,
sin gráfico comparativo; sus fórmulas y el gráfico Top 5 por categoría se conservan.
Las anomalías presentan primero una explicación sencilla y dejan las fórmulas en
**Detalles metodológicos avanzados**, sin cambiar las decisiones estadísticas.
La comparación monetaria heredada de adjudicación rápida se identifica como no válida,
pendiente de validación funcional, no como prueba de monto alto.

Véase la [matriz de implementación, auditoría y evidencia de pruebas](USABILITY_SESSION_3_ES.md).

Implementación: [dashboard_navigation.py](dashboard_navigation.py) y
[streamlit_app.py](streamlit_app.py). Pruebas de rutas, ubicación, selección activa
y conservación de filtros en [test_main_navigation.py](test_main_navigation.py);
[test_dashboard_navigation.py](test_dashboard_navigation.py) verifica las rutas
heredadas.

Validación ejecutada: 16/16 pruebas en el lote inicial y 3/3 en la comprobación
dirigida final (18 casos distintos, uno repetido). Incluye conservación de filtros
no vacíos, alcance del presupuesto, los cinco submódulos de Gasto y una regresión
de apertura/cierre de fichas de proveedor. Se bloqueó HTTP durante las pruebas.
Los validadores [validate_user_journeys.py](validate_user_journeys.py) y
[validate_dashboard_layout.py](validate_dashboard_layout.py) se adaptaron al
mismo menú, en lugar de depender de la fila de pestañas retirada.

En navegador se verificaron las cuatro tareas y el regreso al resumen sin
excepciones JavaScript capturadas; las pestañas internas permanecen visibles.
A 1440 × 1000, 768 × 1024 y 390 × 844 se observaron cuatro, dos y una columna,
respectivamente, con descripciones visibles, botones de al menos 44 píxeles y
sin desbordamiento horizontal de página. Presupuesto y ubicación quedaron dentro
del área inicial visible. Se verificaron Tab/Enter, foco visible y descripciones
accesibles; el contraste medido fue 6,47:1 en el botón activo y 5,42:1 en las
descripciones, sin que esto constituya una certificación integral de accesibilidad.

Validación manual:

1. En la pantalla inicial localizar **Analizar presupuesto**, primera acción debajo
   del encabezado, y abrirla con Tab y Enter. Confirmar presupuesto y ejecución CGR,
   botón activo y ubicación actual.
2. Elegir institución, varios años, una categoría y un tipo SICOP. Recorrer las
   cuatro tareas: institución y años no cambian; al volver a contrataciones se
   mantienen categoría y tipo. En presupuesto estos últimos no se anuncian como aplicados.
3. Abrir cada opción de **Otras vistas**. Comprobar la ubicación y regresar mediante
   las tareas principales. En contrataciones comprobar también Oferentes y
   Adjudicado sin Contrato.
4. Repetir con teclado y en móvil/tableta: descripciones visibles, foco contrastado,
   acciones sin truncamiento y sin una segunda fila general de navegación.

## Contexto persistente del análisis

Una sola barra, debajo del encabezado y fija al desplazar la página, muestra
institución, período efectivo, actualización y fuente. **Filtros y alcance de esta
vista** separa filtros aplicados de la selección guardada que no corresponde a
la consulta actual. Encabezados, indicadores y tablas llevan un contexto compacto;
los títulos Plotly incluyen el período sin cambiar los datos del gráfico.
Se reutiliza `st.session_state`, sin otra biblioteca de estado.

### Inventario y diferencias entre selección y consulta

Los filtros globales son institución, años múltiples, categoría de producto,
tipo de procedimiento e inclusión de registros sin fecha o dimensión. No existe
un selector global adicional de rango de fechas. Años sin selección significa
todos los disponibles, no solamente el año en curso.

| Vista | Alcance real y controles locales |
|---|---|
| Contrataciones y anomalías | Institución y filtros SICOP; período por `fecha_adj`. Anualización, cantidad de proveedores y confianza de subcuenta son controles locales de presentación, no otro período. |
| Proveedores | Nombre/cédula y naturaleza jurídica buscan en el registro institucional. Los años, tipo y categoría delimitan adjudicaciones, no la existencia del proveedor. Selección de proveedor, búsqueda en historial, orden, tamaño y página se mantienen; los controles del historial solo se anuncian como aplicados cuando está abierto. |
| CGR: indicadores superiores | Solo el año más reciente entre los seleccionados con datos de esa institución. Tipo y categoría SICOP no se aplican. |
| CGR: evolución y tabla anual | Intersección de años seleccionados y años disponibles CGR. Se informa qué años solicitados no tienen datos. |
| CGR: detalle por cuenta | Año local, flujo ingreso/egreso, nivel y búsqueda literal de cuenta. La barra refleja ese año, aunque los indicadores superiores conserven el más reciente. Si un cambio global invalida año o nivel local, se ajusta a una opción disponible y se explica. |
| Resumen ejecutivo | Adjudicaciones filtradas junto a recepción de ofertas y registros legales institucionales. Cada bloque identifica su propio alcance; no se presenta como un universo temporal homogéneo. |
| Duración | Resumen con filtros SICOP; ciclos observados pliego–contrato con histórico institucional. Clasificación de plazos, solo atípicos, orden y anualización son locales. |
| Etapas: Sin Adjudicar | Histórico institucional sin filtros globales de año, tipo o categoría. Estado, tipo y categoría locales filtran la lista, no los indicadores institucionales superiores. |
| Marco legal y comparaciones | Referencias y comparaciones institucionales; no siguen el período SICOP. |
| Correlaciones legales | Catálogo, resoluciones, informes y correlaciones no siguen el año de adjudicación SICOP. Jurisdicción, nueve municipalidades y tipo de correlación son locales. Elegir ley, resolución o informe abre un detalle, no filtra los indicadores superiores. |
| Expediente | Período propio según adjudicación en firme o, en su ausencia, publicación. Si falta fecha se informa, sin heredar el año de búsqueda. La selección de origen se conserva y se etiqueta como tal. Relacionados del mismo proveedor usan filtros actuales; misma categoría usa histórico institucional. |

Estas diferencias ya existían en las consultas: se hicieron explícitas en lugar
de anunciar todos los filtros guardados como si se aplicaran a todas las fuentes.
Se comparte la resolución de años CGR entre consulta y contexto visible.

### Períodos y actualización

- El año calendario actual, calculado en `America/Costa_Rica`, siempre aparece
  como **Datos parciales**, incluso si un archivo lo marca completado.
- CGR también conserva `current_year_to_date` para períodos anteriores parciales.
  Solo un año anterior con `completed_year` se presenta como **Año cerrado según
  la fuente**. No se deduce cierre fiscal SICOP porque un año haya terminado.
- Comparar años anteriores y períodos parciales genera una advertencia no
  intrusiva. Los ejes anuales identifican el año parcial.
- CGR obtiene actualización de las filas realmente seleccionadas, no de otro
  año. Una búsqueda de cuentas sin resultados muestra actualización no disponible
  para esa selección, en lugar de atribuirle la fecha de otro conjunto.
- SICOP muestra el rango de descarga/archivo local, con procedencia ampliada
  en Fuentes; no afirma que sea la actualización individual de cada expediente.
  Donde no existe una fecha legal unificada se indica expresamente.

**Limpiar filtros** conserva su comportamiento: borra años, tipos y categorías
globales, incluye registros sin dimensión y mantiene institución y controles
locales. No equivale a borrar la búsqueda de proveedor o el año local CGR.
La limpieza específica de proveedores sigue disponible.

Implementación: [analytical_context.py](analytical_context.py),
[streamlit_app.py](streamlit_app.py), [cgr_budget_view.py](cgr_budget_view.py) y
[provider_search.py](provider_search.py). La revelación de resultados de proveedores
respeta la altura de la barra para no ocultar el destino del foco.
Pruebas: [test_analytical_context.py](test_analytical_context.py),
[test_provider_search.py](test_provider_search.py), [test_main_navigation.py](test_main_navigation.py),
[test_accessibility.py](test_accessibility.py) y [test_remaining_ux.py](test_remaining_ux.py).

Validación automática: **25/25 pruebas** dirigidas, con HTTP bloqueado, incluyendo
sincronización consulta/contexto, cambios de año local, resultados vacíos,
persistencia, limpieza, expediente fuera del período seleccionado y regresiones
de búsqueda de proveedores. La comprobación final de estados anuales y tabla CGR
pasó 9/9 casos adicionales (repetidos del lote anterior). Los nueve archivos Python afectados compilan.
El modelo nuevo y sus pruebas no presentan diagnósticos Pylance.

En navegador se verificó una sola barra, fija a 56 píxeles al desplazar,
sin desbordamiento horizontal a 1440 × 1000, 768 × 1024 y 390 × 844.
Su altura cerrada fue aproximadamente 188/188/196 píxeles. La tabla y los gráficos
anuales CGR mostraron 2020–2026; los indicadores, solo 2026; el detalle elegido,
2025. Una búsqueda de cuentas vacía no atribuyó una actualización ajena.
Se comprobaron apertura del alcance con Enter y foco visible, anuncio accesible
de resultados, selección/cierre de proveedor por teclado y destinos de foco no
ocultos por la barra. Esto no constituye una certificación integral de accesibilidad.

Validación manual:

1. Seleccionar San José y 2025 + 2026. Desplazar resumen, contrataciones y
   anomalías: institución y período permanecen visibles; 2026 indica datos parciales.
2. Abrir presupuesto: verificar período de la serie/tabla y año único de los
   indicadores superiores. Comparar etiquetas parciales y cierres certificados.
3. En detalle por cuenta elegir 2025, flujo y búsqueda. Contrastar barra, filas y
   gráfico; probar una búsqueda sin coincidencias. Seleccionar globalmente solo
   2026 y comprobar el aviso de ajuste del año local.
4. Recorrer proveedores, etapas y correlaciones: la selección global se conserva,
   pero la barra explica cuándo no aplica. Abrir/cerrar historial y comprobar
   que no se anuncian controles ocultos como filtros aplicados.
5. Consultar un expediente de 2025 mientras el análisis está en 2026: el detalle
   muestra su período propio; al volver, el análisis conserva 2026.
6. Usar **Limpiar filtros** y comprobar que institución y controles locales
   permanecen, mientras se restablecen los globales.
7. Repetir a 1440 × 1000, 768 × 1024 y 390 × 844: barra única, sin desbordamiento,
   contenido legible al desplazar, Tab/Enter en alcance y limpieza, y resultados
   de proveedores visibles debajo de la barra al recibir foco.

## Desglose expandible de cuentas CGR

En **Analizar presupuesto → Detalle por cuenta**, la primera visualización es
**Explorar cuentas y rubros**. Cada cuenta muestra código, nombre, presupuesto
publicado y una acción visible **Ver desglose**, con el chevron nativo.
Las cuentas sin rubros ofrecen **Ver resultados · sin subcuentas publicadas**.
Enter o Espacio y el mouse permiten abrir/cerrar sin cambiar de módulo.
La tabla completa, el gráfico general Top 15 y la descarga se conservan.

Al abrir se muestran presupuesto, ejecutado, saldo y porcentaje publicados con
dos decimales, una comparación horizontal sencilla, período/consulta de esa
cuenta y sus rubros directos. Los breadcrumbs identifican la ruta por código y
descripción. Los estados de carga, ausencia de subcuentas y error están dentro
del área expandida; los errores se registran en el logging existente.

La relación usa `account_code`, `flow`, institución y año, no el nombre.
Reutiliza los niveles del normalizador CGR: egresos tienen tres segmentos;
ingresos conservan sus segmentos y ceros de relleno. Solo se enlazan ancestros
publicados. Si falta un nivel intermedio, se conserva el siguiente ancestro
disponible; no se inventa una cuenta. La lista inicial omite descendientes cuyos
ancestros ya coinciden con los filtros, evitando mostrar dos veces el mismo nodo.

**Importante:** búsqueda y nivel filtran la lista inicial, no la composición de
la cuenta expandida. Dentro del desglose se muestran sus rubros publicados del
mismo año y flujo aunque no coincidan con la búsqueda inicial. La barra principal
conserva los filtros; cada bloque identifica su propio alcance. No se suman padres
e hijos ni se recalculan saldo o porcentaje.

La variación interanual es la diferencia del **ejecutado** de la misma cuenta
respecto al año inmediatamente anterior, solo si ambos están dentro de los años
seleccionados. Su porcentaje es diferencia / valor absoluto anterior × 100.
Una base cero no produce un porcentaje ficticio; un año o monto ausente no
se convierte en cero. Se conserva la advertencia de comparación parcial/cerrada
y una tabla con los valores publicados para los años seleccionados.

La apertura se conserva al navegar, buscar o cambiar de año cuando la cuenta
continúa disponible. Se separa por institución y flujo: no se reutiliza una
cuenta de ingresos como si fuera una de egresos.

Archivos: [cgr_account_detail.py](cgr_account_detail.py),
[cgr_budget_view.py](cgr_budget_view.py), [streamlit_app.py](streamlit_app.py),
[test_cgr_account_detail.py](test_cgr_account_detail.py) y
[test_dashboard_assistant_app.py](test_dashboard_assistant_app.py), cuyo adaptador
de pruebas ahora serializa también los eventos booleanos de los expandibles nativos.

Validación automática: **25/25 pruebas**, con HTTP bloqueado. Incluye 12 casos
nuevos de jerarquía, ceros/ausencias, comparación, valores publicados,
expansión/contracción, persistencia y error dentro del panel; además, regresiones
de contexto analítico y navegación. Se verificaron las **126 combinaciones reales**
de institución, año y flujo del archivo CGR, sin duplicar nodos.

La comprobación adicional de los 12 casos de desglose pasó 12/12, incluyendo
cambio de año con importes reales y regreso entre ingresos/egresos. El ajuste
final de ejes compactos pasó su prueba de interacción y valores.
En navegador se verificaron Enter, Espacio y mouse, seis niveles de ingresos,
foco visible y sin desbordamiento a 1440 × 1000, 768 × 1024 y 390 × 844.
Incluso el gráfico del sexto nivel mantiene ancho adaptable (aproximadamente
221 píxeles en móvil). Esto no es una certificación integral de accesibilidad.

Validación manual:

1. Seleccionar San José y 2025 + 2026; abrir **Detalle por cuenta**, año 2026,
   flujo EGRESO. Abrir **0.00.00 · REMUNERACIONES** con Enter o mouse.
   Comprobar presupuesto ₡45,393.14 M, ejecutado ₡29,689.56 M,
   saldo ₡15,703.58 M y ejecución 65.41 % contra la tabla/fuente.
2. Abrir **0.01.00**, luego **0.01.01**. Comprobar breadcrumbs, rubros,
   valores por cuenta y aviso de ausencia de subcuentas en el último nivel.
3. Contraer y abrir de nuevo. Recorrer contrataciones y volver a presupuesto:
   conservar institución, años, búsqueda y apertura razonable.
4. Buscar una cuenta hija o seleccionar otro nivel: mostrar coincidencias en la
   lista inicial, pero no ocultar los rubros al explorar una cuenta padre.
5. Probar INGRESO y recorrer niveles más profundos; verificar códigos completos.
6. Probar un solo año, un ejecutado anterior cero y una búsqueda sin resultados:
   no inventar variaciones, porcentajes ni subcuentas.
7. Repetir con teclado, móvil y tableta; verificar foco visible, chevrons,
   nombres legibles y ausencia de desbordamiento horizontal.

## Presentación de datos ausentes

`display_values.py` centraliza la normalización de escalares, columnas de origen,
importes, tablas y etiquetas/ayudas de gráficos. Reconoce nulos reales de pandas,
cadenas vacías, `NaN`, `null`, `undefined` y números no finitos. La coincidencia de
tokens es completa: no altera nombres válidos como «Null Solutions S.A.», cédulas
con ceros iniciales ni el valor cero.

Antes de mostrar una ausencia se intenta la relación por cédula exacta con el
registro SICOP disponible de las nueve municipalidades. Se respeta el nombre
publicado en la adjudicación cuando existe. El nombre del registro es de referencia:
no certifica el nombre histórico a la fecha del acto. No se modifican los Parquet
originales ni se deducen nombres por similitud.

La ausencia conserva su significado:

- **No disponible en la fuente**: el archivo/campo no aporta un valor.
- **No fue posible relacionar el dato**: existe una identificación de proveedor,
  pero falta el nombre relacionado.
- **Pendiente de actualización**: falta la fecha de actualización del perfil o expediente.
- **No aplica** y **Dato no disponible**: contextos explícitos disponibles para los consumidores;
  no se deducen automáticamente de un nulo.

Las relaciones y los cálculos no usan estos mensajes como valores monetarios.
Importes y tipos de cambio desconocidos permanecen nulos; una suma sin importes
informados no se convierte en cero. Un cero publicado se conserva incluso si
existe otro importe de respaldo. Los gráficos que requieren un monto omiten las
coordenadas desconocidas, no las dibujan en cero; en las anomalías de duración se
explica cuántos procesos siguen disponibles en la tabla.

Las tablas usan una copia de presentación y el `placeholder` nativo de Streamlit:
conservan números para ordenar, identificadores para seleccionar filas y la
configuración de columnas existente. No dependen de estilos para ocultar nulos:
el navegador aplica el mensaje también a números, fechas y enlaces. Las columnas
con ausencias reciben ancho suficiente para leer el mensaje si no tenían un ancho
explícito. Los CSV analíticos conservan los nulos
como celdas vacías; los informes de lectura humana usan los mensajes anteriores.
Los tokens técnicos inesperados, tipos inválidos y números no finitos generan
advertencias mediante `logging`, acotadas por campo/tipo para evitar repetición.
No se registran valores originales, nombres ni identificaciones de registros.
La limpieza también se aplica al ETL y a los puntos de entrada heredados de la raíz
y `observador`; su ejecución con PostgreSQL requiere esa fuente local.

Validación desde la raíz del proyecto (sin añadir `streamlit_app` a `PYTHONPATH`,
para evitar que el script homónimo oculte el paquete de pruebas):

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_display_values streamlit_app.test_missing_values_app
```

Validación manual:

1. Seleccionar San José y abrir **Gasto > Anomalías > ¿Por qué se marcó?**.
   Revisar un registro sin proveedor relacionado y abrir su expediente.
2. Comprobar proveedor, cédula, fechas e importes en el expediente y el perfil:
   ausencia explicada, sin `NaN`, `null`, `undefined` ni campos vacíos.
3. Revisar tablas, ayudas de gráficos y las vistas de duración, presupuesto y
   registros legales; ordenar y seleccionar filas para confirmar la navegación.
4. Confirmar que un cero publicado aparece como **₡0** o **0 días**, y que los
   importes ausentes no aparecen como cero. Descargar un informe de lectura humana.

Archivos de esta corrección (además de este documento):

- Normalización y preparación: [display_values.py](display_values.py),
  [streamlit_app.py](streamlit_app.py), [transform.py](../src/transform.py).
- Anomalías, expediente y proveedores: [anomaly_explainer.py](anomaly_explainer.py),
  [anomaly_rules.py](anomaly_rules.py), [procedure_detail.py](procedure_detail.py),
  [provider_profile.py](provider_profile.py).
- Presentación, presupuesto, asistente e informes:
  [dashboard_presentation.py](dashboard_presentation.py), [reading_card.py](reading_card.py),
  [cgr_budget_view.py](cgr_budget_view.py), [dashboard_assistant.py](dashboard_assistant.py),
  [drill_through.py](drill_through.py), [export_reporting.py](export_reporting.py).
- Entradas heredadas: [dashboard.py](../dashboard.py),
  [dashboard_adjudicaciones.py](../dashboard_adjudicaciones.py),
  [Observador](../observador/app.py), [explorador_sicop.py](../observador/explorador_sicop.py).
- Pruebas nuevas: [test_display_values.py](test_display_values.py),
  [test_missing_values_app.py](test_missing_values_app.py). Regresiones actualizadas:
  [test_performance.py](test_performance.py), [test_procedure_detail.py](test_procedure_detail.py),
  [test_provider_profile.py](test_provider_profile.py),
  [test_high_priority_ux.py](test_high_priority_ux.py).

## Relaciones de proveedores

El modelo de identidad, las claves reales, las causas de discrepancias y los
ejemplos antes/después están documentados en
[Relación de procedimientos y proveedores](SUPPLIER_RELATIONSHIPS.md).
La aplicación prioriza los adjudicatarios publicados, usa contratos solo como
respaldo explícito y nunca identifica un proveedor únicamente por su nombre.
Las órdenes conservan su grano por línea; las versiones contractuales no
multiplican filas. Las relaciones no recuperables muestran
**No fue posible relacionar el proveedor** y conservan la evidencia en el expediente.

## Búsqueda y selección de proveedores

Los resultados aparecen inmediatamente después de **Buscar proveedor** y
**Buscar proveedores**, antes de los gráficos. El encabezado **Resultados de la
búsqueda** y la cantidad están junto a la lista, que muestra nombre, cédula,
adjudicaciones del período y **Ver detalle** por proveedor. La lista se pagina
de cinco en cinco y el selector permite elegir cualquier coincidencia.

Con una coincidencia se muestran tanto el resultado como su ficha identificada.
Con varias no se elige una empresa automáticamente: hace falta una selección
explícita. **Cerrar detalle del proveedor** conserva el término de búsqueda,
los filtros y los resultados. Los proveedores conocidos sin adjudicaciones en
el período siguen disponibles, con conteo cero explícito; no se confunden con
una búsqueda sin coincidencias.

Hay estados de búsqueda en curso, cero/una/varias coincidencias y error, sin
presentar una consulta fallida como cero resultados. Un aviso accesible anuncia
los resultados. Solo se desplaza la vista si el primer resultado está fuera del área
visible; no se mueve el foco del buscador. Los resultados nuevos reciben un
resaltado temporal que respeta la preferencia de movimiento reducido. Al abrir
o cerrar una ficha explícitamente, el foco pasa al encabezado correspondiente.

Implementación: [provider_search.py](provider_search.py) e integración en
[streamlit_app.py](streamlit_app.py). Pruebas:
[test_provider_search.py](test_provider_search.py), con regresiones de perfil e
historial en [test_provider_profile.py](test_provider_profile.py) y
[test_provider_history.py](test_provider_history.py).

Validación realizada: 50 de 52 casos pasaron en el lote amplio. Los otros dos
requerían actualizar sus precondiciones de selección y tamaño de página; ambos
pasaron después en una ejecución dirigida de seis pruebas, incluidas las cuatro
pruebas puras de búsqueda. Las diez pruebas específicas de búsqueda pasaron.
En navegador se verificaron escritorio (1440 × 1000), tableta (768 × 1024) y
móvil (390 × 844), sin desbordamiento horizontal de página, además de selección
y cierre por teclado, conservación del foco del buscador, desplazamiento
condicional y movimiento reducido.

Validación manual:

1. Abrir **Gasto > Proveedores**, buscar `3101047695` y pulsar Enter o
   **Buscar proveedores**. Confirmar resultado, cantidad y ficha antes de los gráficos.
2. Buscar `auto`: comprobar varias coincidencias y ninguna empresa preseleccionada.
   Llegar con Tab a **Ver detalle**, activarlo con Enter y confirmar la ficha elegida.
3. Cerrar la ficha: verificar que búsqueda y filtros no cambiaron, que los
   resultados siguen visibles y que el foco vuelve al encabezado.
4. Probar un texto inexistente: comprobar **0 proveedores encontrados**, sin ficha
   anterior visible. En un error de consulta debe aparecer el mensaje de error,
   nunca un falso conteo cero.
5. Repetir en escritorio, tableta y móvil: controles legibles y seleccionables,
   resultados junto al buscador y sin desplazamientos repetidos al abrir expedientes.

## Historial y conteo de adjudicaciones por proveedor

El indicador, la ficha y el historial usan el mismo conjunto filtrado de relaciones
publicadas institución–procedimiento–cédula. Las líneas duplicadas no aumentan el
conteo ni se exige contrato. El detalle tiene paginación y exportación completa,
sin limitar el selector a cincuenta proveedores.
El botón **Ver adjudicaciones** abre los registros del indicador con búsqueda,
ordenamiento y lectura accesible. Cada expediente se abre en un diálogo;
regresar conserva proveedor, filtros, búsqueda, orden y página.
Consulte la definición, limitaciones de actos históricos, evidencia antes/después,
pruebas y validación manual en
[Conteo e historial de adjudicaciones por proveedor](PROVIDER_AWARD_HISTORY.md).

## San Jose historical recovery

Run locally, without PostgreSQL:

```powershell
.\.venv-1\Scripts\python.exe .\streamlit_app\refresh_data.py --san-jose-history --start-date 01/01/2020
```

This downloads firm-award totals and contest statuses from the current public
SICOP API using bounded, paginated date windows. Refreshed awards have one row per
procedure so totals are not counted once for each historical act. Metadata from
the latest original act is retained where the API has no value, and missing
procedures are appended. It only updates San Jose's local Parquet files.
Before writing, it copies the existing San Jose files and freshness manifest to
`../data/backups/`. Downloaded page counts and persisted procedure IDs are checked.
The backup preserves every original award act; a lower dashboard row count can
therefore reflect deduplication, not loss of procedures.

The result is **partial**, not a certification that all procurement stages are
complete. The legacy CSV endpoints currently return HTTP 404, so contracts, bids,
purchase orders, tender details, appeals, clarifications and awarded suppliers are
not refreshed by this command. Contest-status API windows require both publication
and opening dates, which can exclude exceptionally long procedures. The saved
`data/3014042058_historical_coverage.json` records the requested range, counts,
backup location and outstanding datasets. This local recovery report is ignored by
Git because it contains machine-specific archive and backup paths; it is not an input
to the hosted dashboard. Published data and its manifest are deployed separately.
Freshness is not evidence of completeness.

### Verified exports from the new portal

The current [open-data portal](https://www.sicop.go.cr/app/module/pcont/public/ce-open-data)
requests exports through `pcont/api/v1/public/ceOpenDataPublicController/requestDownload`.
Its official report identifiers are `SV_CONT_0009` (tender details),
`SV_CONT_0012` (bids), `SV_CONT_0013` (awards), `SV_CONT_0014` (contracts),
and `SV_CONT_0015` (purchase orders). Date windows must not exceed 365 days.
These exports require email/code verification; do not bypass it or store codes
or email addresses in configuration, logs or source files. Expired/deleted reports
must be requested again. HTTP 200 alone does not mean a report is ready.

Verified ZIPs are retained outside the app in `../data/sicop_3014042058/new_portal/`.
To import a downloaded tender-details ZIP:

```powershell
.\.venv-1\Scripts\python.exe .\streamlit_app\import_sicop_exports.py --detalle-pliego <ZIP-path>
```

The importer reads the named tender-details member, not the separate line-items
member. New exports have a header on the first row (no title row to skip).
It validates the schema, institution, procedure identifiers and dates, backs up
the current dataset, preserves existing procedure keys and records actual import
coverage in `data/3014042058_historical_coverage.json`. Other export schemas must
be verified before import; unavailable fields must not be invented.

The importer also supports `--ofertas`, `--ordenes-pedido` and `--adjudicatarios`.
Orders may arrive as a plain CSV rather than ZIP. Exact duplicate source rows
are removed before checking business keys. Orders referencing procedures whose
institution cannot be corroborated are quarantined in the backup directory,
counted in the coverage report and **not** silently attributed to San Jose.
Supplier links come from `Det Proveedores Adj.csv`; names are looked up in the
local official supplier catalog. New links have missing monetary values and
`monto consultado=False`; existing verified monetary values are not overwritten.
Source line-level amounts are retained in the original ZIP, not summed without
reconciling award versions and currencies.

`sicop_portal_exports.py` requests reports (`request --dataset <name> --year <year>`)
and downloads them (`download --report-id <id>`). Only provide `SICOP_EMAIL` and
`SICOP_CODE` in the current process environment after authorization; the helper
never writes these values into metadata. National reports require explicit
authorization and `--all-institutions`; institution filtering must precede import.
If SICOP has accepted the code but is still generating a report, use
`download --report-id <id> --resume`, without requesting or submitting another
code. Request metadata outside the app records only report handles, filters and
generation/download status. A pending report is not a completed dataset.

## Features
- Responsive card-based interface with compact navigation and mobile layouts
- Top proveedores by awarded amount
- Top 50 adjudicaciones by amount
- Temporal and type/modality analysis
- CGR budget and execution overview with annual trends and account-level detail
- Spending concentration analysis
- Statistical anomaly detection (2σ)
- Full detail table with CSV exports
- Filters: date range, procedure type, proveedor, status

## Legal references

The Correlaciones Legales view retains four sections: Leyes (SINALEVI),
Casos (Nexus), Informes (Contraloría), and Correlaciones. Its links are computed
from explicit references in the datasets, without a generative AI agent.
The former generative agent remains removed. The dashboard now includes a
local, deterministic question-answering assistant; no OpenAI credentials,
model providers, or external AI services are required.

## Ask the Dashboard

Click **Preguntar al dashboard**, directly below **Guía Rápida** in the header.
Ask in Spanish or English, select a suggested question, or clear the conversation.
A dialog opens with the question field visible above the scrollable conversation.
Close it with its **X**, Escape, or a click outside; reopen it from the same button.
Opening the panel and sending questions use Streamlit fragments, without
recalculating all dashboard tabs. The panel retains the current view's context.

Examples (availability depends on the active page):
- Executive summary: `gasto`, `How many records are displayed?`, `anomalias`.
- Gasto / Adjudicaciones: `top 5 categorias por monto`, `tendencia gasto`,
  `compare spending 2025-01 versus 2025-02`.
- Category share: `porcentaje categoria <exact category label>`.
- CGR: `presupuesto`, `egreso ejecutado`, `compare presupuesto 2024 versus 2025`.
- Legal cases: `registros` respects the all-municipalities and jurisdiction controls.
- Every page: `¿Que informacion se muestra actualmente?`.

### Architecture and safeguards

`streamlit_app.py` and `cgr_budget_view.py` publish existing KPI values and
explicit chart-column projections into a fresh, page-local `Catalog`.
`dashboard_assistant.py` normalizes questions, classifies allowlisted intents,
maps metrics/dimensions, executes deterministic lookups/rankings/comparisons,
validates results, and formats the response. `dashboard_assistant_ui.py` renders
the session-only conversation inside the existing app.

The engine receives no source tables, file paths, database handles, credentials,
or network clients. It cannot change data, run SQL/Python supplied by users,
or query arbitrary fields. Its explicit result allowlist is not a replacement
for authentication: this dashboard does not define user roles. If role-based
access is introduced, the publisher must expose only authorized results and
intersect the context allowlist with the user's permissions.

Answers include the result, source component, applicable scope, selected filters,
and freshness. SICOP freshness is local file modification time, not transaction
coverage. CGR preserves millions of CRC and partial-year warnings. Legal-source
freshness is reported as unavailable. Main filters are listed for traceability,
but each answer states when they do **not** apply, such as institution-wide
unawarded counts and Marco Legal indicators.

The original KPI calculations are reused, not replaced. Category percentages
use the chart's existing rounded `pct`. Comparisons subtract two published period
values; relative change is `(second - first) / first * 100` only for a positive
base. Missing months are not zeros. `this month` means the current calendar month
in Costa Rica, not the last month with records. Ask explicitly for
`ultimo mes disponible` when appropriate. No forecasts, causal conclusions,
or automatic changes to dashboard filters are supported.

Unsupported questions return:
`I cannot determine this from the information currently available in the dashboard.`
The interface retains this canonical refusal and adds Spanish recovery guidance.
Ambiguous metrics, dimensions, or periods request clarification. Use exact chart
labels and YYYY-MM / YYYY periods. Unknown predicates fail closed instead of
silently changing the requested calculation. Rankings use deterministic label
ordering for ties, at most 50 rows; trend responses show at most 24 periods.

### Navigation

The block **¿Qué desea revisar?**, above the tabs on every view, gives plain-language
shortcuts to existing views only (logic in [dashboard_navigation.py](dashboard_navigation.py)):

| Shortcut | Opens |
|---|---|
| Resumen ejecutivo | Resumen Ejecutivo |
| Anomalías | Gasto / Anomalías |
| Contrataciones y adjudicaciones | Gasto / Adjudicaciones |
| Duración de procesos | Duración de Procesos |
| Proveedores | Gasto / Proveedores |
| Marco legal y contexto | Marco Legal y Contexto |
| Análisis presupuestario | CGR Presupuesto |

The tabs, their labels and the `dashboard_active_page` / `dashboard_gasto_page`
state keys are unchanged; the shortcuts only set those values. The active shortcut
is filled and exposes `aria-current="page"`; related views (Oferentes, Adjudicado sin
Contrato, Adjudicaciones abiertas por etapa, Correlaciones Legales) keep their parent
shortcut highlighted, and Glosario highlights none. Below 640 px the shortcuts use two
columns and hide the descriptions; the "Ir a vista" selector remains the full list.
Regression tests: `python -m unittest streamlit_app.test_main_navigation` from the
repository root.

### Executive-summary drill-through

Resumen Ejecutivo indicators link to the records behind them (logic in
[executive_drilldown.py](executive_drilldown.py)). A link appears only when the figure equals the
rows of an existing view; counts are the summary's own values, never recalculated.

| Indicator (Resumen Ejecutivo) | Opens | Filter applied |
|---|---|---|
| 💰 Gasto: "Ver las N adjudicaciones" | Gasto / Adjudicaciones, "Detalle Completo" table (open, shown first) | Main filters; Limpiar filtro resets them |
| 🚨 Anomalías and Tasa de Anomalías: "Ver las N anomalías" | Gasto / Anomalías table | Anomalías de monto, non-annualized (same basis as the card) |
| 📢 Recepción de ofertas and Cartera: "Ver los N procedimientos" | Adjudicaciones abiertas por etapa / Sin Adjudicar | `of_status` = Recepción de ofertas; local type/category cleared |
| Etapas abiertas: one link per stage | Sin Adjudicar (`of_status` = stage) or Contrato sin Orden de Pedido | Stage status |

No link is shown for 🔎 Proveedores (the card counts suppliers by procedure, the supplier view by
paid supplier; they differ, e.g. Montes de Oca 515 vs 523), ⚖️ Legal and Concentración Top 10 (no
single table adds up to the figure), indicators with 0 records, or anomalies when fewer than 10
procedures have an amount. The summary has no atypical-duration or sanctioned-supplier indicator.

The destination keeps the municipality and shared filters and shows a banner with the applied
filter, its record count, **← Volver al Resumen Ejecutivo** (keeps municipality and filters) and
**Limpiar filtro** (stage: all statuses; anomalías / contrato sin orden: all awards; adjudicaciones:
resets main filters). The banner disappears if the user changes tab or local filters. The app has
no URL parameters; state is shared through `st.session_state`. Tests:
`python -m unittest streamlit_app.test_executive_drilldown` from the repository root.

### Stage selector

"Adjudicaciones abiertas por etapa" opens with **Elija una etapa**
([stage_explorer.py](stage_explorer.py)): one button per stage showing its full name, its record
count and a short description, plus "Todos los estados" and "Contrato sin Orden de Pedido". The
selected stage is filled and marked with ✔ (never color alone), with `aria-current` and a status
line; stages without records are disabled and say "Sin registros con la selección actual."
Chips list the active filters (institution, stage, local type/category). Switching stage keeps the
institution, the shared filters and the local type/category filters; **Limpiar filtros** removes
them and **← Volver al Resumen Ejecutivo** keeps institution and shared filters. Counts are the
summary's own figures (no extra query) and the stage definitions are unchanged; the existing
"Estado" radio and table below stay in sync because the buttons set the same `of_status` state.
Descriptions are orientative; stages without a specific description show the generic SICOP note.
Tests: `python -m unittest streamlit_app.test_stage_explorer` from the repository root.

### Plain-language reading cards

Dense statistical charts get a direct-reading card ([reading_card.py](reading_card.py)): plain
title, current value, one-sentence meaning, a reference only when the platform already defines it
(its own attention thresholds), the attention level written as text plus a shape (▲ alta, ◆ media,
● baja), an action to the detail view and a "¿Qué significa y cómo se calcula?" definition. Cards
only display values the dashboard already computes. The original charts are kept in collapsed
"Ver gráfico…" sections with a plain-language caption.

| View | Cards | Chart kept in |
|---|---|---|
| Resumen Ejecutivo | Gasto concentrado en pocos proveedores; Adjudicaciones con montos fuera de lo habitual; Procedimientos esperando ofertas | "Ver gráfico de apoyo" (the three gauges) |
| Gasto / Anomalías | Adjudicaciones con montos fuera de lo habitual; Procesos con duración atípica (no attention level: the platform defines no thresholds) | Three "Ver gráfico…" sections (amount scatter, duration scatter, duration by type) |

Remaining dense charts (duration histograms and boxplots, control chart, HHI scatter, concentration
curve, treemap, multi-category scatter) are not converted yet. Tests:
`python -m unittest streamlit_app.test_reading_cards` from the repository root.

### Contextual help and glossary

All plain-language help comes from one registry, [glossary_terms.py](glossary_terms.py); the UI
helpers are in [help_ui.py](help_ui.py) (`tooltip`, `popover_text`, `term_popover`, `term_row`,
`column_help`, `glossary_dataframe`). Each term records its `evidence` (code or repository
documentation). When the repository cannot confirm a meaning, `definition` is `None` and `todo`
states what must be validated; the UI then shows "Definición pendiente de validación" instead of
an invented definition. Statuses: `confirmed`, `todo_functional`, `todo_legal`.

Help is offered as "ℹ" popover buttons (keyboard: Enter/Esc; touch: tap) and as `help=` tooltips
on metrics, filters and table headers. Hover tooltips are an extra aid only: every key term also
has a popover in its view. The Glosario view lists every term with its validation status.
To add or change a definition edit only `glossary_terms.py`. The older glossary in
`interpretation_guidance.py` (legal thresholds, SLA days, procedure amounts) predates this
registry and still needs legal validation. Tests:
`python -m unittest streamlit_app.test_glossary_help` from the repository root.

### Anomaly explanations ("¿Por qué se marcó?")

Gasto / Anomalías keeps both flagged tables (amount and duration) and adds three columns —
*Anomalía detectada*, *Valor observado* and *Referencia* — plus a keyboard-accessible selector and
the **¿Por qué se marcó?** button ([anomaly_explainer.py](anomaly_explainer.py)). The panel states
that the flag is a statistical alert, not a confirmation of irregularity, and lists each
triggered condition (type, factor, observed value, reference, rule), the record data, and a link
to open the case file. The same explanation appears in the procedure detail dialog, tab
"Banderas de Riesgo".

The rules live in one place, [anomaly_rules.py](anomaly_rules.py). Conditions and the legacy
"Razón" texts are exactly the previous ones (checked against a verbatim copy of the old loops);
the module only adds the values behind each flag. Fields the model does not provide are shown as
unavailable rather than simulated: legal/normative basis (the rules are statistical, defined by the
platform) and per-record attention level (only the aggregate rate has a level).
Known limitations: the Marco Legal anomaly rate uses a third definition (`es_anomalia`, global
z-score) and the by-category supplier concentration has its own rule; neither is explained
per record. The rule "adjudicado en 3 días o menos con monto alto" compares the amount with the
average duration in days; it is explained as implemented and flagged for functional validation.
Tests: `python -m unittest streamlit_app.test_anomaly_explanations` from the repository root.

### Coverage and limits

| View | Published results |
|---|---|
| Resumen Ejecutivo | Gasto, awarded record count, statistical anomalies, supplier count, available Top-10 concentration, reception count |
| CGR Presupuesto | Five upper KPIs; annual expense/budget series; filtered account count and Top 15 account-code budget lookups |
| Gasto / Adjudicaciones | Total/count, monthly spending, yearly procedure counts, category amounts/shares/counts, type amounts, displayed supplier and award rankings |
| Gasto / Anomalias | Existing amount-anomaly count and global threshold, only when evaluated |
| Gasto / Proveedores | Four general KPIs, selected supplier amount/category distribution, supplier amount ranking |
| Gasto / Oferentes | Four displayed participation KPIs |
| Gasto / Adjudicado sin Contrato | Existing procedure count |
| Marco Legal | Existing institution-wide concentration and anomaly-rate KPIs, when available; no legal opinions |
| Duracion de Procesos | Three positive-duration average KPIs; not the separately scoped SLA/backlog analyses |
| Adjudicaciones abiertas por etapa | Locally filtered unawarded count, or contract-without-order count |
| Correlaciones Legales | Four upper counts; locally filtered case/correlation counts |
| Glosario | No numeric result catalog; consult the existing definitions/table directly |

Other chart fields, judicial text, arbitrary totals, and new business definitions
are intentionally unavailable. CGR account hierarchy totals/shares/rankings are
not computed by the assistant. Executive legal-source counts are outside its
numeric catalog; consult the card and explicit source-availability state. Fewer than ten positive amounts
means the executive anomaly test was not performed, not "no anomalies."

### Runtime and validation

Requires **Streamlit >= 1.58.0** for native active-tab state. Selecting main or
analytical subtabs reruns the app while preserving filters and existing cached
loads. The active page, local selections, permitted results and freshness form
a context fingerprint; changing it clears prior conversation when the panel is
rendered. History is session-local and limited to 20 exchanges.

Run from this application's directory, using the existing dashboard environment:

```powershell
python -m unittest test_dashboard_assistant test_dashboard_assistant_ui test_dashboard_assistant_app test_dashboard_navigation
```

Engine tests cover exact KPIs, context changes, existing aggregates, trends,
period comparisons, missing/zero data, unsupported predicates, ambiguity,
determinism, allowlist denial, hierarchy restrictions, and input immutability.
AppTest exercises real local data, KPI/visual agreement, municipality/year changes,
category annualization, CGR and legal local filters, history clearing, and
navigation. It does not validate hosted deployment or introduce production changes.
Focused UI tests also cover dialog opening, typed/suggested questions, clearing,
dismissing/reopening, and context refresh after filter changes.

## Dashboard UX workflows

### Shared layout and visual validation

Native Streamlit rows, responsive KPI grids, shared Plotly presentation rules,
and viewport-bounded dialogs retain the existing data and interactions.
Plotly >= 6.3 is required for bounded legend height; no new UI library is added.
Dense supplier facets intentionally scroll inside their own container on narrow
screens; wide data tables retain their native internal scrolling.

The visual harness uses an isolated **separate Edge window**, the local app on
port 8527, and its DevTools endpoint on port 9237. It never targets production
or another browser profile. With those owned helpers running, execute from the
parent workspace using the dashboard's existing Python environment:

```powershell
python .\streamlit_app\validate_dashboard_layout.py --phase after --expand --strict
python .\streamlit_app\validate_dashboard_layout.py --phase panels --panels --strict
python -m unittest streamlit_app.test_dashboard_layout
```

The harness requires `websockets` and Pillow in the validation environment;
neither is imported by the deployed dashboard. It captures 18 leaf routes at
1920x1080, 1440x900, 1366x768, 768x1024 and 390x844, plus supplementary panels.
Screenshots and measured geometry are written to the parent workspace's
`docs/ux-assessment/layout-validation` directory. `--views`, `--widths`, and
`--merge` support targeted revalidation. Use `--server.fileWatcherType none`
for the local capture server to avoid source-change banners during tooling work.
Stop the owned app/browser helpers and remove only their dedicated browser
profile after validation. Screenshots need visual inspection in addition to
the geometry checks; this is not a screen-reader or user-testing certification.

The approved Medium/Low recommendations (UX-09–15, UX-17–20 and UX-22) are
implemented without replacing the existing analytical calculations:

- **Filters (UX-09/10):** empty year, type or category selections mean all
  available values. This includes CGR years. SICOP's missing date/dimension
  records remain included by default; an explicit checkbox excludes them from
  the filtered views. Active filter chips and **Restablecer filtros** show/reset
  this shared context without changing the institution. Scope-specific captions
  still identify components that do not use these filters.
- **Saved views (UX-11):** **Aplicar vista** restores institution and shared
  filters, including the missing-data choice. Legacy views default to including
  missing data. Unavailable saved options generate a compatibility warning;
  empty resulting selections mean all. Descriptions persist, replacement and
  deletion require confirmation, malformed files produce an error, and writes
  use an atomic file replacement. Views are shared local-server storage, not
  private user preferences or guaranteed durable cloud storage. Atomic writes
  do not provide multiworker transaction isolation.
- **Summary and readability (UX-12/13/15):** executive cards precede exports;
  long Top-50 and procedure-detail tables are collapsible. Plotly defaults use
  readable 12px axis/legend text without capping larger annotations. Supplier
  count is separate from concentration; procurement value is not paid fiscal
  execution. Local annualization controls show each chart/table's amount basis.
- **Navigation (UX-14):** at narrow widths, **Ir a vista** exposes all eight
  destinations and stays synchronized with the existing main tabs.
- **Provenance and trust (UX-17/18):** the SICOP header labels local file
  modification, not a unified refresh. **Fuentes, cobertura y alcance** in the
  sidebar shows SICOP coverage, CGR retrieval/coverage and unavailable legal
  freshness. The placeholder policy link is removed. TXT exports are
  descriptive analyses, not audit reports.
- **Procedure investigation (UX-19):** in **Gasto → Adjudicaciones**, expand
  **Ver tabla y abrir un procedimiento**, select one row, and choose
  **Abrir detalle del procedimiento seleccionado**. The existing detail renderer
  opens in a dialog. **Volver a la vista** or dismissal clears the lookup while
  preserving the analytical page and shared filters. Manual lookup remains.
- **Assistant recovery (UX-20):** Spanish launch/recovery labels and readable
  local-filter names supplement the existing allowlisted suggestions. The
  engine's canonical refusal and numerical rules are unchanged.
- **Lazy views (UX-22):** only the active main/analytical subtab renders.
  Necessary shared preparation is cached by institution, snapshot/catalog
  versions, and preparation-rule versions; cached loaders remain in use,
  and explicit local control state survives navigation. A loading indicator
  accompanies institution-data loading.

### Load-performance safeguards

Prepared institution frames and observed contract-cycle results use one-hour
`st.cache_data` caches, each limited to three institution/version combinations.
Snapshot changes invalidate both; CGR catalog and preparation-code changes also
invalidate prepared frames, and timeline-code changes invalidate observed cycles.
Cached results are returned as independent copies. Shared filters, page-local
assistant results, official/fallback status evaluation, and current-date backlog
ages remain live.

Supplier text is deduplicated/sorted before grouping. Repeated timeline dates are
parsed once per distinct value using the existing scalar parser. Duration analysis
reuses loaded raw snapshots instead of reading four Parquet files on every visit;
missing required snapshots still produce an explicit error.

See [APP_PERFORMANCE_OPTIMIZATION.md](APP_PERFORMANCE_OPTIMIZATION.md) for measured
before/after results, browser limitations, and remaining opportunities.
Equivalence, cache invalidation, copy isolation, and caught duration-error
regressions are covered by [test_performance.py](test_performance.py).

Regression coverage is in [test_remaining_ux.py](test_remaining_ux.py),
[test_dashboard_assistant_ui.py](test_dashboard_assistant_ui.py), and the existing
dashboard/navigation suites. From the parent workspace with the dashboard's
Python environment, run the focused additions:

```powershell
python -c "import streamlit_app, sys, unittest; sys.path.append('streamlit_app'); unittest.main(module=None, argv=['unittest', 'streamlit_app.test_remaining_ux', 'streamlit_app.test_dashboard_assistant_ui'])"
```

Local AppTest measurements, one startup and one warm visit per destination:

| Journey | Before | After | Rendered charts before → after |
|---|---:|---:|---:|
| Startup / Executive | 6.893s | 2.542s | 46 → 4 |
| Gasto / Adjudicaciones | 3.848s | 1.560s | 46 → 7 |
| CGR / annual overview | 3.657s | 1.219s | 46 → 2 |
| Return to Executive | 3.758s | 1.320s | 46 → 4 |

These are local execution observations, not production latency guarantees or
user task-time measurements. UX-04 (legal validation), UX-16 (approved analytical
definitions/thresholds), and UX-21 (assistive-technology chart equivalence)
remain blocked pending the relevant specialists. No WCAG conformance or user
testing is claimed. No deployment configuration or source data is changed.

### Procedure detail (expediente)

[procedure_detail.py](procedure_detail.py) builds one neutral record per
procedure (`build_record`) and renders it (`render_record`) inside the existing
modal dialog, so the page, sub-tab, municipality and filters stay untouched.
Tabs: Resumen, Línea de tiempo, Alertas (with the "¿Por qué se marcó?" panel),
Fuentes y datos and Procedimientos relacionados. Every value shows its source. Missing values
use the evidence-based states below; a real `0` is shown as `0`. Awarded and
not-yet-awarded procedures are supported. Missing milestone dates distinguish
source absence, pending publication, explicit non-applicability and recovery/validation errors.

- Opened from: anomaly tables ("Abrir expediente"), Sin adjudicar, Contrato sin
  orden de pedido, Adjudicado sin contrato and the procedure lookup.
- Direct link: `?institucion=<cédula>&procedimiento=<número>` (the URL is set
  when the detail opens and the `procedimiento` parameter is removed when it
  closes; Esc or "← Volver a los resultados" closes it).
- Fields the data does not provide (never invented): fuente de recursos,
  naturaleza jurídica del proveedor, documents/direct links, order-of-purchase
  dates. They are listed in the "Fuentes y datos" tab.
- Tests: `python -m unittest streamlit_app.test_procedure_detail`.

#### Disponibilidad de los datos: modelo centralizado

[`data_availability.py`](data_availability.py) centraliza `DataAvailability`,
`DataValue`, mensajes, ayuda y diagnóstico. La migración se realiza en las
fronteras de lectura/presentación; no cambia archivos de origen, indicadores
ni reglas de anomalías. `MissingReason` y `DateState` mantienen compatibilidad
con consumidores existentes, pero sus mensajes proceden del modelo común.

| Estado interno (no visible en la interfaz) | Mensaje | Evidencia necesaria |
|---|---|---|
| AVAILABLE | Dato disponible (o su valor) | Valor válido; cero y False se conservan |
| NOT_AVAILABLE_AT_SOURCE | No disponible en la fuente | Corte consultado sin el campo/valor, o carencia documentada |
| NOT_APPLICABLE | No aplica | Dato explícito de la fuente o condición del registro |
| PENDING_UPDATE | Pendiente de actualización | Estado abierto verificado; nunca solo un valor vacío |
| RELATIONSHIP_NOT_RESOLVED | No fue posible relacionar el dato | Vínculo no verificable con identificadores estables |
| QUERY_ERROR | No se pudo consultar la información | Error de recuperación, esquema, consulta o validación |
| UNKNOWN | Estado del dato desconocido | Causa sin evidencia suficiente; incluye una tabla local no cargada |

La falta de un archivo local **no demuestra** que SICOP omita el dato.
“En la fuente” se limita al corte efectivamente consultado, no a todo el portal.
Un historial o grupo relacionado consultado correctamente con cero coincidencias
es un resultado disponible, no un error ni un proveedor no identificado.

Migración:
- [`display_values.py`](display_values.py): normalización, formateadores,
  tablas y gráficos; los vacíos sin contexto ahora son UNKNOWN. Incluye los
  importes en millones de [`dashboard_presentation.py`](dashboard_presentation.py).
- [`procedure_timeline.py`](procedure_timeline.py) y
  [`procedure_detail.py`](procedure_detail.py): fechas, ventana, proveedor,
  contratos, campos ausentes y estados de fuentes. La hora y las fechas no
  se inventan; una fuente alternativa válida puede suministrar el dato.
- [`supplier_relationships.py`](supplier_relationships.py),
  [`provider_profile.py`](provider_profile.py) y
  [`anomaly_explainer.py`](anomaly_explainer.py): estados del vínculo por
  identificación; nombre ausente y vínculo fallido no son la misma causa.
- [`anomaly_rules.py`](anomaly_rules.py): fundamento normativo no documentado
  en la plataforma, sin inferir una ley ni modificar reglas.
- [`drill_through.py`](drill_through.py) y
  [`related_procedures_view.py`](related_procedures_view.py): disponibilidad
  separada del resultado de la relación; cero coincidencias sigue siendo válido.
- [`provider_history.py`](provider_history.py),
  [`provider_search.py`](provider_search.py) y
  [`streamlit_app.py`](streamlit_app.py): errores de consulta sin totales cero
  falsos, reintentos y filtros conservados.
- [`duration_review.py`](duration_review.py),
  [`data_provenance.py`](data_provenance.py) y
  [`cgr_budget_view.py`](cgr_budget_view.py): ausencia desconocida y errores
  presupuestarios, sin mostrar la excepción cruda.

Diagnóstico: `log_status` usa el logging existente y adjunta
`data_availability` con fuente, campo, claves públicas de institución,
procedimiento, contrato/cartel, tipo de problema y `queried_at` en ISO UTC.
No registra nombres, cédulas de proveedores, valores crudos ni mensajes de
excepción. La trazabilidad de adjudicatarios se conserva en su tabla de evidencia,
no se duplica en logs. La ayuda indica cuándo consultar el expediente, esperar
una actualización o reintentar/reportar el problema.

Pruebas nuevas en [`test_data_availability.py`](test_data_availability.py):
los siete estados y su presentación Streamlit, cero/False/identificaciones,
tokens técnicos, prioridad de errores, metadatos de fuentes, privacidad de
logs, fechas, proveedores, resultados relacionados, fundamento normativo y
ausencia de un contador exitoso ante un historial fallido.

Validación ejecutada: **13 pruebas nuevas aprobadas**. Regresiones dirigidas
de 111 y 101 casos: se actualizaron las expectativas que asumían ausencia en
la fuente para cualquier vacío y las etiquetas antiguas de error; sus casos
fallidos se revalidaron con los consumidores correspondientes. La última
ejecución terminó con **26/26 aprobados**, incluidos los siete estados y el
error dentro de una cuenta expandida. Los 18 archivos Python de implementación
y pruebas nuevas compilan; no hay errores Pylance en el modelo, expediente,
cronología, historial ni aplicación principal.

En navegador, el expediente real `2020CD-000095-0015499999` mostró los estados
sin tokens técnicos visibles ni excepciones. Se comprobó activación por Espacio
y ausencia de desbordamiento del diálogo en anchos de 1440, 768 y 390 px.
Las pruebas de interfaz con fallos inyectados usan AppTest, no datos simulados
en producción. No se certifica accesibilidad integral ni cobertura exhaustiva
de todos los valores históricos.

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_data_availability
```

Validación manual:
1. Abra un expediente conocido y revise proveedor, cronología, contratos y
   “Fuentes y datos”: cada ausencia debe corresponder a su evidencia.
2. En un procedimiento abierto, confirme fechas pendientes solamente si la
   fuente está cargada; un archivo ausente debe indicar causa desconocida.
3. Revise “Fundamento normativo”: la plataforma no documenta una norma para
   sus alertas estadísticas; no debe inventar una referencia legal.
4. En proveedores, abra el historial, busque sin coincidencias y compruebe
   que mantiene el total y filtros. Una consulta fallida debe ofrecer
   reintento, sin anunciar cero adjudicaciones.
5. En “Procedimientos relacionados”, diferencie falta de identificación,
   información insuficiente, fallo y cero coincidencias verificadas.

#### Procedimientos relacionados: criterios y estados

La pestaña sustituye el título ambiguo **Relacionados**, sin crear una nueva
ruta. Las relaciones son descriptivas: ninguna similitud acredita una
irregularidad, una adjudicación adicional ni una relación fuera de la institución.

El código anterior ya consultaba dos criterios en `enriched_all`, el histórico
de adjudicaciones de la institución elegida, obtenido de sus archivos SICOP:

| Grupo | Criterio real | Alcance real |
|---|---|---|
| Del mismo proveedor | Intersección de identificaciones jurídicas normalizadas en `cedulas_prov`; nunca comparación por nombre | Institución seleccionada y candidatos incluidos en `filtered_procs` (años, categorías, tipos y tratamiento de dimensiones desconocidas globales) |
| De la misma categoría | Igualdad de `categoría`, una clasificación automática de la plataforma | Histórico institucional; no aplica los filtros globales temporales, de categoría ni de tipo |

`cedulas_prov` procede de `adjudicatarios`, con la alternativa de contratos
verificables cuando falta la relación publicada. `fuente relación` conserva el
origen. Se excluye el expediente de referencia por `número de procedimiento`
normalizado y se presenta una fila por procedimiento, no por línea ni proveedor.
Múltiples identificaciones compartidas se conservan juntas al deduplicar.

**No se agregan criterios:** misma institución es el alcance previo de carga,
no un nuevo grupo de coincidencias. Tipo de procedimiento y condiciones de
anomalía no se comparan. Tampoco se relacionan empresas por similitud de nombre.
Una categoría genérica sigue siendo una agrupación automática, no prueba de que
sean compras idénticas.

Cada grupo explica «Estos resultados se relacionan porque…», identifica los
campos y muestra **Razón de la relación** por fila. El proveedor incluye
**Identificación jurídica compartida** y **Origen del vínculo de proveedor**.
Ambos grupos identifican la institución, el total y el alcance; mantienen las
vistas previas de 10/5 filas. La descarga incluye todos los resultados de cada
grupo y sus razones, no solo la vista previa.

Se corrige la causa del mensaje falso de cero: `find_related_procedures` antes
devolvía un DataFrame vacío tanto al faltar la referencia o los identificadores
como al no encontrar coincidencias. La interfaz convertía cualquier vacío en
«No hay otros procedimientos de este proveedor». Ahora
`related_procedure_result` devuelve filas, explicación y un estado explícito:

- **Resultados disponibles:** referencia y criterio verificables, con coincidencias.
- **Sin procedimientos relacionados:** consulta válida sin coincidencias dentro
  del alcance indicado; no afirma ausencia fuera de ese universo.
- **Proveedor no identificado:** no se recupera una identificación jurídica ni
  información suficiente del proveedor; no equivale a cero procedimientos.
- **Información insuficiente:** nombre sin identificación, campo ausente,
  categoría vacía/incompatible/no interpretable o expediente no incluido en el
  histórico consultado. Esto también se muestra para expedientes sin adjudicación,
  cuya pestaña antes quedaba vacía.
- **Error al consultar:** fuente fallida, esquema de procedimiento incompatible
  o error de consulta. Se registra el fallo y no se muestra un estado de éxito
  vacío. Un fallo del proveedor no oculta el grupo independiente de categoría.

Archivos: [drill_through.py](drill_through.py),
[related_procedures_view.py](related_procedures_view.py),
[procedure_detail.py](procedure_detail.py), [streamlit_app.py](streamlit_app.py),
[test_related_procedures.py](test_related_procedures.py) y este README.
La API anterior `find_related_procedures` se conserva para consumidores existentes;
las nuevas vistas utilizan el resultado estructurado.

Pruebas nuevas: proveedor por identificación (incluidos formatos diferentes y
ceros iniciales), no coincidencia por nombre/tipo/alerta, categoría, alcance de
filtros, múltiples proveedores y líneas duplicadas, todos los estados, fallos,
razones por fila, descarga completa y presentación con los snapshots reales.
No se alteran los datos de producción ni las reglas de anomalías.

Resultado: **31/31 pruebas de regresión**, incluidas las **17 nuevas**;
17/17 repetidas después de colocar la razón inmediatamente después del número
de procedimiento. Incluye navegación de expedientes, histórico y contexto
analítico. Los cinco archivos Python modificados compilan y los archivos
nuevos no tienen diagnósticos Pylance. En navegador se comprobó Enter/Espacio,
foco visible de 2.4 px, los dos grupos y ausencia de excepciones/desbordamiento
del diálogo a 1440 × 1000, 768 × 1024 y 390 × 844; las tablas mantienen su
desplazamiento nativo. También se verificó el estado de información insuficiente
para un expediente sin adjudicación. No es una certificación integral de accesibilidad.

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_related_procedures streamlit_app.test_supplier_relationships.ConsumerTests streamlit_app.test_provider_history.AwardHistoryTests.test_related_procedure_query_has_no_ten_result_cap
```

Validación manual:

1. Seleccionar San José, años 2024 y 2025; abrir un expediente del proveedor
   `3101047695` desde su historial y activar **Procedimientos relacionados**.
2. Comprobar la identificación compartida y la razón de cada resultado.
   El nombre de otra empresa, su tipo o sus alertas no establecen la coincidencia.
3. Comparar grupos: proveedor usa los filtros globales; categoría informa
   explícitamente que consulta todo el histórico institucional.
4. Revisar un expediente sin identificación: mostrar proveedor no identificado
   o información insuficiente, nunca la conclusión de cero procedimientos.
5. Revisar categoría ausente y expediente sin adjudicación: mostrar el estado
   explicativo correspondiente. Un grupo sin información no elimina el otro.
6. Descargar ambos grupos y comprobar razones y total disponible frente a la
   vista previa. Volver al listado: conservar proveedor, institución y años.
7. Repetir con teclado y distintos tamaños: la pestaña y sus grupos deben ser
   localizables; las tablas amplias usan el desplazamiento nativo.

#### Cronología verificable y ventana de recepción

Se reutiliza **Línea de tiempo** dentro del expediente, sin nuevas rutas ni
cambios de filtros. [procedure_timeline.py](procedure_timeline.py) valida las
fechas y su precisión; [procedure_detail.py](procedure_detail.py) integra las
filas del procedimiento y presenta la cronología y la ventana.

Mapeo verificado en los Parquet actuales:

| Hito | Tabla y campo real |
|---|---|
| Publicación | `detalle_pliego.fecha publicación`; respaldo `estados_concurso.fecha publicación`, luego `enriched.fecha_publicacion` |
| Invitación | `detalle_pliego.fecha invitación` |
| Inicio de recepción | `detalle_pliego.fecha inicio recepción` |
| Cierre de recepción | `detalle_pliego.fecha cierre recepción` |
| Apertura | `detalle_pliego.fecha apertura`; respaldo `estados_concurso.fecha apertura` |
| Comunicación de adjudicación | `adjudicaciones.fecha comunicación` |
| Adjudicación en firme | `adjudicaciones.fecha adj firme`; respaldo `enriched.fecha_adj` |
| Límite de recursos | `adjudicaciones.fecha maxima recursos`; `permite recursos = No` justifica «No aplica» si no existe fecha |
| Notificación de contrato | `contratos.fecha notificación`, identificada por `nro contrato` y `secuencia` |
| Primera/última presentación registrada | Extremos de `ofertas.fecha presenta oferta`; no sustituyen la recepción oficial |
| Recomendación, fecha del acto de adjudicación, firma de contrato, inicio/fin de ejecución | Las fuentes cargadas no publican campos para estas fechas |
| Órdenes de pedido | `ordenes_pedido` identifica órdenes, pero no publica fechas |

Relación real por procedimiento: `detalle_pliego`, `estados_concurso` y
`ordenes_pedido` usan `número procedimiento`; `adjudicaciones` y `ofertas`
usan `número de procedimiento`; `contratos` usa `nro procedimiento`.
Se conservan las relaciones/versiones reparadas por
[supplier_relationships.py](supplier_relationships.py).

**Causas corregidas:** el formateador descartaba horas; se prefería una fecha
enriquecida a medianoche sobre la fecha original de firmeza; la notificación se
convertía a texto sin hora y se volvía a interpretar. Además, la ventana leía
un agregado en lugar de sus extremos y ese agregado medía publicación → cierre.
La reconstrucción de contratos también perdía los atributos de disponibilidad
de la fuente; ahora los conserva.

- Fechas válidas ordenadas, con hora, estado y tabla/campo de origen.
  Los hitos sin fecha verificable se muestran en un grupo separado.
- Formato existente `AAAA-MM-DD`, hora local de Costa Rica (UTC−06:00).
  Se aceptan fechas ISO y día/mes/año; offsets explícitos se convierten a esa zona.
  No se muestra una medianoche inventada cuando la fuente solo aporta un día.
- La ventana usa **inicio → cierre de recepción**, conserva horas/minutos/segundos
  publicados y admite una duración real cero. Si falta un extremo, hay una fecha
  inválida/conflictiva o el cierre precede al inicio, no calcula una duración.
  Con fechas sin hora muestra únicamente la diferencia entre fechas publicadas,
  aclarando que la duración horaria no es verificable. Precisión de minutos se
  presenta como aproximada, nunca como segundos exactos.
- Los intervalos entre hitos conectan solo marcas publicadas; no estiman etapas
  desconocidas ni acreditan cumplimiento de plazos legales. Una fecha prevista
  no se presenta como un evento ya realizado.
- «Pendiente de actualización» depende del estado abierto publicado o del
  estado de recepción inferido por la lógica existente. No se deduce de cualquier
  nulo. «No aplica» requiere una indicación explícita; un contrato ausente no
  demuestra que jamás haya existido.
- Archivos no cargados, errores de lectura y errores de fecha se distinguen.
  Los errores se registran con el logging existente; los valores técnicos no
  aparecen en la interfaz. Fechas fuera de secuencia se advierten, no se corrigen.
- Notificaciones repetidas por líneas no duplican hitos; versiones distintas
  mantienen su notificación. Fechas incompatibles sin una versión confiable
  no se combinan arbitrariamente para producir una ventana.

**Compatibilidad analítica:** `ventana_ofertas_dias` conserva su cálculo
histórico publicación → cierre, sus umbrales, códigos y etiquetas internas de
anomalía. Solo sus títulos/ayudas visibles pasan a **Plazo publicación–cierre**.
No se cambia el universo analítico ni se reutiliza ese agregado como ventana
de recepción. [glossary_terms.py](glossary_terms.py) explica ambos conceptos.
No se alteran Parquet, fuentes de producción ni reglas de detección.

Ejemplo real: San José, `2020LN-000001-0015499999`.
Publicación `2020-01-13 13:52:00`, inicio `2020-01-13 14:00:00`,
cierre `2020-02-21 09:00:00`: ventana **38 días, 19 horas**.
Antes se ocultaban las horas y se leía el agregado publicación–cierre.
El caso de regresión con un agregado `NaN` y extremos válidos ahora muestra
**18 días, 2 horas**, sin usar ese agregado ni inventar fechas ausentes.

Archivos: [procedure_timeline.py](procedure_timeline.py),
[procedure_detail.py](procedure_detail.py), [streamlit_app.py](streamlit_app.py),
[supplier_relationships.py](supplier_relationships.py),
[duration_review.py](duration_review.py), [anomaly_rules.py](anomaly_rules.py)
(solo textos visibles; reglas y etiquetas internas conservadas),
[glossary_terms.py](glossary_terms.py),
[test_procedure_timeline.py](test_procedure_timeline.py),
[test_procedure_detail.py](test_procedure_detail.py),
[test_duration_review.py](test_duration_review.py) y este README.

Pruebas: 17 casos nuevos de fuente completa, fechas ausentes/inválidas/fuera
de orden, procedimiento abierto, errores de recuperación, no aplicabilidad,
ceros, zonas horarias, precisión, duplicados/versiones y un expediente real.
Incluye un fallo real del lector Parquet simulado únicamente dentro de AppTest:
el aviso y el expediente muestran el error, sin calcular una ventana ficticia.
Se ejecutan junto con las regresiones existentes de expediente, duración
y equivalencia de anomalías:

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_procedure_timeline streamlit_app.test_procedure_detail streamlit_app.test_duration_review streamlit_app.test_anomaly_explanations
```

Resultado: **66 casos distintos verificados**, contando las suites principales,
las reejecuciones dirigidas y cuatro pruebas de contexto analítico. La prueba de
fallo de lectura verifica que realmente se consulta el Parquet de San José;
no reutiliza accidentalmente la institución de otros fixtures. Las reglas y
etiquetas internas de anomalía conservan su equivalencia con el algoritmo anterior.
Se comprobó sintaxis de los diez archivos Python modificados y ausencia de
diagnósticos Pylance en el modelo, la integración y sus pruebas.
En navegador: Enter/Espacio, foco visible de 2.4 px, ventana real y grupo de
fechas ausentes visibles; sin excepciones ni desbordamiento a 1440 × 1000,
768 × 1024 y 390 × 844. No se observaron tokens técnicos en la cronología.

Validación manual:

1. Seleccionar San José y abrir el expediente `2020LN-000001-0015499999`
   mediante búsqueda o enlace directo.
2. Activar **Línea de tiempo** con Enter/Espacio o mouse; comparar inicio,
   cierre y ventana con el ejemplo y con **Resumen**.
3. Revisar invitación, apertura, comunicación, firmeza y notificaciones:
   fechas ordenadas, horas conservadas y fuente identificada.
4. Revisar **Hitos sin fecha verificable**: recomendación, fecha del acto,
   firma y ejecución no reciben fechas de otros eventos ni de la vigencia.
5. Abrir un procedimiento **En evaluación** o **Recepción de ofertas** sin
   fechas posteriores: mostrar pendientes sin sustituirlas por la fecha actual.
6. Volver a los resultados: conservar institución, años y contexto.
   Repetir en escritorio, tableta y móvil, sin desbordamiento horizontal y
   con foco visible. Esto no es una certificación integral de accesibilidad.

### Supplier identity (naturaleza jurídica)

[provider_profile.py](provider_profile.py) centralizes how suppliers are described. The
only source field is SICOP's `tipo proveedor` in `data/*_proveedores.parquet` (a registry
shared by every municipality, merged by cédula); other fields used are `tamaño proveedor`,
`provincia`, `canton`, `distrito` and the awardees in `data/*_adjudicatarios.parquet`.

| SICOP value | Shown as |
|---|---|
| Nacional Físico | Persona física nacional |
| Nacional Jurídico | Persona jurídica nacional |
| Extranjero Físico | Persona física extranjera |
| Extranjero Jurídico | Persona jurídica extranjera |
| DIMEX | Persona extranjera con documento migratorio (DIMEX) |
| missing / not in the registry | No identificado |

The original SICOP value stays as secondary information in the supplier profile. Values
not in the table are shown as published (never guessed). The company form (S.A., S.R.L.)
is not in the data and is never inferred from the name or the cédula.

Where it appears: Gasto › Proveedores (new filters "Naturaleza jurídica" and "Buscar
proveedor", the "Naturaleza jurídica" and "Cantón" columns, and the "Ficha del proveedor"
with source, update date, related municipalities and sanction status), Top proveedores,
and the supplier table of the procedure detail. There is no sanctions source loaded, so
the profile says "Sin información" and no supplier is ever marked as sanctioned.
Tests: `python -m unittest streamlit_app.test_provider_profile`.

### Plazos de los procesos (duración)

[duration_review.py](duration_review.py) reads the duration rules the dashboard already had
(`anomaly_rules.duration_signals`) and shows them per process. It defines no thresholds.

- **Duration:** `plazo_proceso_dias = fecha_adj − fecha_publicacion` (days from the publication of
  the procedure to its firm award), calculated in `prepare_data`; it is not changed.
- **Labels:** *Plazo prolongado* (`plazo_global_largo`, `plazo_tipo_largo`), *Plazo breve*
  (`plazo_tipo_corto`), *Otra señal de plazo* (`adjudicacion_rapida`, `ventana_casi_total`),
  *Dentro del rango* (evaluated, no rule triggered), *Sin referencia suficiente* (no rule
  triggered and the type has no spread of its own), *No evaluado* (duration missing, 0 days or
  fewer than 10 processes with a positive duration). Atypical = prolongado + breve + otra señal,
  which equals the existing "Anomalías de plazo detectadas".
- **Where:** Resumen card "Procesos con plazo atípico" (opens the list already filtered, keeping
  the municipality and filters), ⏱️ Duración de Procesos (counters, filter "solo plazo atípico",
  class filter, order by duration, dates used, reference, criterion and access to the
  expediente), the "Anomalías de plazos" table, and the procedure detail ("Plazo del proceso").
- Limits are statistical rules of the platform; no legal basis is documented, and the "3 days or
  less with a high amount" rule remains pending functional validation.
- Tests: `python -m unittest streamlit_app.test_duration_review`.

### Consultas analíticas y datos ausentes

El asistente analítico puede consultar una categoría con dato válido aunque otra
categoría tenga un monto ausente. Los rankings excluyen valores ausentes con una
advertencia explícita de cobertura; las tendencias conservan el período ausente
como estado desconocido, sin convertirlo en cero.

### Reportar un problema con este dato

La revisión del código de la aplicación, servicios auxiliares y documentación
no encontró una API receptora, sistema de tickets o canal de feedback.
El logging existente es diagnóstico local, **no un sistema de envío de reportes**.
No se incorporan telemetría, bases de datos, credenciales ni servicios externos.

[data_reporting.py](data_reporting.py) ofrece una acción expandible compartida,
controles nativos de teclado y formulario validado. Está integrada en:
- [procedure_detail.py](procedure_detail.py): expediente y campos del registro,
  con su año propio separado de los filtros de origen.
- [streamlit_app.py](streamlit_app.py): ficha del proveedor y tabla de adjudicaciones.
- [anomaly_explainer.py](anomaly_explainer.py): explicación de la señal, sin alterar reglas.
- [provider_history.py](provider_history.py): total del historial, incluso vacío
  o con error, y selección de una adjudicación de la página actual.

Se elige tipo de problema, campo y descripción; el valor mostrado y su fuente
se precargan desde la presentación existente. Valor esperado y comentario son
opcionales. “Otro campo” permite describir un campo no incluido en el selector.
Los errores se explican sin borrar los datos introducidos. Se mantienen cero,
los mensajes de disponibilidad y las relaciones existentes.

**Estado actual: No enviado: integración pendiente.**
“Preparar reporte” valida y permite descargar el contrato JSON. La descarga
no envía el reporte ni lo registra en un sistema de seguimiento. “Enviar reporte”
permanece deshabilitado porque no hay receptor. No se muestra confirmación de envío.
El borrador permanece únicamente en la sesión Streamlit; no se escribe en disco
ni se envía a terceros. Un cambio de registro o filtros no reutiliza un borrador
de otro contexto. La descarga corresponde a la versión preparada, no a ediciones
del formulario que todavía no se hayan confirmado.

#### Contrato y conexión pendiente

`Report.to_json()` serializa JSON válido UTF-8:

| Campo | Contenido |
|---|---|
| `schema_version` | `1` |
| `report_id` | UUID generado al preparar; se conserva al reintentar el mismo borrador |
| `created_at` | Fecha/hora UTC con zona, generada automáticamente |
| `idempotency_key` | SHA-256 del contexto y problema; excluye UUID y fecha de creación |
| `context.module` | expediente, proveedor, adjudicacion, anomalia o historial |
| `context.identifiers` | Pares de claves públicas del registro seleccionado |
| `context.institution`, `years`, `period` | Institución y período efectivos |
| `context.filters` | Filtros aplicados; historial abierto añade búsqueda, orden, página y tamaño efectivos |
| `context.source`, `source_cut` | Sistema fuente y consulta/corte local, no una actualización oficial inventada |
| `context.app_version` | Opcional; `null` al no existir una versión de lanzamiento declarada |
| `problem` | categoría, descripción, campo, valor mostrado, fuente del campo, valor esperado y comentario |

Categorías: proveedor incorrecto, adjudicación faltante, fecha incorrecta o
ausente, monto incorrecto, enlace incorrecto, problema de visualización y otro.
La captura automática admite únicamente claves de institución, procedimiento,
proveedor, acto, cartel y contrato. No copia `session_state`, cookies, IP,
datos de contacto, rutas locales, tokens ni excepciones. La identificación
publicada del proveedor se incluye solo cuando identifica el registro reportado.
La vista previa usa etiquetas legibles; los códigos y valores JSON nulos no
se muestran como mensajes de interfaz. No introduzca datos personales innecesarios
en los campos libres.

Integración pendiente:
1. Definir responsable, receptor real, autenticación, retención y tratamiento
   del contenido del reporte; no reutilizar el logging como receptor.
2. Implementar un adaptador `Sender`: recibe `Report`, envía `to_json()` y
   retorna `Receipt(reference, accepted)` **solo tras la confirmación del servidor**.
   Debe traducir errores de su SDK a `DeliveryError`/errores de transporte
   controlados. No registrar el texto del reporte ni respuestas crudas.
3. El receptor debe persistir una clave única `idempotency_key` y devolver
   una referencia pública. Debe resolver reintentos tras pérdida de conexión.
4. Inyectar el adaptador en `render(..., sender=...)` desde las vistas.
   Si se declara una versión de lanzamiento, completar `Context.app_version`.
5. Validar el contrato, acuse y duplicados con ese receptor antes de habilitarlo
   en producción. Los dobles de prueba no son una implementación del servicio.

La interfaz bloquea solicitudes simultáneas y duplicados confirmados en la
misma sesión. Conserva el borrador y la clave tras un error, distingue una
respuesta inválida/negativa del éxito, y confirma únicamente un acuse aceptado
con referencia. La prevención entre sesiones y procesos depende del receptor
pendiente; no se promete entrega exactamente una vez sin él.

Pruebas: [test_data_reporting.py](test_data_reporting.py) cubre contrato,
categorías, validación, cero, privacidad, contexto/período, selección de fila,
cambio de contexto, interfaz sin integración, éxito, error, reintento y duplicados.
Los receptores de prueba se definen exclusivamente dentro de las pruebas.

Validación ejecutada: 19 pruebas nuevas aprobadas, regresión de 78 casos
de formulario/expediente/historial/navegación/procedencia y revalidación final
de 43 casos tras los ajustes de etiquetas y privacidad (las suites se solapan).
Se compilaron los seis Python afectados y no hay errores Pylance en el modelo,
las pruebas o los componentes de detalle/historial.
En navegador real se abrió con teclado el formulario del expediente
`2020CD-000095-0015499999`, se probaron errores obligatorios, cambio de campo,
valor precargado y preparación sin envío. El contexto conservó 2020 como año
del expediente aunque la selección de origen comprendía otros años.
En 1440, 768 y 390 px el diálogo no desbordó horizontalmente, los controles
se conservaron accesibles y no hubo valores técnicos visibles. Tab desde
descripción pasó a valor esperado, omitiendo el campo de solo lectura.

Validación manual:
1. Abra un expediente, proveedor, adjudicación, explicación de anomalía o historial.
2. Expanda “Reportar un problema con este dato” mediante Enter o Espacio.
   En una tabla, seleccione el registro; no copie sus identificadores.
3. Cambie el campo y confirme que el valor mostrado y su fuente se actualizan.
4. Intente preparar sin descripción/tipo: debe mostrar errores y no confirmar envío.
5. Complete los datos y prepare. Revise el contexto y descargue el JSON:
   debe identificar registro, institución, período, filtros y fecha/hora.
6. Cambie de expediente o filtros: no debe descargar un borrador del contexto anterior.
7. Compruebe que “Enviar reporte” sigue deshabilitado y no aparece “Reporte enviado”.
   Éxito y fallo de entrega solo pueden validarse en producción después de la integración.

### Fuentes, actualización y aviso (data provenance)

Every view shows the same block, rendered by [data_provenance.py](data_provenance.py)
(`data_provenance.render("<view>")`): **Fuente y actualización**, the dates of consultation/local cut, the period
covered, a methodology note, quality limitations, differences recorded between sources and
the guiding notice (`NOTICE`, **subject to functional and legal review**).

- **Catalog:** `DATASETS` lists each data set once (label, source, URL, files, period column,
  limitation); `VIEWS` says which sets each view uses. Add a data set there, not in the views.
- **Update dates:** never typed in. [data_manifest.py](data_manifest.py) writes
  `data/data_manifest.json` (file name → time of download) from the fetch scripts
  (`refresh_data.py`, `fetch_sicop_proveedores.py`, `fetch_nexus_cases.py`,
  `fetch_contraloria_reports.py`); files without an entry fall back to their modification time
  and the block says so. CGR budget rows use their own `retrieval_date` (date only).
  `python data_manifest.py` registers any file that has no entry yet (it was used once to start
  the manifest from the file times of the machine that downloaded the data).
- **Period:** min–max of the date column of each table (`fecha adj firme`, `fecha publicación`,
  `fecha notificación`, `fecha presenta oferta`, `fecha_informe`, `fecha_resolucion`) or the CGR
  fiscal years; sets without dates (órdenes de pedido, adjudicatarios, registry) say so.
- **Differences recorded:** `amount_discrepancy` (order-based amount vs published award
  amount), `provider_amount_gap` (supplier subtotals that do not reconcile with the procedure
  total) and `registry_gap` (suppliers missing from the registry). Both sources are listed and
  no figure is chosen as correct.
- Tests: `python -m unittest streamlit_app.test_data_provenance`.

#### Metadatos por dato y métrica

El mismo módulo define `Metadata` y `DataKind`, sin una nueva biblioteca ni
estado global adicional. `Info.metadata` conserva los metadatos de cada
conjunto; `row_metadata` conserva enlaces e identificadores suministrados
por los registros. No incorpora identificadores en plantillas de URL.

| Propiedad | Significado |
|---|---|
| `label`, `source` | Dato/métrica y sistema fuente |
| `kind` | Dato original, dato transformado, métrica calculada o relación inferida por la aplicación |
| `original_ids` | Claves publicadas disponibles, conservando formatos de identificación |
| `official_url`, `record_link` | URL suministrada y distinción registro/portal general |
| `source_updated` | Actualización del sistema fuente, solo si está documentada |
| `retrieved` | Consulta o descarga; CGR usa el `retrieval_date` del registro mostrado |
| `local_updated`, `date_note` | Fecha del archivo/corte local y su significado |
| `fields`, `method` | Campos reales y transformación, relación o cálculo aplicado |
| `period` | Período del resultado; la cobertura completa del corte se muestra por separado |

Una fecha de descarga, preparación del repositorio o modificación de archivo
**no se convierte en actualización de SICOP/CGR**. Si la fecha del sistema
fuente no está disponible, se muestra su estado desconocido. Tampoco se
interpreta un portal de consulta como enlace a un registro individual.
Los enlaces aceptan únicamente HTTP(S), sin credenciales y en dominios
oficiales del catálogo; los inválidos se omiten con diagnóstico sin registrar
la URL cruda. La validación local no certifica disponibilidad futura del sitio.

Fuentes reales:
- SICOP: adjudicaciones, pliegos, estados, adjudicatarios, contratos, órdenes,
  ofertas y registro de proveedores. Los Parquet revisados de San José no
  suministran URL individual de expediente; se ofrece el portal nuevo
  y las claves publicadas para búsqueda manual.
- CGR-SIPP: importes y porcentajes publicados, `source_url`, `source_report`,
  `retrieval_date`, institución/año/cuenta/flujo. Los enlaces presentes son
  páginas de consulta, no enlaces individuales certificados.
- Las vistas legales existentes conservan los enlaces suministrados en
  `url_nexus` y `url_oficial`; el catálogo muestra sus portales generales.

Componentes modificados:
- [data_provenance.py](data_provenance.py): modelo, clasificación, URL,
  fechas, tabla metodológica y sección compacta compartida.
- [procedure_detail.py](procedure_detail.py): metadatos por fuente,
  identificadores originales de la trazabilidad y año propio del expediente.
  La sección común está visible antes de las pestañas; no cambia la consulta.
- [provider_history.py](provider_history.py) y
  [streamlit_app.py](streamlit_app.py): evidencia original de la página desde
  `_source_adjudicatarios`, sin mezclar referencias contractuales en el conteo.
- [provider_profile.py](provider_profile.py): fecha del corte descrita sin
  atribuirla incorrectamente a la modificación de archivo o al sistema fuente.
- [cgr_budget_view.py](cgr_budget_view.py): fuentes por indicadores/cuenta.
  El gasto porcentual superior se identifica como cálculo
  `ejecutado / presupuestado × 100`; saldo, superávit y porcentaje por cuenta
  siguen siendo valores publicados. La variación interanual se identifica
  como cálculo, no como dato original.
- [anomaly_explainer.py](anomaly_explainer.py): clasificación calculada,
  sección expandible y advertencia de señal de revisión, no irregularidad.

Los montos SICOP de referencia, la conversión CRC, la duración, la ventana,
las categorías/etapas y las relaciones contractuales o con el registro
tienen métodos y campos explícitos. El historial usa relaciones publicadas
únicas institución–procedimiento–proveedor; no incluye adjudicaciones
inferidas. Las reglas estadísticas y los datos de origen no se modifican.

Pruebas nuevas: [test_source_metadata.py](test_source_metadata.py), con
metadatos completos/incompletos, cuatro clasificaciones, fechas con distintos
significados, enlaces suministrados/ausentes/inválidos, identificadores
originales, período propio, cobertura frente a filtros aplicados y presentación
Streamlit. Pruebas de etiquetas actualizadas en
[test_data_provenance.py](test_data_provenance.py) y
[test_remaining_ux.py](test_remaining_ux.py).

Evidencia de validación: 14 pruebas nuevas; suite inicial de 62 y regresión
de 84 aprobadas (incluyen casos compartidos, no son 146 pruebas únicas).
Ocho archivos Python compilaron y los módulos modificados no presentan
errores Pylance; se mantienen avisos antiguos de símbolos no utilizados.
En navegador real se abrió por teclado la procedencia del expediente
`2020CD-000095-0015499999`, los indicadores y una cuenta CGR, y el historial
del proveedor `3101047695`. El expediente conservó su período propio y
las cuatro clasificaciones; el historial separó evidencia original y cálculo,
sin etiquetar contratos como adjudicaciones inferidas.
La sección del expediente se verificó en 1440, 768 y 390 px, con tablas
desplazables dentro de su contenedor y sin `NaN`, `null` ni `undefined`
en el texto visible revisado. El portal SICOP nuevo, la consulta CGR-SIPP
y un PDF oficial suministrado por el CSV devolvieron HTTP 200 durante
la comprobación; el PDF se comprobó con HEAD, sin descargar su contenido.

Validación manual:
1. Abra “Fuente y actualización” en presupuesto, contrataciones, anomalías
   y proveedores. Distinga la consulta/corte de la actualización del sistema fuente.
2. Compare el porcentaje de los indicadores CGR (calculado) con el porcentaje
   de una cuenta (publicado). Expanda la cuenta para revisar campos, consulta y URL.
3. Abra un expediente desde filtros de otro año: la procedencia debe mostrar
   su año propio y las claves originales disponibles.
4. En “Ver adjudicaciones”, compruebe la evidencia de la página y el mismo
   total; los contratos no deben contarse como adjudicaciones publicadas.
5. Abra la explicación de una anomalía: conserve el criterio exacto y la
   advertencia. Los metadatos deben clasificarla como cálculo de la plataforma.
6. Use un enlace suministrado y revise si dice registro o portal general.
   Si no hay URL individual SICOP, no debe aparecer una URL construida con el número.

### Accesibilidad (WCAG 2.2 AA)

- **Runtime fixes:** [accessibility.py](accessibility.py) injects one idempotent script that adds what
  Streamlit cannot configure: `main`/`complementary` landmarks, a skip link ("Saltar al contenido
  principal"), heading levels without jumps (`aria-level`), names for the dialog, charts and the empty
  selection column, Spanish names for Streamlit's English labels, hidden icon ligatures
  (`keyboard_arrow_right` is no longer read aloud) and valid popover/combobox ARIA. The list is in
  `FIXES`; the stylesheet in `streamlit_app.py` adds visible focus (3 px, ≥ 3:1), readable captions
  and minimum target sizes.
- **Browser audit:** `python streamlit_app/validate_accessibility.py --axe <axe.min.js> --strict`
  (Playwright + axe-core; needs a running app). It checks every view at 1366, 390 and 320 px (reflow),
  the skip link, icon/English names and the expediente dialog.
- **Unit tests:** `python -m unittest streamlit_app.test_accessibility` (design-token contrast,
  runtime script, table/region markup, widget labels, non-color cues).
- **User journeys:** `python streamlit_app/validate_user_journeys.py --url http://localhost:8501`
  runs the nine regidor journeys (municipality + anomalies, duration, open stages, stage filter +
  expediente, supplier legal nature, anomaly explanation, atypical durations, sources/update date,
  back to the summary) on desktop, tablet and mobile, with keyboard steps and console checks.
- Known limits: charts only get a title-based name (no data description), Streamlit's tag-remove
  buttons in multiselects are < 24 px, and each Plotly chart exposes its toolbar as extra tab stops.

## Data source
[SICOP](https://www.sicop.go.cr) public procurement data.

Firm adjudications for all nine municipalities are refreshed from the current
SICOP production API and merged with the historical dashboard data. The API
supports a maximum one-year request window; older records already in the
parquet datasets are preserved.

Official contest statuses are refreshed from SICOP's public
`electronicContestStatus` API and stored by procedure. The dashboard prioritizes
this source for states such as `Recepción de ofertas`, `Desierta`, and
`Acto Final en Firme`; reception deadlines are used only as a fallback when
SICOP does not publish a status.

The file `data/cgr_budget_execution_2020_2026.csv` contains the official
CGR-SIPP aggregate income and expense budget/execution values for the same nine
municipalities. Monetary columns ending in `_million_crc` preserve the unit
published by SIPP (millions of Costa Rican colones). The corresponding Parquet
file also includes integer CRC columns and income/expense execution
percentages. Fiscal year 2026 is marked `current_year_to_date`; prior years are
marked `completed_year`.

The files `data/cgr_budget_execution_detail_2020_2026.csv` and
`data/cgr_budget_execution_detail_2020_2026.parquet` contain 13,064 detailed
CGR-SIPP account lines for those institutions and years: 3,931 income lines
and 9,133 expense lines. Each record preserves the source account code and
description, hierarchy level, budgeted amount, executed amount, balance and
execution percentage. Income and expense classifier hierarchies are retained
as published instead of flattening or combining account levels. Monetary
values are available both in millions of CRC and as integer CRC amounts.
Fiscal year 2026 remains partial and is marked `current_year_to_date`.
The main sidebar institution and year filters control both the SICOP views and
the CGR budget view; the year selector uses the union of the years available in
both sources.

The raw yearly CGR extracts are retained in `data/cgr_detail_raw` for
auditability. Regenerate and validate the normalized detailed datasets with:

```bash
python fetch_cgr_budget.py
python normalize_cgr_budget_detail.py
```

The GitHub Actions data-refresh workflow runs every Tuesday at 07:00 Costa
Rica time. It uses the public CGR-SIPP interface to replace the current fiscal
year for all nine municipalities, validates aggregate and account-level
reconciliation, and commits only when the published data changed. The workflow
can also be started manually from the GitHub Actions interface.

Unique-provider counts for Pérez Zeledón, Heredia, Belén, Desamparados,
Goicoechea, León Cortés and Moravia come from the awarded supplier published
in each SICOP final-award record. Bid records for Pérez Zeledón, Heredia,
Belén, Desamparados and Moravia cover the Hacienda SICOP datasets published for
2022–2024. Provider-spend concentration is shown as `N/D` when contracts and
purchase-order amounts are unavailable.

```bash
# Refresh the latest 90 days for all municipalities
python refresh_data.py --api-only

# Refresh the maximum one-year API window for all municipalities
python refresh_data.py --full --api-only

# Refresh one municipality only
python refresh_data.py --full --montes-api-only
python refresh_data.py --full --san-jose-api-only

# Initial or repair pull for Goicoechea from 2021 onward
python refresh_data.py --goicoechea-api-only

# Initial or repair pull for León Cortés from 2021 onward
python refresh_data.py --leon-cortes-api-only

# Initial or repair pull for Desamparados from 2021 onward
python refresh_data.py --desamparados-api-only

# Extract Desamparados tender details and bidders available from Hacienda
python fetch_hacienda_datasets.py --cedula 3014042048

# Initial or repair pull for Belén from 2021 onward
python refresh_data.py --belen-api-only

# Extract Belén tender details and bidders available from Hacienda
python fetch_hacienda_datasets.py --cedula 3014042090

# Initial or repair pull for Heredia from 2021 onward
python refresh_data.py --heredia-api-only

# Extract Heredia tender details and bidders available from Hacienda
python fetch_hacienda_datasets.py --cedula 3014042092

# Initial or repair pull for Pérez Zeledón from 2021 onward
python refresh_data.py --perez-zeledon-api-only

# Initial or repair pull for Moravia from 2021 onward
python refresh_data.py --moravia-api-only

# Extract Moravia tender details and bidders available from Hacienda
python fetch_hacienda_datasets.py --cedula 3014042055

# Extract Moravia suppliers and their awarded subtotals from SICOP final acts
python fetch_sicop_proveedores.py --cedula 3014042055 --refresh-amounts --delay 1.0

# Extract Pérez Zeledón tender details and bidders available from Hacienda
python fetch_hacienda_datasets.py --cedula 3014042056

# Extract awarded suppliers from SICOP final-award records
python fetch_sicop_proveedores.py

# Refresh official CGR fiscalization reports for every municipality
python fetch_contraloria_reports.py

# Backfill supplier-level awarded amounts directly from SICOP final-award acts
python fetch_sicop_proveedores.py --cedula 3014042056 --refresh-amounts --delay 1.0
```

The public firm-award API reports amounts by procedure category but does not
include supplier identifiers. Supplier-level amounts are therefore parsed from
each official SICOP final-award act, which publishes the awarded supplier,
currency and subtotal in the same record. Historical amount backfills are
explicit and resumable; use `--max-procedures` to process them in batches.

Contraloría records come from the official CGR `Informes de Fiscalización`
search and its institutional facets. The generated dataset contains report
metadata and direct PDF links, is filtered by the municipality selected in the
dashboard, and does not infer findings, severity, amounts, or recommendations
from report titles.

GitHub Actions refreshes SICOP suppliers and CGR reports every Tuesday at
07:00 Costa Rica time. The `Refresh Dashboard Data` workflow can also be run
manually with `workflow_dispatch`; it commits the CGR CSV only when data change.

### Nexus judicial cases

`fetch_nexus_cases.py` queries the public Nexus PJ search API
(`https://nexuspj.poder-judicial.go.cr/api/search`) for each of the nine
municipalities combined with public-procurement terms (contratación
administrativa/pública, licitación, contratación directa, SICOP). It keeps
judicial resolutions from the Contencioso Administrativo courts, Sala Primera,
Sala Constitucional and Sala Tercera, verifies that the text names the
municipality, and writes `data/nexus_cases.csv`.

Only metadata is stored: case and resolution number, court, date, legal topic,
cited laws from the SINALEVI catalog, SICOP procedure numbers mentioned and the
official Nexus link. Resolution text, party names and personal identifiers are
intentionally not saved. The script waits 1.1 seconds between requests to honor
the site's `Crawl-delay`, and the weekly workflow runs it with
`continue-on-error` so a Nexus outage does not block the rest of the refresh.
Requests use ten-result pages to match the service's fixed pagination stride;
larger requested page sizes overlap and can omit later cases.

```bash
python fetch_nexus_cases.py                    # all municipalities
python fetch_nexus_cases.py --cedula 3014042058  # a single municipality
```

### Latest verified manual refresh: 2026-12-08

The local dashboard datasets were refreshed for all nine municipalities where
the official sources returned complete, validated results. This was a partial
multi-source refresh, not a claim that every dataset is current.

| Source | Verified result |
|---|---|
| SICOP firm awards | All nine municipalities refreshed; 233 additional distinct procedures. |
| SICOP official contest statuses | All nine municipalities refreshed; 302 additional procedure records. |
| SICOP awarded suppliers | Six municipalities refreshed; 164 additional supplier links, with no new empty supplier placeholders. |
| CGR-SIPP budgets and execution | All nine municipalities refreshed for 2026; 63 institution/year aggregates and 13,104 detailed account rows across 2020-2026. |
| Nexus judicial metadata | Six municipalities refreshed with complete, identifier-checked pagination; 744 to 747 retained cases. |
| CGR fiscalization reports | Eight municipality queries returned parseable reports; all 81 existing report records retained. Leon Cortes returned no reports. |
| Hacienda historical publications | Checked the official catalog and resource headers; configured tender/bid resources remain the March 5, 2026 publications covering 2022-2024. No 2025/2026 bid datasets were found in the catalog searches. |
| SINALEVI | Official site availability checked; the six-entry curated catalog and its legal classifications were not modified. |

SICOP award/status requests cover December 8, 2025 through December 8, 2026,
with the existing extractors' end boundary at 00:00 Costa Rica time on
December 8. Historical procedure identifiers were preserved; this was not
a historical backfill. Supplier extraction was limited to awards in that
rolling year.

Supplier updates completed for Desamparados, Perez Zeledon, Belen, Heredia,
Goicoechea, and Leon Cortes. Montes de Oca, Moravia, and San Jose remained
rate-limited with HTTP 429 after cooldown and bounded retries; their supplier
snapshots were not replaced.

Nexus updates completed for Desamparados, Goicoechea, Leon Cortes, Montes de Oca,
Moravia, and Perez Zeledon. San Jose failed partway through pagination, and
Belen/Heredia returned non-JSON responses. Slower retries after cooldown did
not recover these three municipalities. Their previous cases were retained;
no partial San Jose crawl was published. Only judicial metadata was saved,
without resolution text, party names, or personal identifiers.

CGR account totals reconciled within 0.02 million CRC. Both CSV and Parquet
history for 2020-2025, including historical raw extracts, remained unchanged.
The 2026 rows retain the `current_year_to_date` designation.

Current and legacy SICOP export URLs returned an HTML access-error page,
including responses with HTTP 200 rather than usable export data. Contracts,
purchase orders, historical tender/bid snapshots, and supplier-master
snapshots were therefore retained. Current export downloads still require
official files or the portal's email-verification flow; no email requests
were initiated.

Validation covered schemas and types, retained keys, duplicate counts,
supplier-link preservation, judicial metadata privacy, CGR reconciliation,
unchanged withheld snapshots, and checksums after publishing 31 data files.
Retrieval timestamps were updated only for the published outputs. All 48
focused extraction/history/classification/provenance regression tests passed.
Project-local staging and browser temporary/cache paths were used without
changing security settings. A pre-refresh backup and machine-readable
validation/source outcomes are retained under
`../data/backups/refresh-20261208/`. No database refresh, commit, push, or
deployment was performed.

### Previous verified manual refresh: 2026-11-07

The previously rate-limited SICOP municipalities were refreshed using the same
public API downloaders and history-preserving merge functions used for the other
municipalities. Only verified source slices were published.

| Municipality | Unique awarded procedures before / after | Official status records before / after |
|---|---:|---:|
| Montes de Oca | 1,167 / 1,188 | 1,414 / 1,446 |
| Moravia | 1,204 / 1,229 | 1,765 / 1,787 |
| San José | 7,753 / 7,874 | 9,228 / 9,347 |

Historical award files can contain multiple records for one procedure. The
table counts distinct procedure identifiers, matching the dashboard's historical
procedure count, rather than stored award rows.

- SICOP: 167 additional award procedures and 173 additional official status
  records. Award requests cover the API's rolling one-year window; overlapping
  status windows cover November 2021 through November 7, 2026. Existing history
  was retained. Recent supplier extraction added 238 links across the three
  municipalities, without a historical supplier backfill.
- CGR-SIPP: refreshed 2026 budget aggregates and both income/expense account
  reports for all nine municipalities. The combined datasets contain 63
  institution/year rows and 13,086 account rows, compared with 13,064 accounts
  previously. Financial reconciliation passed within source display precision;
  2020–2025 account data and raw extracts remained unchanged.
- Nexus: complete, identifier-checked pagination succeeded for Desamparados,
  Goicoechea, León Cortés, Montes de Oca, Moravia, and Pérez Zeledón. The dataset
  increased from 655 to 744 cases, with no prior case identifiers removed.
  San José's crawl failed before completion; Belén and Heredia also returned
  HTTP 404/non-JSON responses. Slower retries after cooldown did not recover
  those three institutions, whose previous case snapshots were retained.
- Legacy contract/order servlet exports still return HTTP 404. The current
  SICOP homepage's **Datos abiertos / Reportes de SICOP** card leads to the new
  **Módulo descarga datos** interface at
  `/app/module/pcont/public/ce-open-data`. Its contract/order CSV requests use
  an email-notification step rather than the old immediate ZIP response.
  These datasets remain pending until official export files or download links
  are supplied; existing snapshots were not replaced.
- Hacienda historical extracts, CGR audit metadata, and the curated SINALEVI
  catalog were outside this retry and remained unchanged.

Validation checked schema and type preservation, retained keys, duplicate
counts, supplier identifier completeness, budget reconciliation, judicial
metadata privacy, and unchanged withheld snapshots. A local Python write
restriction was handled by serializing the existing extractors' results in
memory and saving checksummed, validated outputs through PowerShell in staging;
no application calculations or security settings were changed.

### Previous verified manual refresh: 2026-11-06

Only validated source updates were published; this was not a complete refresh
of every source.

- SICOP: 114 additional award procedures and 168 additional official status
  records across Desamparados, Goicoechea, León Cortés, Pérez Zeledón, Belén,
  and Heredia. Supplier datasets gained 232 links across those municipalities
  and San José.
- Montes de Oca, Moravia, and San José award/status refreshes remained blocked
  by HTTP 429 after cooldown. Existing snapshots were retained.
- CGR audit metadata increased from 76 to 81 reports. The SIPP budget endpoint
  returned HTTP 503; existing budget aggregates, account detail, and raw
  extracts were retained and reconciliation-validated.
- The complete Nexus refresh encountered HTTP 404/non-JSON responses.
  The existing 655-case snapshot was retained rather than publishing an
  incomplete extraction. The pagination fix is covered by regression tests.
- Legacy SICOP contract/order exports failed with HTTP 404/500 responses.
  Hacienda's latest available tender/bid publications still cover 2022–2024
  and were last modified on March 5, 2026. Existing historical data were retained.
- The six-entry SINALEVI catalog remains curated, without an automatic refresher;
  no legal definitions were changed.

## Documentación
- [Guía de Go-Live del Dashboard (Español)](GUIA_GO_LIVE_DASHBOARD_ES.md)
