# MEP Pipeline Status - 2026-06-24

## ✅ Completado

### 1. Pipeline actualizada para MEP (institución configurable)
- **Archivo**: `pipeline.py`
- **Cambios**:
  - Agregado parámetro `--nombre` para nombre dinámico de institución
  - Pipeline ya no hardcodea "Municipalidad de San Jose"
  - Nombre se propaga a logs, schema comment, y pipeline_runs metadata
- **Uso**:
  ```bash
  python pipeline.py --cedula 2100042002 --nombre "Ministerio de Educacion Publica"
  ```

### 2. MEP agregado a scripts de refresco incremental
- `update_data.py`: agregada cédula 2100042002 en INSTITUTIONS
- `streamlit_app/refresh_data.py`: agregada cédula 2100042002 en INSTITUTIONS
- `streamlit_app/README.md`: actualizada lista de instituciones
- `streamlit_app/GUIA_GO_LIVE_DASHBOARD_ES.md`: actualizada cobertura

### 3. Pruebas de ejecución realizadas
- Pipeline corre sin errores sintácticos ✓
- Esquema `sicop_2100042002` se crea correctamente en base de datos ✓
- Metadatos se registran con nombre correcto:
  ```
  ('2100042002', 'Ministerio de Educacion Publica', 0, 'SUCCESS', '01/01/2020 - 24/06/2026')
  ```

## ⚠️ Diagnóstico: SICOP Indisponible

### Hallazgos
- SICOP está devolviendo respuestas vacías (0 bytes) para TODAS las instituciones
- La página principal de SICOP devuelve error HTTP 500
- Ambos formatos de cédula MEP (2100042002 y 2-100-042002) probados: sin respuesta
- Municipalidades que históricamente tenían datos (3014042053, 3014042058) también vacías

### Conclusión
El problema NO es con MEP ni con el pipeline - es que **SICOP está experimentando problemas de disponibilidad/infraestructura** en este momento.

## 📋 Próximos Pasos

### Corto Plazo (cuando SICOP se recupere)
1. Reintentar pipeline para MEP cuando SICOP esté disponible
2. Validar que datos MEP se cargan correctamente (si existen en SICOP)
3. Si MEP no tiene datos en SICOP, considerar:
   - Alternativa: obtener datos MEP de otra fuente
   - O registrar en docs que MEP no tiene cobertura SICOP

### Monitoreo
- Script recomendado para chequear disponibilidad SICOP:
  ```bash
  python -c "
  import requests
  try:
      r = requests.get('https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp', timeout=10)
      print(f'SICOP Status: {r.status_code}')
  except: print('SICOP unavailable')
  "
  ```

## 🔧 Código Disponible para Testing

### test_all_cedulas.py
Compara respuestas de SICOP para múltiples instituciones

### test_sicop_session.py
Valida si sesión + cookies resuelven problema

### test_sicop_debug.py
Inspecciona respuesta cruda de SICOP

Todos ubicados en raíz del proyecto.
