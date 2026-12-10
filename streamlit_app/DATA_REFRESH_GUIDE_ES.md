# Scheduled Data Refresh System

El Observador utiliza un sistema automático de actualización de datos desde múltiples fuentes públicas. Este documento describe cómo funciona, cómo monitorarlo y cómo resolver problemas.

## Visión General

**Frecuencia:** Dos actualizaciones diarias
- 02:00 AM CST (UTC-6)
- 02:00 PM CST (UTC-6)

**Fuentes actuales:**
1. **SICOP** - Adjudicaciones, licitaciones, ofertas y proveedores
2. **CGR (SIPP)** - Presupuesto y ejecución fiscal
3. **Hacienda** - Detalles de pliegos y ofertas
4. **Poder Judicial (Nexus PJ)** - Casos judicales
5. **Contraloría** - Informes de auditoría

**Despliegue:** Streamlit Cloud se redeploya automáticamente cuando hay cambios en los datos.

---

## Workflow de GitHub Actions

**Archivo:** `.github/workflows/refresh-data.yml`

### Pasos del flujo de trabajo

1. **Setup** - Checkout del repositorio y instalación de dependencias
   - Python 3.14
   - Librerías: pandas, requests, beautifulsoup4, playwright, openpyxl, lxml
   - Chromium para Playwright (web automation)

2. **Refresh SICOP**
   - Script: `fetch_sicop_proveedores.py`
   - Extrae adjudicatarios desde las páginas públicas de SICOP
   - Reintentos automáticos (hasta 3 intentos con espera de 90 segundos)
   - Timeout: 45 minutos

3. **Refresh CGR**
   - Scripts: `fetch_cgr_budget.py` + `normalize_cgr_budget_detail.py`
   - Accede a SIPP (Sistema Integrado de Presupuesto Público)
   - Usa Playwright para web automation (manejo de AJAX y sesiones)
   - Timeout: 40 minutos total

4. **Refresh Hacienda**
   - Script: `fetch_hacienda_datasets.py`
   - Descarga XLSX con detalles de pliegos y ofertas
   - Se ejecuta para cada una de las 9 instituciones
   - Timeout: 45 minutos

5. **Refresh Nexus PJ**
   - Script: `fetch_nexus_cases.py`
   - Extrae casos judiciales desde Poder Judicial
   - Timeout: 20 minutos

6. **Refresh Contraloría**
   - Script: `fetch_contraloria_reports.py`
   - Busca informes de auditoría
   - Timeout: 15 minutos

7. **Importar exportaciones verificadas (si hay)**
   - Script: `import_sicop_exports.py`
   - Solo si hay exportaciones manuales disponibles
   - Non-blocking: continúa aunque falle

8. **Validación**
   - Script: `validate_refresh.py`
   - Verifica que los archivos fueron actualizados en las últimas 2 horas
   - Genera reporte de estado

9. **Commit y Push**
   - Solo se hace push si hay cambios en el directorio `data/`
   - Mensaje de commit detallado con todas las fuentes
   - Genera automáticamente un redeploy en Streamlit Cloud

---

## Monitoreo

### Ver estado actual

```bash
# Status con colores y detalles
python monitor_refresh.py

# Solo el timestamp de última actualización
python monitor_refresh.py --latest

# Formato JSON (para scripts)
python monitor_refresh.py --json

# Ver el archivo de manifiesto (con timestamps exactos)
python monitor_refresh.py --manifest

# Monitorear cambios cada 5 minutos en terminal
watch -n 300 'python monitor_refresh.py'
```

### Ver histórico de refreshes

```bash
# En GitHub Actions
# https://github.com/muribe12/sicop-adjudicaciones-dashboard/actions/workflows/refresh-data.yml

# Últimos commits de refresh
git log --grep="chore: refresh" --oneline -20

# Ver qué cambió en el último refresh
git show --stat
```

### Validar disponibilidad de datos

```bash
# Verificar todas las fuentes
python validate_refresh.py

# Verificar solo San José
python validate_refresh.py --institution 3014042058

# Verificar actualizaciones del último día
python validate_refresh.py --hours-ago 24
```

---

## Resolución de problemas

### "El dashboard no se actualiza"

1. **Verificar que el refresh se ejecutó:**
   ```bash
   python monitor_refresh.py
   ```

2. **Revisar los logs del workflow:**
   - GitHub Actions: https://github.com/muribe12/sicop-adjudicaciones-dashboard/actions/workflows/refresh-data.yml
   - Buscar el último run y revisar los pasos fallidos

3. **Revisar el último commit:**
   ```bash
   git log --oneline -1
   ```

4. **Si hay commits de refresh pero sin cambios de datos:**
   - Las fuentes no tuvieron actualizaciones nuevas
   - Esto es normal cuando los datos no cambian

### "Una fuente no se actualiza"

Cada fuente tiene un manejo independiente con `continue-on-error: true`. Esto significa:
- Si SICOP falla, CGR seguirá actualizándose
- El workflow reporta como "exitoso" aunque haya errores parciales

**Para investigar:**

```bash
# 1. Ver el log completo del workflow
# En GitHub Actions, expandir el paso correspondiente

# 2. Ejecutar manualmente el script
python fetch_sicop_proveedores.py --delay 1.0  # Ejemplo para SICOP

# 3. Revisar si la fuente está disponible (web)
# SICOP: https://www.sicop.go.cr/moduloOferta/search/EP_SEJ_COQ623.jsp
# CGR: https://cgrweb.cgr.go.cr/apex/f?p=150220:2:::::
# Hacienda: https://datos.go.cr
# Nexus: https://nexuspj.poder-judicial.go.cr
# Contraloría: https://cgrbuscador.cgr.go.cr
```

### "El refresh es muy lento"

Timeouts configurados:
- Total del workflow: 90 minutos
- SICOP: 45 minutos
- CGR: 30 minutos  
- Hacienda: 45 minutos
- Otros: 15-20 minutos cada uno

**Si alguno se agota:**
- El workflow reporta error parcial (pero continúa)
- Vuelve a intentar en la siguiente ejecución (2 horas después)
- Para urgencias, ejecutar manualmente desde GitHub Actions

### "Error: `ModuleNotFoundError` al importar"

Los scripts importan módulos locales. Para ejecutar manualmente desde fuera del directorio:

```bash
cd C:\Users\melaniauribe\Favorites\Municipalidad\ de\ San\ Jose\streamlit_app
python fetch_sicop_proveedores.py
```

---

## Ejecutar manualmente

### Desde GitHub Actions (sin clonar)

1. Ir a: https://github.com/muribe12/sicop-adjudicaciones-dashboard/actions/workflows/refresh-data.yml
2. Click en "Run workflow"
3. Seleccionar rama `main`
4. Click en "Run workflow"

### Localmente

```bash
# Situarse en el directorio del proyecto
cd streamlit_app

# Crear/activar virtual environment
.venv-1\Scripts\activate

# Instalar dependencias (si no están)
pip install -r requirements.txt
python -m playwright install

# Ejecutar uno a uno (opcional)
python fetch_sicop_proveedores.py --delay 1.0
python fetch_cgr_budget.py
python normalize_cgr_budget_detail.py

# O ejecutar una simulación del workflow:
# (Crear un archivo refresh_local.sh o ejecutar en PowerShell)
```

---

## Configuración

### Cambiar horarios de refresh

Editar `.github/workflows/refresh-data.yml` en la sección `schedule`:

```yaml
on:
  schedule:
    - cron: "0 8 * * *"      # Cambiar aquí para diferente hora
    - cron: "0 20 * * *"
```

[Sintaxis cron explicada](https://crontab.guru/)

Ejemplos:
- `"0 8 * * *"` = 08:00 UTC = 02:00 CST (cada día)
- `"0 2 * * *"` = 02:00 UTC = 20:00 CST anterior
- `"0 */6 * * *"` = Cada 6 horas

### Agregar una nueva fuente

1. Crear script de descarga: `fetch_nueva_fuente.py`
2. Agregar paso en `.github/workflows/refresh-data.yml`:
   ```yaml
   - name: "X. Refresh Nueva Fuente"
     run: python fetch_nueva_fuente.py
     continue-on-error: true
     timeout-minutes: 20
   ```
3. Registrar en `data_provenance.py` para que aparezca en la UI
4. Validar que se integra con `validate_refresh.py`

### Ajustar reintentos y delays

```bash
# En fetch_sicop_proveedores.py, modificar:
REQUEST_DELAY = 5  # Segundos entre requests
RETRY_DELAY = 20   # Segundos entre reintentos

# En fetch_cgr_budget.py:
NAVIGATION_TIMEOUT_MS = 60_000  # Timeout de Playwright

# En fetch_hacienda_datasets.py, agregar sleep():
time.sleep(10)  # Entre descargas de instituciones
```

---

## Archivos de datos

**Ubicación:** `data/` directorio en la raíz del repositorio

**Tipos de archivo:**
- `.parquet` - Datos principales (eficientes para analytics)
- `.csv` - Datos secundarios (Nexus, Contraloría)
- `.json` - Detalles raw de CGR
- `data_manifest.json` - Timestamps y métodos de cada fuente

**Espacio aproximado:**
- SICOP: ~200-500 MB (depende de cantidad de adjudicaciones)
- CGR: ~50-100 MB
- Hacienda: ~10-50 MB
- Nexus: ~5-20 MB
- Contraloría: ~1-5 MB

---

## Integración con el dashboard

Cuando hay cambios:
1. GitHub Actions hace push a `main`
2. Streamlit Cloud detecta el cambio
3. Redeploy automático (1-5 minutos)
4. Dashboard en vivo se actualiza

**Dashboard público:**
https://sicop-adjudicaciones-dashboard-v6gzykauvfgijxeucff2yd.streamlit.app

**Para forzar un redeploy sin cambios en datos:**
- Editar algo en `streamlit_app.py` y hacer push
- O usar GitHub Actions para triggear manualmente

---

## Histórico y lineage

Los datos se acumulan (es un append-only log de adjudicaciones). No se borran registros antiguos para preservar:
- Histórico de cambios de estado
- Anomalías pasadas
- Reclasificaciones y correcciones

**Límites de historia:**
- SICOP: Últimos 5 años (ajustable en `refresh_data.py`)
- CGR: 2020-2026
- Hacienda: Según disponibilidad en datos.go.cr
- Nexus: Según búsqueda automatizada

**Cambios frecuentes:**
- Montos adjudicados (a veces se aclaraban)
- Estados de licitaciones (se cierran, se adjudican)
- Categorías de productos (se reclasificaban)

Estos cambios se detectan automáticamente en el merge de parquet.

---

## Alertas y notificaciones

**Estado actual:** Logs en GitHub Actions solamente

**Para mejorar:**
- [ ] Email de errores
- [ ] Slack notification
- [ ] Check in dashboard de última actualización
- [ ] Alert si datos > 48 horas sin actualizar

Contactar al mantenedor para activar notificaciones.

---

## Preguntas frecuentes

**P: ¿Qué pasa si falla una fuente?**
A: Las demás continúan. El workflow reporta con color amarillo (warning) pero no detiene el flujo.

**P: ¿Se pierden los datos antiguos?**
A: No. Los datos se acumulan (merge) en lugar de reemplazarse.

**P: ¿Cuánto tarda el refresh completo?**
A: 30-60 minutos normalmente. Hasta 90 minutos si hay retries.

**P: ¿Se puede ejecutar más de 2 veces al día?**
A: Sí, editar la sección `schedule` en el workflow YAML.

**P: ¿Se puede ejecutar solo una fuente?**
A: Desde GitHub Actions: No. Localmente: Sí, ejecutar el script específico.

**P: ¿Los datos son públicos?**
A: Sí, todas las fuentes son datos públicos. No hay credenciales sensibles.

---

**Última actualización:** 2026-12-08  
**Versión del workflow:** 2.0  
**Mantenedor:** Equipo de El Observador
