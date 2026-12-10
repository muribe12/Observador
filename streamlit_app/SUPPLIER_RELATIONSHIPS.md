# Relación de procedimientos, adjudicaciones, contratos y proveedores

## Alcance y fuentes reales

La aplicación activa es [streamlit_app.py](streamlit_app.py). Lee los archivos
`data/{cédula_institución}_{tabla}.parquet`; no consulta PostgreSQL para estas entidades.
La institución delimita los archivos antes de relacionarlos.

```mermaid
flowchart TD
    P[Portal SICOP actual: exportaciones CSV o ZIP] --> E[sicop_portal_exports.py]
    E --> I[import_sicop_exports.py]
    A[API pública SICOP: instCartelNo / cartelNo] --> R[refresh_data.py]
    I --> D[Archivos Parquet por institución]
    R --> D
    D --> L[load_tables: datos de la institución]
    D --> G[provider_profile.load_registry: registros de las nueve municipalidades]
    L --> B[supplier_relationships.integrate_tables]
    G --> B
    B --> V[Adjudicatarios: una relación por procedimiento y cédula]
    B --> T[Evidencia: identificadores originales y motivos]
    V --> F[prepare_data: una fila analítica por procedimiento]
    B --> O[link_orders: una fila por línea de orden]
    F --> U[Adjudicaciones / anomalías / expedientes / relacionados]
    V --> Q[Resultados y ficha de proveedores]
    T --> U
```

[refresh_data.py](refresh_data.py) transforma `instCartelNo` en
`número de procedimiento`, `cartelNo` en `no sicop` y `crcAmt` en
`monto adjudicado api`. Ese resumen **no contiene por sí solo la identidad del adjudicatario**.
[import_sicop_exports.py](import_sicop_exports.py) importa los reportes verificados:
`Det Proveedores Adj.csv`, `Ofertas.csv`, `Detalle de pliegos de condiciones.csv`
y las órdenes. No se usó el portal ni se descargaron nuevos datos para esta corrección.

### Claves observadas en los archivos

| Entidad / archivo | Identificadores disponibles | Grano y uso |
|---|---|---|
| `adjudicaciones` | `número de procedimiento`, `no sicop`, `no acto` | Acto/resumen de adjudicación; no aporta una cédula de proveedor en el esquema observado. |
| `detalle_pliego` | `número procedimiento`, `número sicop`, `cédula institución` | Pliego del procedimiento. |
| `estados_concurso` | `número procedimiento`, `número sicop` | Estado del concurso; aporta correspondencias de cartel. |
| `adjudicatarios` | `número de procedimiento`, `no sicop`, `cédula proveedor` | Relación publicada/disponible entre procedimiento y adjudicatario; puede haber varios proveedores. |
| `contratos` | `nro procedimiento`, `nro sicop`, `nro contrato`, `identificador`, `secuencia`, `cédula proveedor` | Contrato y versiones; un número de contrato puede cambiar de contraparte entre secuencias. |
| `contratos` (referencias adicionales) | `ident contrato padre`, `contrato modificado`, `tipo modificacion` | Contexto de modificaciones; no se presume que prueben identidad de adjudicatario. Se conservan en las tablas originales. |
| `ordenes_pedido` | `número procedimiento`, `no contrato`, `identificador`, `secuencia`, `no orden`, `no orden pedido`, `linea orden pedido` | Línea de orden, no procedimiento ni proveedor. |
| `proveedores` | `cédula proveedor`; atributos `nombre proveedor`, `tipo proveedor`, `tamaño proveedor`, ubicación | Registro de referencia; el nombre no es una clave de relación. |
| `ofertas` | `número de procedimiento`, `no sicop`, `identificador`, `cédula proveedor`, `id consorcio` | Participación/oferta. Presentar oferta no prueba adjudicación. |
| Anomalías | `número de procedimiento`, campos analíticos y `cedulas_prov` | Señales sobre procedimientos enriquecidos; no se cambiaron sus reglas de detección. |

No se inventó un `nro_adjudicacion` para los Parquet: ese campo no está en el
esquema activo observado. `no acto` conserva la referencia al acto, pero no sustituye
la relación procedimiento-proveedor de `adjudicatarios`.

### Rama heredada, distinta de la aplicación activa

[src/main.py](../src/main.py) encadena extracción, transformación y carga:
[src/transform.py](../src/transform.py) produce CSV y
[src/load.py](../src/load.py) carga PostgreSQL. Su modelo declarado en
[01_create_schema.sql](../sql/01_create_schema.sql) usa `nro_sicop`,
`nro_adjudicacion`, `nro_contrato` y `cedula_proveedor`, con `fact_procurement`.
No son nombres intercambiables con los encabezados de los Parquet.

[dashboard.py](../dashboard.py) y [dashboard_adjudicaciones.py](../dashboard_adjudicaciones.py)
son entradas PostgreSQL separadas. Sus uniones antiguas y la elección de una primera
fila en `build_fact_table` no alimentan la aplicación activa. Esta corrección no
ejecuta migraciones, no cambia esos contratos SQL ni certifica esas interfaces sin
una instancia de PostgreSQL. No debe interpretarse la validación del panel Parquet
como validación de esa rama.

## Causas raíz demostradas

1. `prepare_data` elegía primero los proveedores de contratos y solo recurría a
   adjudicatarios si el texto completo estaba vacío. Un contrato antiguo o modificado
   podía ocultar la identidad publicada o un segundo adjudicatario.
2. Nombres y cédulas se agregaban y completaban por separado: no constituían pares
   de identidad consistentes.
3. La unión de órdenes por `no contrato = nro contrato`, sin procedimiento ni
   versión, multiplicaba líneas. En San José: **5.137 líneas resultaban en 8.455**.
   Hay **9.204 números de contrato en 10.198 filas**, y tres números con distintas
   contrapartes según la secuencia.
4. `find_related_procedures` buscaba fragmentos de nombres con una expresión
   regular. Podía confundir homónimos, separar cambios de nombre o relacionar
   registros sin identidad.
5. Las claves solo se recortaban; no había una normalización compartida. Los
   registros duplicados del catálogo podían multiplicar resultados o dejar sin
   nombre una cédula cuya primera aparición estaba vacía.
6. La selección de la ficha se hacía por nombre, no por identidad estable.

En los archivos de San José hay **78 procedimientos cuyos conjuntos de
adjudicatarios incluyen cédulas que no están en sus contratos**. Esto no demuestra
que los datos contractuales sean falsos: demuestra que no deben sustituir
automáticamente a los adjudicatarios.

## Lógica corregida

Implementación central: [supplier_relationships.py](supplier_relationships.py).

1. Se copian los datos, sin modificar los Parquet. Las claves de procedimiento,
   cartel, contrato e identificador se recortan y convierten a mayúsculas.
   Para la cédula se eliminan espacios y guiones, incluidos guiones Unicode.
   Se conservan ceros iniciales; no se rellenan identificaciones truncadas ni se
   equiparan longitudes diferentes. Se rechazan identificaciones vacías, técnicas,
   solo ceros o incompletas (menos de nueve caracteres). Se admiten identificadores
   alfanuméricos de hasta veinte caracteres sin deducir nacionalidad o naturaleza jurídica.
2. El cartel solo recupera un procedimiento faltante cuando su correspondencia
   es única en los archivos institucionales. Si procedimiento y cartel explícitos
   se contradicen, se rechaza la relación y se registra el motivo.
3. Los identificadores de `adjudicatarios` tienen prioridad. Los contratos son un
   respaldo únicamente si no existe un adjudicatario identificable para ese
   procedimiento; el origen contractual queda visible. Una oferta nunca se
   convierte en adjudicación.
4. Se genera una relación por `(número de procedimiento, cédula proveedor)`.
   Los duplicados no duplican proveedores ni subtotales. Si hay varios subtotales
   diferentes sin una clave que permita repartirlos, el importe permanece
   desconocido; no se suman versiones como si fueran líneas.
5. El catálogo único por cédula aporta nombres y atributos faltantes. Se respeta el
   nombre disponible en cada relación; no se certifica que sea el nombre histórico
   del acto, porque los archivos pueden contener enriquecimientos previos.
   Para agrupar resultados de un mismo proveedor se usa una etiqueta de referencia
   consistente por cédula, conservando el nombre de la relación y la evidencia.
6. Las órdenes se buscan por procedimiento y contrato, restringiendo por
   `identificador` cuando está disponible y por `secuencia` cuando hay coincidencia.
   Sin secuencia coincidente, solo se admite una contraparte inequívoca en las
   versiones candidatas. Si hay conflicto o falta el contrato, se conserva la línea,
   su importe y el motivo, sin atribuirlos a una empresa por suposición.
7. El análisis usa el acto más reciente por fecha y número de acto, una fila por
   procedimiento. Los actos originales permanecen en la tabla fuente y la evidencia.
8. Los relacionados comparan conjuntos de cédulas exactas, no nombres ni regex.
   La ficha de proveedor también se selecciona por cédula.
9. Si falta una relación fiable o un nombre recuperable, se muestra
   **«No fue posible relacionar el proveedor»**. Una identificación desconocida
   no recibe el total del procedimiento por considerarse erróneamente un proveedor único.

### Trazabilidad y registros técnicos

`_supplier_trace` conserva tabla fuente, procedimiento y cartel originales,
`no acto`, contrato, identificador, secuencia, cédula original y normalizada,
nombre disponible y razón técnica. El expediente la muestra en
**Fuentes y datos → Trazabilidad de la relación del proveedor**.

El logger registra motivo y cantidad, sin nombres ni identificaciones. Distingue,
entre otros, `conflicting_procedure_tender`, `ambiguous_tender`,
`missing_or_incomplete_supplier_id`, `contract_not_found`,
`conflicting_contract_identifier` y `ambiguous_contract_supplier`.
Las cachés incorporan versiones de archivos de origen, catálogo y código de relación.

## Ejemplos reales antes y después

Se omiten nombres y cédulas individuales aquí; los identificadores completos
permanecen disponibles en la trazabilidad local del expediente.

| Registro | Antes | Después |
|---|---|---|
| `2025LD-000003-0015499999` | Se prefería una contraparte contractual distinta del adjudicatario. | Se muestra el adjudicatario de `adjudicatarios`; el expediente identifica su fuente. |
| `2024XE-000003-0015499999` | Se mezclaban dos contrapartes de versiones contractuales. | Un adjudicatario según la relación publicada; las versiones no añaden otro adjudicatario. |
| `2024LE-000009-0015499999` | Dos contrapartes contractuales alimentaban el texto del proveedor. | Un adjudicatario; los contratos mantienen su contexto separado. |
| Órdenes de San José | 5.137 líneas se expandían a 8.455 al unir contratos. | Permanecen 5.137 líneas: 5.128 con relación contractual y nueve sin contrato cargado correspondiente. |
| Expediente sin proveedor recuperable | Campo vacío o asociación incompleta, diferente entre vistas. | Mensaje explícito, identificadores disponibles y razón técnica; no se crea un proveedor. |

## Pruebas y validación

[test_supplier_relationships.py](test_supplier_relationships.py) prueba:
un adjudicatario, varios adjudicatarios, un proveedor con varias adjudicaciones,
ausencia de contrato, identidad no recuperable, formatos diferentes, duplicados,
subtotales contradictorios, varios actos, versiones contractuales, claves nulas,
carteles ambiguos y claves contradictorias. Comprueba también el acuerdo entre
la preparación real, la tarjeta de anomalía, el expediente, la búsqueda y los relacionados.

[test_missing_values_app.py](test_missing_values_app.py) verifica ocho vistas reales
y abre el expediente `2025LD-000003-0015499999` para comprobar que presenta
las cédulas adjudicadas y no las contrapartes contractuales diferentes.
Las regresiones existentes cubren la ficha de proveedor, filtros y navegación.

Resultados de esta intervención:

- 22 pruebas nuevas de relaciones aprobadas, incluida la comprobación automatizada
  de los nueve conjuntos municipales.
- Batería ampliada de 147 casos: 146 aprobados y un error de cierre en la prueba
  nueva de interfaz. Se corrigió el botón usado por la prueba y se repitió la clase:
  sus dos casos aprobaron, incluida la comprobación del proveedor del expediente.
- Compilación correcta de los once módulos Python modificados.
- Sin errores Pylance en el modelo, integración principal, expediente y perfil.
  Las comprobaciones de interfaz se ejecutaron sin acceso a la red.

Desde la raíz, sin anteponer la carpeta de la aplicación a `PYTHONPATH`:

```powershell
.\.venv-1\Scripts\python.exe -m unittest streamlit_app.test_supplier_relationships streamlit_app.test_missing_values_app streamlit_app.test_procedure_detail streamlit_app.test_provider_profile
```

La comprobación de los nueve conjuntos locales valida igualdad de conjuntos de
adjudicatarios, unicidad de procedimientos y relaciones, igualdad de cantidad de
líneas y conservación de importes antes y después de relacionar órdenes.
Esto valida la integración de los archivos disponibles, no completa registros
ausentes en SICOP ni certifica su veracidad jurídica.

### Validación manual

1. Seleccionar San José y abrir `2025LD-000003-0015499999` en el buscador de expedientes.
2. Comparar proveedor y cédula de **Resumen** con la relación `adjudicatarios`
   en **Fuentes y datos → Trazabilidad de la relación del proveedor**.
3. Abrir **Gasto → Anomalías → ¿Por qué se marcó?** y su expediente:
   proveedor, identificación y origen deben coincidir.
4. Abrir **Relacionados**: los procedimientos deben compartir una cédula,
   aunque sus nombres difieran. Un nombre parecido no es suficiente.
5. En **Gasto → Proveedores**, buscar una cédula con y sin guiones.
   Comprobar la misma ficha y que el selector distinga homónimos por cédula.
6. Revisar una adjudicación con varios proveedores, otra sin contrato y otra
   sin proveedor recuperable. La ausencia de contrato no debe borrar al adjudicatario.
7. Revisar `2024XE-000003-0015499999`: las versiones contractuales no deben
   multiplicar adjudicatarios ni líneas de órdenes.
8. Revisar el historial/consulta de adjudicaciones y abrir su expediente.
   Los actos originales siguen disponibles en la evidencia; los totales analíticos
   no se multiplican por actos o versiones.

## Archivos de esta corrección

- [supplier_relationships.py](supplier_relationships.py): claves, catálogo,
  relación canónica, evidencia, actos y órdenes.
- [streamlit_app.py](streamlit_app.py): integración, cachés, agregación y selección por identidad.
- [provider_profile.py](provider_profile.py): catálogo, búsqueda, atributos y relaciones municipales.
- [procedure_detail.py](procedure_detail.py): mismo modelo y evidencia del expediente.
- [drill_through.py](drill_through.py): procedimientos relacionados por cédula.
- [anomaly_explainer.py](anomaly_explainer.py): proveedor, identificación y origen en la tarjeta.
- [display_values.py](display_values.py): mensaje específico de relación no recuperable.
- [test_supplier_relationships.py](test_supplier_relationships.py): regresiones nuevas.
- [test_missing_values_app.py](test_missing_values_app.py): integración real y preparación.
- [test_display_values.py](test_display_values.py),
  [test_provider_profile.py](test_provider_profile.py): expectativas y cédulas sintéticas completas.
- [README.md](README.md) y este documento.
