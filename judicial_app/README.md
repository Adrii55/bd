# SIGJUD — Sistema de Gestión Judicial
## Aplicación Web Flask + PostgreSQL

---

## REQUISITOS
- Python 3.10+
- PostgreSQL con la base de datos `bd_expediente_casos` **ya normalizada (BCNF)**
- Los triggers y cursores del SQL deben estar creados

---

## INSTALACIÓN

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Configurar conexión a PostgreSQL en app.py
# Editar la sección DB_CONFIG:
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'bd_expediente_casos',
    'user': 'postgres',
    'password': 'TU_PASSWORD'
}

# 3. Ejecutar la aplicación
python app.py
```

Luego abrir en el navegador: **http://localhost:5000**

---

## ESTRUCTURA DEL PROYECTO

```
judicial_app/
├── app.py                  # Flask backend con todas las rutas
├── requirements.txt
├── templates/
│   ├── base.html           # Layout con sidebar
│   ├── dashboard.html      # Panel de control con KPIs
│   ├── casos.html          # CRUD completo de casos
│   ├── personas.html       # CRUD personas (ISA: juez/abogado/parte)
│   ├── expedientes.html    # Vista de expedientes
│   ├── audiencias.html     # Gestión de audiencias
│   └── reportes.html       # 5 Cursores PL/pgSQL visualizados
└── static/
    ├── css/main.css
    └── js/main.js
```

---

## TRIGGERS UTILIZADOS EN LA INTERFAZ

| Trigger | Tabla | Qué hace en la web |
|---|---|---|
| `tr_auto_codigo_caso` | CASO | Al crear caso sin NRO_CASO, se genera automático |
| `tr_bloqueo_doc` | DOCUMENTO | Bloquea agregar docs a casos cerrados |
| `tr_bloqueo_res` | RESOLUCION | Bloquea agregar resoluciones a casos cerrados |
| `tr_cierre_automatico` | RESOLUCION | Si insertas Sentencia/Archivo, cierra el caso |
| `tr_validar_fecha_aud` | AUDIENCIA | Bloquea audiencias en fechas pasadas |

---

## CURSORES VISUALIZADOS EN REPORTES

1. **Cursor 1** — Casos por juez con estadísticas (resueltos/proceso/archivados)
2. **Cursor 2** — Detección de conflictos de horario en salas
3. **Cursor 3** — Carga laboral de abogados (casos en proceso)
4. **Cursor 4** — Casos estancados sin movimiento >60 días
5. **Cursor 5** — Documentos agrupados por tipo de resolución

---

## MÓDULOS

- **Dashboard**: KPIs, distribución por estado/tipo, ranking de jueces
- **Casos**: Alta/baja/modificación con triggers visibles al usuario
- **Personas**: CRUD con herencia ISA (juez/abogado/parte)
- **Expedientes**: Vista de la relación 1:1 caso-expediente
- **Audiencias**: Alta con validación de fecha por trigger
- **Reportes**: Los 5 cursores ejecutados y presentados gráficamente
