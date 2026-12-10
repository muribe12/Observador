# Conteo e historial de adjudicaciones por proveedor

## Alcance y causa comprobada

Corrección de la aplicación activa de Streamlit que consume los archivos Parquet
institucionales. No modifica las bases PostgreSQL de los paneles heredados, los
archivos fuente, las reglas de anomalías ni la extracción histórica pendiente.

La investigación se hizo antes de modificar el código:

1. `n_adjudicaciones` y `n_procedimientos` contaban procedimientos distintos por
   proveedor. El detalle mostraba un **resumen por categoría**, no los registros
   que justificaban el indicador. Una fila de ese resumen no era una adjudicación.
2. El selector ofrecía únicamente `prov_agg.head(50)`. Los proveedores restantes
   podían aparecer en la tabla completa, pero no seleccionarse en el detalle.
3. Las relaciones de respaldo obtenidas de contratos se mezclaban con los
   adjudicatarios publicados. Un contratista relacionado no prueba por sí solo
   que sea el adjudicatario del resultado publicado.
4. El selector global de años descartaba los años SICOP anteriores a 2021,
   aunque San José tiene adjudicaciones de 2020.
5. La consulta de procedimientos relacionados devolvía como máximo diez filas,
   además del recorte de presentación. Ahora devuelve el universo relacionado;
   la interfaz identifica explícitamente su vista previa y permite descargarlo.

No se encontró una descarga limitada a la primera página en el cliente actual
de `refresh_data.py`: recorre las páginas y comprueba número de página, última
página, `totalElements` y cantidad recibida. No se alteró ese cliente.
El límite opcional `max_procedures` del descargador de proveedores no es la
consulta utilizada para este historial.

## Regla funcional y limitación de la fuente

**Una adjudicación única contabilizada es una relación publicada identificable
institución–procedimiento–cédula del proveedor adjudicado.**

Clave técnica: `["institucion_id", "número de procedimiento", "cédula proveedor"]`.

- Dos líneas, monedas o versiones de contrato del mismo par procedimiento y
  proveedor no aumentan el total.
- Dos proveedores adjudicados en un procedimiento conservan dos relaciones.
- Un proveedor adjudicado en varios procedimientos conserva todos ellos.
- No se exige contrato, orden de pedido ni etapa `Completo`.
- No se identifica al proveedor por coincidencia de nombre.
- La cédula usa la normalización existente de `supplier_relationships.py`:
  espacios/guiones, mayúsculas y conservación de ceros iniciales.
- Las relaciones solo contractuales y las no identificables no se contabilizan
  como adjudicaciones publicadas. Su cantidad se explica en la interfaz; no se
  eliminan de la evidencia de relaciones ni de los expedientes.
- No se inventan registros para completar períodos sin información.

**No equivale a certificar un conteo de actos jurídicos históricos.**
`adjudicaciones` contiene `no acto`, pero `adjudicatarios` no aporta una clave
foránea que atribuya cada proveedor a cada acto. La preparación existente
selecciona la última adjudicación analítica en firme por procedimiento.
`Acto SICOP` y `Fecha adjudicación` son referencias de esa versión analítica,
no una supuesta identidad histórica adicional. Reconstruir todos los actos por
proveedor requiere una fuente que publique esa vinculación.

## Flujo y consulta corregidos

```text
Portal actual → Parquet de la institución seleccionada
  adjudicaciones + adjudicatarios + contratos + proveedores
    → supplier_relationships.integrate_tables
      → enriched_all: contexto analítico de cada procedimiento
      → relaciones canónicas: cédula, procedencia y trazabilidad
        → provider_history.build_awards
          → filtro compartido de año/tipo/categoría/datos ausentes
          → filtro de naturaleza jurídica y búsqueda por proveedor
            → mismo conjunto de claves publicado e identificado
              ├─ tabla de proveedores / ficha / resumen por categoría
              └─ selección por cédula → total / páginas / CSV completo
```

Consulta DataFrame de producción, resumida con los nombres reales:

```python
history_universe = provider_history.build_awards(
    tables["adjudicatarios"], enriched_all, cedula,
)
history_scope = _apply_filters(history_universe).merge(
    op_ofer.groupby(
        ["número de procedimiento", "cédula proveedor"], as_index=False, dropna=False,
    ).agg(monto_crc=("monto_crc", sum_available)),
    on=["número de procedimiento", "cédula proveedor"],
    how="inner", validate="one_to_one",
)
op_ofer = op_ofer.merge(
    history_scope[["número de procedimiento", "cédula proveedor"]],
    on=["número de procedimiento", "cédula proveedor"],
    how="inner", validate="many_to_one",
)
selected_history = provider_history.for_provider(history_scope, selected_id)
total = len(selected_history)
page = provider_history.paginate(selected_history, number=1, size=25)
```

`op_ofer` ya recibió los filtros de naturaleza jurídica y búsqueda. La
semirrelación evita que el indicador y el historial utilicen universos distintos.
`build_awards` acepta solo procedencias `adjudicatarios...`, valida el contexto
muchos-a-uno y elimina duplicados por la clave definida.
Los errores de esquema, contexto contradictorio y paginación inválida se registran
mediante el `logging` existente y producen errores explícitos.

### Filtros y paginación

- Varios años se combinan con OR; año, institución y las demás dimensiones se
  combinan con AND.
- Período: año de la fecha de adjudicación en firme de la versión analítica.
- Sin años seleccionados: todos los años disponibles; ya no hay piso artificial
  de 2021.
- Se conserva la opción global de incluir datos sin fecha o dimensión. No se
  presentan como fechas conocidas del período: se muestra cuántos registros sin
  fecha se incluyeron explícitamente.
- El historial muestra institución, período, etapas incluidas, filtros activos,
  total, rango actual, cantidad en página y total disponible.
- Páginas de 10, 25, 50 o 100 registros; orden estable por fecha, procedimiento y
  cédula. La paginación se aplica **después** de calcular el total.
- Cambiar institución, proveedor, filtros o tamaño vuelve a la primera página.
  La selección de un expediente queda aislada por alcance y página.
- El CSV contiene todo el resultado filtrado, no solo la página visible.
- El selector ofrece todos los proveedores conocidos en los archivos de la
  institución, no solo los primeros cincuenta ni los que tienen adjudicaciones
  dentro del período. Un proveedor conocido sin resultados muestra cero
  adjudicaciones; un importe desconocido no se sustituye por cero.
- Los gráficos de clasificación conservan sus vistas previas Top N, rotuladas
  como tales. No limitan el historial, su indicador ni su exportación.

## Ejemplo real antes y después

Instantánea local validada: Municipalidad de San José (`3014042058`),
proveedor `3101047695`, años 2024 y 2025, sin otras restricciones.

| Evidencia | Antes | Después |
|---|---:|---:|
| Indicador por proveedor | 253 relaciones, mezclando respaldos contractuales | 177 adjudicaciones publicadas únicas |
| Detalle | 7 filas agregadas por categoría | 177 registros identificables, paginados |
| Respaldo contractual sin adjudicatario publicado identificado | Incluido sin distinción en el conteo | 76 relaciones excluidas y explicadas |
| Selector | Primeros 50 proveedores | Todos los conocidos en la institución |
| Año 2020 de SICOP | No elegible por el piso fijo | Elegible cuando existe en la fuente |

Las 177 relaciones se verificaron contra `adjudicatarios` y la fecha firme de
`adjudicaciones`, independientemente del contador visual. No se suman las siete
categorías como si fueran siete adjudicaciones. Los totales son reproducibles
para esta instantánea y pueden cambiar cuando se actualice la fuente.

Contraste independiente adicional sobre los archivos fuente, con los mismos
años e institución:

| Cédula | 2024 | 2025 | Total único |
|---|---:|---:|---:|
| 3101047695 | 150 | 27 | 177 |
| 3101005744 | 98 | 13 | 111 |
| 3101381775 | 41 | 8 | 49 |
| 3102004255 | 28 | 5 | 33 |

## Archivos de esta corrección

- [provider_history.py](provider_history.py): consulta, filtros compartidos,
  selección exacta, paginación y presentación/exportación.
- [streamlit_app.py](streamlit_app.py): integración con agregados y selección,
  años disponibles y vista previa relacionada con filtros y descarga completa.
- [provider_profile.py](provider_profile.py): nombre y valor del indicador de
  adjudicaciones únicas.
- [drill_through.py](drill_through.py): consulta relacionada sin límite interno
  de diez procedimientos.
- [test_provider_history.py](test_provider_history.py): consulta y paginación,
  pruebas de interfaz y comparación con los Parquet reales.
- [test_provider_profile.py](test_provider_profile.py): contrato del indicador y
  regresiones del perfil.
- [test_missing_values_app.py](test_missing_values_app.py): escaneo de interfaz
  sin confundir el acrónimo legítimo `NAT` de un proveedor con el nulo de fecha
  `NaT`; se conserva el nombre publicado y la detección de valores técnicos.
- [README.md](README.md) y este documento.

## Acceso interactivo y conservación del contexto

Junto al indicador de la ficha se ofrece el botón nativo **Ver adjudicaciones**.
No se simula un botón con una tarjeta o un `div`. Al activarlo aparece el
historial, sin navegar a otra institución ni reconstruir un conjunto de datos
distinto del que produjo el total.

La tabla incluye procedimiento, descripción, institución compradora, proveedor,
cédula, fecha firme, monto adjudicado, moneda, estado y tipo de procedimiento,
además de cartel, acto y categoría. La descripción procede de `enriched_all`.
El monto es exactamente `op_ofer.monto_crc`, el subtotal reconciliado utilizado
por la analítica del proveedor. Se identifica explícitamente como **CRC**:
no se inventa una moneda original ni se atribuye el total de un procedimiento
con varios proveedores a cada uno. Si falta el importe se muestra su ausencia.

Los controles **Buscar dentro de las adjudicaciones**, **Ordenar adjudicaciones
por** y **Dirección del orden** actúan antes de paginar. La búsqueda es literal y
sin distinción de mayúsculas; no interpreta expresiones regulares. El total del
indicador permanece visible y se distingue del número de coincidencias de la
búsqueda. El CSV completo conserva todo el universo del indicador, no solo las
coincidencias de la búsqueda local ni la página actual.

Cada procedimiento de la página está disponible tanto mediante selección de
fila como mediante un selector etiquetado y el botón **Ver detalle del
procedimiento**. El expediente se abre en el diálogo existente. Tanto
**Volver a los resultados** como **Volver a la vista** cierran el detalle y
conservan proveedor, institución, años, filtros, página, tamaño, búsqueda y orden.
No se realiza una nueva selección de proveedor al volver.

Los controles son widgets nativos de Streamlit: botones, campo de búsqueda,
selectores, radios y paginador, con etiquetas visibles y foco marcado por el
estilo accesible existente. El diálogo mantiene la navegación modal de teclado.
**Lectura accesible de esta página** ofrece una tabla HTML con encabezados y
título, sin depender del lienzo de la tabla interactiva. El selector y el botón
permiten abrir cualquier fila sin utilizar el ratón.

Hay indicadores nativos de carga para la consulta y la presentación. La
ausencia de adjudicaciones y una búsqueda sin coincidencias tienen mensajes
distintos. Los errores esperados de esquema/consulta/ordenamiento se registran
y presentan un mensaje con acción de reintento; una consulta fallida nunca se
transforma en un conteo cero.

### Pasos específicos de interacción

1. Seleccionar San José, 2024 y 2025 y buscar `3101047695`.
2. Llegar con Tab a **Ver adjudicaciones** y pulsar Enter o Espacio. Comprobar
   los 177 registros del ejemplo y los campos indicados arriba.
3. Buscar `202`, ordenar por **Procedimiento**, elegir **Ascendente**, tamaño 10
   y página 2. Seleccionar un procedimiento con el teclado y abrir su detalle.
4. Usar **Volver a los resultados**. Verificar los mismos filtros, búsqueda,
   orden, página y filas. Repetir con otro registro y **Volver a la vista**.
5. Expandir **Lectura accesible de esta página**. Con lector de pantalla revisar
   el título y los encabezados de la tabla. Abrir registros usando el selector
   y el botón, sin interactuar con el lienzo.
6. Buscar un texto inexistente: debe mantenerse el total del proveedor y
   anunciarse que no hay coincidencias. Limpiar la búsqueda para recuperar la
   lista; el paginador vuelve a la primera página.

Archivos de esta ampliación:
[provider_history.py](provider_history.py),
[streamlit_app.py](streamlit_app.py),
[test_provider_history.py](test_provider_history.py),
[README.md](README.md) y este documento.

### Evidencia de interacción

- **10/10 pruebas AppTest de historial aprobadas**, incluyendo recorrido de todas
  las páginas, opciones para abrir cada procedimiento, CSV completo, errores y
  ambos botones de regreso.
- Navegador real: **Ver adjudicaciones** expuesto como `BUTTON`, `tabIndex=0`,
  foco visible y activación mediante Enter.
- Navegador real: tabla de lectura accesible identificada por su `caption`,
  con trece encabezados de columna y 25 filas de datos en la página comprobada.
  Los valores de origen se escapan como texto HTML y los encabezados tienen
  `scope="col"`.
- Apertura mediante Espacio y regreso mediante Enter: se conservaron página 2 y
  búsqueda `202`. El foco regresó al botón **Ver detalle del procedimiento**.
- AppTest comprueba además proveedor, institución, años, filtros, tamaño,
  ordenamiento y las mismas filas al cerrar el expediente.
- Regresión final de consulta, tabla accesible, perfiles, valores ausentes y
  accesibilidad existente: **60/60 aprobadas**.
- Revalidación final de activación y ambos regresos, incluyendo todos los filtros
  principales y locales: **2/2 aprobadas**.
- En conjunto se verificaron **69 casos distintos**; las reejecuciones de
  activación y navegación están incluidas en ese total, no se suman dos veces.
- Compilación sin errores y Pylance sin diagnósticos en el módulo del historial.
  La validación no hizo solicitudes HTTP externas ni alteró los Parquet.

Para repetir la batería de esta ampliación desde la raíz:

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_provider_history streamlit_app.test_provider_profile streamlit_app.test_missing_values_app streamlit_app.test_accessibility
```

La comprobación de accesibilidad usa teclado y semántica del navegador; no es
una certificación WCAG ni sustituye una revisión manual adicional con NVDA/JAWS.

## Pruebas y validación manual

La batería cubre cero/una/varias adjudicaciones, varios años seleccionados,
duplicados por líneas, varios proveedores en un procedimiento, formatos de
cédula, instituciones, ausencia de contrato, respaldo contractual excluido,
estados y datos sin fecha, errores explícitos y recorrido completo de páginas.
Las pruebas AppTest comparan la tabla, el indicador, cada página y el CSV con los
archivos reales; también prueban cambios de período/institución/tamaño, proveedor
con cero resultados y selección más allá del antiguo puesto cincuenta.
No se usan datos simulados en producción.

### Resultado de validación anterior del conteo

- **122 pruebas distintas verificadas** entre la regresión amplia y las
  reejecuciones dirigidas.
- Corrida amplia: 104 casos; 103 aprobados y un falso positivo del escáner,
  que confundía el acrónimo `NAT` de un nombre real con `NaT`.
  Se corrigió la prueba, no el nombre ni los datos del proveedor.
- Reejecución del escáner completo, normalización y consulta/paginación:
  **39/39 aprobadas**. Incluye la prueba de institución reforzada y la nueva
  regresión del nombre legítimo.
- Las cinco pruebas de interfaz del nuevo historial aprobaron: comparación de
  todas las páginas y CSV contra la fuente, cambios de año, institución y tamaño,
  proveedor sin resultados y selección fuera de los primeros cincuenta.
- Compilación de los módulos modificados sin errores. Pylance sin errores en
  los módulos de producción revisados; solo anotaciones de elementos sin uso.
- Las ejecuciones bloquearon las solicitudes HTTP: ninguna validación dependió
  de una consulta externa ni introdujo registros de prueba en producción.
- El escaneo de las ocho vistas principales aprobó sin valores técnicos visibles.
  Los nulos analíticos permanecen como ausencias y usan el mensaje nativo de las
  tablas, sin convertirse artificialmente en cero.

Desde la raíz del proyecto:

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_provider_history streamlit_app.test_provider_profile streamlit_app.test_supplier_relationships streamlit_app.test_missing_values_app streamlit_app.test_procurement_status streamlit_app.test_procedure_detail streamlit_app.test_high_priority_ux
```

Validación manual:

1. Abrir **Gasto > Proveedores**, seleccionar San José y los años **2024 y 2025**.
   Limpiar filtros de tipo, categoría y naturaleza jurídica.
2. Buscar la cédula **3101047695**. Comprobar **177** en tabla, ficha e historial
   para la instantánea descrita.
3. Con 25 filas por página, recorrer las ocho páginas: 25 en cada una de las
   primeras siete y 2 en la última. El total debe seguir siendo 177.
4. Descargar el historial completo: 177 filas de datos, sin repetir la misma
   institución–procedimiento–cédula, independientemente de la página visible.
5. Abrir un procedimiento desde el historial y regresar; confirmar que se
   conserva el proveedor y que los identificadores corresponden.
6. Cambiar a solo 2025: verificar la primera página, **27** resultados del
   proveedor del ejemplo y que todas las fechas conocidas correspondan a ese
   año. Repetir con varios años y las otras cédulas de la tabla de contraste.
7. Quitar la búsqueda, seleccionar un proveedor fuera de los primeros cincuenta
   y comprobar que su detalle está disponible.
8. Seleccionar 2020 y un proveedor conocido sin adjudicaciones en ese año:
   verificar total cero y explicación, no un registro inventado.
9. Cambiar de institución o tamaño de página: confirmar reinicio de página,
   alcance institucional correcto y coherencia de total/lista/CSV.
10. En el expediente, revisar la vista previa de procedimientos relacionados:
    muestra cantidad visible y total con los filtros actuales; su descarga no
    está recortada a diez filas.
