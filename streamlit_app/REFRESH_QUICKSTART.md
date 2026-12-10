# El Observador - Sistema de Refresh de Datos

**Estado:** ✅ Configurado y listo para producción

## Resumen rápido

**Qué:** Sistema automático que actualiza diariamente todos los datos públicos de fiscalización.

**Cuándo:** Dos veces al día
- 02:00 AM CST (08:00 UTC)
- 02:00 PM CST (20:00 UTC)

**De dónde:**
1. **SICOP** - Adjudicaciones, licitaciones, ofertas
2. **CGR** - Presupuesto y ejecución fiscal
3. **Hacienda** - Detalles de pliegos y ofertas
4. **Poder Judicial** - Casos judicales (Nexus)
5. **Contraloría** - Informes de auditoría

**Dónde está configurado:**
- Workflow: `.github/workflows/refresh-data.yml`
- Ejecución: GitHub Actions (automático)
- Despliegue: Streamlit Cloud (automático si hay cambios)

## Monitoreo (comandos rápidos)

```bash
# Ver estado actual de los datos
python monitor_refresh.py

# Ver solo el timestamp de última actualización
python monitor_refresh.py --latest

# Validar que todos los datos están frescos
python validate_refresh.py

# Ver el histórico de refreshes en GitHub
# https://github.com/muribe12/sicop-adjudicaciones-dashboard/actions/workflows/refresh-data.yml
```

## Mantenimiento

### Ver logs del último refresh
1. GitHub → Actions → Workflows → "Refresh Dashboard Data"
2. Click en el run más reciente
3. Expandir los pasos para ver detalles

### Ejecutar refresh manualmente
1. GitHub → Actions → Workflows → "Refresh Dashboard Data"
2. Click en "Run workflow"
3. Click en "Run workflow" (button)

### Ejecutar localmente (testing)
```bash
cd streamlit_app

# Ver qué se ejecutaría sin hacerlo
python run_refresh_local.py --dry-run

# Ejecutar todas las fuentes
python run_refresh_local.py

# Ejecutar solo SICOP
python run_refresh_local.py --source SICOP
```

## Cambiar horario

Editar `.github/workflows/refresh-data.yml` línea 7-8:
```yaml
- cron: "0 8 * * *"      # Cambiar aquí (formato: "minuto hora * * *")
- cron: "0 20 * * *"     # Ver crontab.guru para ejemplos
```

Guardar → Push → Listo (toma efecto inmediatamente)

## Agregar/eliminar una fuente

Editar `.github/workflows/refresh-data.yml` en la sección `steps:`, agregar:
```yaml
- name: "X. Refresh Nueva Fuente"
  run: |
    echo "Doing something..."
    python fetch_nueva_fuente.py
  continue-on-error: true
  timeout-minutes: 15
```

Luego registrar en `data_provenance.py` si se debe mostrar en la UI.

## Troubleshooting

| Problema | Solución |
|----------|----------|
| Dashboard no se actualiza | Verificar GitHub Actions: https://github.com/muribe12/sicop-adjudicaciones-dashboard/actions/workflows/refresh-data.yml |
| Una fuente no funciona | La otra 4 continúan; revisar el log del workflow para detalles |
| Demasiado lento | Es normal, puede tardar hasta 90 minutos. Tiene reintentos automáticos. |
| Error de módulo | Ejecutar desde el directorio `streamlit_app` |
| Cambios pendientes | Usar `git diff data/` para ver qué cambió; `git add data/` y `git push` para publicar |

## Documentación completa

Leer: `DATA_REFRESH_GUIDE_ES.md` (10+ páginas con todo detallado)

## Archivos del sistema

```
streamlit_app/
├── .github/workflows/
│   └── refresh-data.yml              ← Configuración del workflow (EDITAR AQUÍ)
├── validate_refresh.py               ← Verificar que datos están frescos
├── monitor_refresh.py                ← Ver estado actual
├── run_refresh_local.py              ← Ejecutar refresh localmente
├── DATA_REFRESH_GUIDE_ES.md          ← Documentación completa
│
├── fetch_sicop_proveedores.py        ← Fuente: SICOP
├── fetch_cgr_budget.py               ← Fuente: CGR
├── normalize_cgr_budget_detail.py    ├─ CGR (normalización)
├── fetch_hacienda_datasets.py        ← Fuente: Hacienda
├── fetch_nexus_cases.py              ← Fuente: Poder Judicial
├── fetch_contraloria_reports.py      ← Fuente: Contraloría
├── import_sicop_exports.py           ← Importaciones manuales
│
└── data/                             ← Datos en parquet/CSV
    ├── *_adjudicaciones.parquet
    ├── *_proveedores.parquet
    ├── cgr_budget_execution*.parquet
    ├── nexus_cases.csv
    ├── contraloria_informes.csv
    └── data_manifest.json            ← Timestamps de cada fuente
```

## Estados de salud

```
✓ Excelente  = Actualizado en las últimas 24 horas
⚠ Advertencia = Actualizado en los últimos 48 horas
✗ Crítico    = Sin actualizar > 48 horas
```

Ver con: `python monitor_refresh.py`

## Contacto

**En caso de errores persistentes:**
1. Revisar el log completo en GitHub Actions
2. Verificar que la fuente está disponible en la web
3. Contactar al mantenedor del repositorio

**Fuentes que pueden fallar ocasionalmente:**
- SICOP (acceso desde múltiples países)
- Hacienda (disponibilidad inconsistente)
- Nexus (cambios en estructura HTML)

Estos tienen reintentos automáticos (hasta 3 intentos con delay de 90 segundos).

---

**Última revisión:** 2026-12-08  
**Estado:** Producción  
**Dashboard:** https://sicop-adjudicaciones-dashboard-v6gzykauvfgijxeucff2yd.streamlit.app
