# 🦷 Sonría: gestor de citas para clínica dental

**🔗 Demo en vivo:** https://gestor-citas-ana-seven.vercel.app


Aplicación web para que la recepción de una clínica dental administre su agenda. Hecha con **Python + Flask + SQLite**.

## Funcionalidades
- **Panel de resumen:** citas de hoy, citas por confirmar, citas de la semana e ingresos estimados del día
- **Agenda agrupada por día**, con filtros por periodo (hoy, semana, próximas, pasadas), estado y profesional, y búsqueda por nombre o teléfono
- **CRUD completo:** crear, editar y eliminar citas (con confirmación antes de eliminar)
- **Cambio rápido de estado** desde la agenda: pendiente → confirmada → completada / cancelada
- **Validaciones en el servidor:**
  - celular colombiano de 10 dígitos
  - no se puede agendar en fechas pasadas ni los domingos
  - horario de atención de 8:00 a.m. a 7:00 p.m., según la duración del servicio
  - **detección de choques de horario**: un profesional no puede tener dos citas que se crucen
- Mensajes de confirmación (flash), página 404 y diseño responsive
- Consultas SQL con parámetros (protección contra inyección SQL)

## Tecnologías
Python 3 · Flask · Jinja2 · SQLite · HTML/CSS (sin frameworks), con iconos SVG propios

## Cómo correrlo
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (en Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python app.py                 # abre http://localhost:5175
```
La base de datos `citas.db` se crea sola, con citas de ejemplo, la primera vez que corres la app.
