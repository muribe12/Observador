# Guía de Go-Live del Dashboard SICOP (Español)

## 1. Objetivo
Esta guía describe el proceso para publicar y operar en producción el Observatorio de Transparencia, Ética Pública y Fiscalización Democrática del Gasto Público, asegurando estabilidad, trazabilidad y consistencia funcional.

## 2. Alcance
Aplica al despliegue del dashboard en Streamlit Cloud para las instituciones configuradas en el repositorio:
- Ministerio de Educacion Publica (2100042002)
- Municipalidad de San José (3014042058)
- Municipalidad de Montes de Oca (3014042053)

## 3. Arquitectura funcional (resumen)
- Aplicación principal: streamlit_app.py
- Módulos de apoyo:
  - legal_benchmarks.py
  - timeline_analysis.py
  - interpretation_guidance.py
  - export_reporting.py
  - drill_through.py
- Configuración visual: .streamlit/config.toml
- Datos de entrada: carpeta data (archivos parquet y tablas auxiliares)

## 4. Requisitos previos de go-live
- Repositorio en rama principal actualizado.
- Últimos cambios confirmados y subidos a remoto.
- Dependencias definidas en requirements.txt.
- Validación de sintaxis local sin errores.
- Verificación de integridad de datos (parquet disponibles para todas las instituciones configuradas).
- Confirmación funcional de pestañas y subtareas críticas.

## 5. Checklist técnico antes de publicar
1. Ejecutar validación de sintaxis de la app.
2. Confirmar que no hay errores en los módulos nuevos o editados.
3. Revisar que el modo visual (light mode) sea consistente con el estilo aprobado.
4. Confirmar localización en español:
   - Formato de montos en millones cuando aplica.
   - Meses y fechas en español.
   - Etiquetas funcionales (por ejemplo Cartera en lugar de Backlog).
5. Verificar flujo de filtros:
   - Institución
   - Año
   - Tipo de procedimiento
   - Categoría
6. Validar exportaciones:
   - CSV de tablas
   - Reporte TXT de auditoría
7. Validar búsqueda de procedimiento (drill-through).

## 6. Checklist funcional por pestaña
- Resumen Ejecutivo:
  - KPIs visibles y coherentes con filtros.
  - Mensaje legal mostrado correctamente.
  - Timestamp de actualización en español.
- Gasto:
  - Subpestañas activas y con datos.
  - Sección Adjudicado sin Contrato ubicada en Gasto.
  - Gráficos y tablas sin errores.
- Marco Legal y Contexto:
  - Benchmarks cargan correctamente.
  - Riesgos legales y descripciones visibles.
  - Tasa de anomalías sin errores de columnas.
- Duración de Procesos:
  - SLA y métricas de ciclo renderizan correctamente.
  - Concentración de proveedores sin errores de agrupación.
- Adjudicaciones abiertas por etapa:
  - Solo etapas realmente abiertas/en proceso.
  - Sin mezcla de procedimientos cerrados.
- Correlaciones Legales:
  - Gráficos y notas contextuales correctas.
- Glosario:
  - Búsqueda y navegación funcional.

## 7. Despliegue en Streamlit Cloud
1. Subir cambios a la rama principal del repositorio.
2. Esperar el ciclo automático de build/deploy en Streamlit Cloud.
3. Revisar la URL pública del dashboard y confirmar carga completa.
4. Si aparece error de despliegue, revisar logs en Manage app.

## 8. Pruebas de humo post-despliegue
Realizar al menos estas validaciones rápidas:
- La app abre sin traceback.
- Se puede cambiar de institución sin romper visualizaciones.
- Todas las pestañas principales cargan.
- Se puede descargar al menos un CSV.
- Drill-through retorna resultado para un procedimiento válido.
- No aparecen errores KeyError en consola de app.

## 9. Operación y monitoreo
- Frecuencia recomendada de verificación: diaria (días hábiles).
- Indicadores de salud operativa:
  - Tiempo de carga inicial
  - Errores en logs de Streamlit Cloud
  - Disponibilidad de archivos parquet
  - Consistencia de montos y conteos

## 10. Plan de rollback
Si un despliegue falla o degrada el servicio:
1. Identificar el último commit estable en la rama principal.
2. Revertir el commit problemático.
3. Subir la reversión a remoto.
4. Confirmar redeploy automático.
5. Validar pruebas de humo nuevamente.

## 11. Manejo de incidentes
Severidad alta (app caída o error en todas las pestañas):
- Prioridad inmediata.
- Mitigar con rollback si no hay solución en pocos minutos.

Severidad media (falla parcial de una pestaña):
- Corregir en rama de trabajo.
- Validar localmente.
- Publicar hotfix con mensaje de commit claro.

Severidad baja (texto, formato, etiquetas):
- Agrupar en lote de mejoras.
- Publicar en la siguiente ventana de mantenimiento.

## 12. Control de cambios y trazabilidad
- Convención sugerida de commits:
  - feat: nueva funcionalidad
  - fix: corrección de error
  - refactor: reorganización sin cambio funcional mayor
  - docs: actualización documental
- Cada cambio productivo debe incluir:
  - Qué se cambió
  - Por qué se cambió
  - Riesgo esperado
  - Resultado de validación

## 13. Criterios de salida a producción (Go/No-Go)
Go:
- Sin errores en validación sintáctica.
- Sin traceback en carga inicial.
- Pruebas de humo completas.
- Aprobación funcional del equipo.

No-Go:
- Error crítico en pestañas clave.
- Inconsistencia de datos base.
- Fallo de despliegue no resuelto.

## 14. Notas finales
Esta guía debe mantenerse actualizada cada vez que se agreguen nuevas pestañas, cambios de estructura de datos o nuevas reglas de visualización. La documentación es parte del control de calidad previo al lanzamiento.
