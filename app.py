"""Sonría · Gestor de citas para una clínica dental (Flask + SQLite)."""
import os
import re
from datetime import date, datetime, timedelta

from flask import Flask, abort, flash, redirect, render_template, request, url_for

from db import ESTADOS, PROFESIONALES, SERVICIOS, cerrar_db, iniciar_db, obtener_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "clave-solo-para-desarrollo")
app.teardown_appcontext(cerrar_db)

HORA_APERTURA, HORA_CIERRE = 8, 19  # 8:00 a.m. a 7:00 p.m.


# ---------- Utilidades ----------

def a_minutos(hora):
    h, m = map(int, hora.split(":"))
    return h * 60 + m


@app.template_filter("pesos")
def pesos(valor):
    return "$ " + f"{valor:,.0f}".replace(",", ".")


@app.template_filter("fecha_larga")
def fecha_larga(texto):
    d = date.fromisoformat(texto)
    dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    hoy = date.today()
    if d == hoy:
        return "Hoy"
    if d == hoy + timedelta(days=1):
        return "Mañana"
    return f"{dias[d.weekday()].capitalize()} {d.day} {meses[d.month - 1]}"


@app.template_filter("hora_12")
def hora_12(hora):
    return datetime.strptime(hora, "%H:%M").strftime("%I:%M %p").lstrip("0").replace("AM", "a.m.").replace("PM", "p.m.")


@app.context_processor
def datos_globales():
    return {"SERVICIOS": SERVICIOS, "PROFESIONALES": PROFESIONALES, "ESTADOS": ESTADOS, "hoy": date.today().isoformat()}


def validar(datos, id_actual=None):
    """Devuelve un diccionario {campo: mensaje} con los errores encontrados."""
    errores = {}
    if len(datos["paciente"]) < 3:
        errores["paciente"] = "Escribe el nombre completo del paciente."
    if not re.fullmatch(r"3\d{9}", datos["telefono"]):
        errores["telefono"] = "Celular colombiano de 10 dígitos (ej: 3001234567)."
    if datos["servicio"] not in SERVICIOS:
        errores["servicio"] = "Elige un servicio."
    if datos["profesional"] not in PROFESIONALES:
        errores["profesional"] = "Elige un profesional."
    if datos["estado"] not in ESTADOS:
        errores["estado"] = "Estado no válido."

    try:
        fecha = date.fromisoformat(datos["fecha"])
        if fecha < date.today() and id_actual is None:
            errores["fecha"] = "No puedes agendar en una fecha pasada."
        elif fecha.weekday() == 6:
            errores["fecha"] = "La clínica no atiende los domingos."
    except ValueError:
        errores["fecha"] = "Elige una fecha."

    if not re.fullmatch(r"\d{2}:\d{2}", datos["hora"]):
        errores["hora"] = "Elige una hora."
    elif datos["servicio"] in SERVICIOS:
        inicio = a_minutos(datos["hora"])
        fin = inicio + SERVICIOS[datos["servicio"]]["minutos"]
        if inicio < HORA_APERTURA * 60 or fin > HORA_CIERRE * 60:
            errores["hora"] = "El horario de atención es de 8:00 a.m. a 7:00 p.m."

    # Choque de horarios: el mismo profesional no puede tener dos citas que se crucen
    if not errores:
        citas = obtener_db().execute(
            "SELECT id, paciente, hora, servicio FROM citas "
            "WHERE fecha = ? AND profesional = ? AND estado != 'cancelada' AND id != ?",
            (datos["fecha"], datos["profesional"], id_actual or 0),
        ).fetchall()
        inicio = a_minutos(datos["hora"])
        fin = inicio + SERVICIOS[datos["servicio"]]["minutos"]
        for c in citas:
            c_inicio = a_minutos(c["hora"])
            c_fin = c_inicio + SERVICIOS.get(c["servicio"], {"minutos": 30})["minutos"]
            if inicio < c_fin and c_inicio < fin:
                errores["hora"] = f"{datos['profesional']} ya tiene una cita a las {hora_12(c['hora'])} con {c['paciente']}."
                break
    return errores


def leer_formulario():
    f = request.form
    return {
        "paciente": f.get("paciente", "").strip(),
        "telefono": re.sub(r"\D", "", f.get("telefono", "")),
        "servicio": f.get("servicio", ""),
        "profesional": f.get("profesional", ""),
        "fecha": f.get("fecha", ""),
        "hora": f.get("hora", ""),
        "estado": f.get("estado", "pendiente"),
        "notas": f.get("notas", "").strip()[:300],
    }


def buscar_cita(id_cita):
    cita = obtener_db().execute("SELECT * FROM citas WHERE id = ?", (id_cita,)).fetchone()
    if cita is None:
        abort(404)
    return cita


# ---------- Rutas ----------

@app.get("/")
def inicio():
    db = obtener_db()
    hoy = date.today()
    fin_semana = (hoy + timedelta(days=6 - hoy.weekday())).isoformat()

    # Filtros desde la URL: ?periodo=hoy&estado=pendiente&q=maria&profesional=...
    periodo = request.args.get("periodo", "proximas")
    estado = request.args.get("estado", "")
    profesional = request.args.get("profesional", "")
    q = request.args.get("q", "").strip()

    condiciones, params = [], []
    if periodo == "hoy":
        condiciones.append("fecha = ?"); params.append(hoy.isoformat())
    elif periodo == "semana":
        condiciones.append("fecha BETWEEN ? AND ?"); params += [hoy.isoformat(), fin_semana]
    elif periodo == "proximas":
        condiciones.append("fecha >= ?"); params.append(hoy.isoformat())
    elif periodo == "pasadas":
        condiciones.append("fecha < ?"); params.append(hoy.isoformat())
    if estado in ESTADOS:
        condiciones.append("estado = ?"); params.append(estado)
    if profesional in PROFESIONALES:
        condiciones.append("profesional = ?"); params.append(profesional)
    if q:
        condiciones.append("(paciente LIKE ? OR telefono LIKE ?)"); params += [f"%{q}%", f"%{q}%"]

    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    orden = "DESC" if periodo == "pasadas" else "ASC"
    citas = db.execute(f"SELECT * FROM citas {where} ORDER BY fecha {orden}, hora {orden}", params).fetchall()

    # Tarjetas de resumen
    de_hoy = db.execute("SELECT * FROM citas WHERE fecha = ? AND estado != 'cancelada'", (hoy.isoformat(),)).fetchall()
    resumen = {
        "hoy": len(de_hoy),
        "pendientes": db.execute("SELECT COUNT(*) FROM citas WHERE estado = 'pendiente' AND fecha >= ?", (hoy.isoformat(),)).fetchone()[0],
        "semana": db.execute(
            "SELECT COUNT(*) FROM citas WHERE fecha BETWEEN ? AND ? AND estado != 'cancelada'", (hoy.isoformat(), fin_semana)
        ).fetchone()[0],
        "ingresos_hoy": sum(SERVICIOS.get(c["servicio"], {"precio": 0})["precio"] for c in de_hoy),
    }

    # Agrupar por día para mostrarlas como agenda
    agenda = {}
    for c in citas:
        agenda.setdefault(c["fecha"], []).append(c)

    filtros = {"periodo": periodo, "estado": estado, "profesional": profesional, "q": q}
    return render_template("index.html", agenda=agenda, total=len(citas), resumen=resumen, filtros=filtros)


@app.route("/citas/nueva", methods=["GET", "POST"])
def nueva_cita():
    datos = {"paciente": "", "telefono": "", "servicio": "", "profesional": "", "fecha": date.today().isoformat(),
             "hora": "", "estado": "pendiente", "notas": ""}
    errores = {}
    if request.method == "POST":
        datos = leer_formulario()
        errores = validar(datos)
        if not errores:
            obtener_db().execute(
                "INSERT INTO citas (paciente, telefono, servicio, profesional, fecha, hora, estado, notas) "
                "VALUES (:paciente, :telefono, :servicio, :profesional, :fecha, :hora, :estado, :notas)",
                datos,
            )
            obtener_db().commit()
            flash(f"Cita de {datos['paciente']} agendada para {fecha_larga(datos['fecha']).lower()} a las {hora_12(datos['hora'])}.", "exito")
            return redirect(url_for("inicio"))
    return render_template("formulario.html", datos=datos, errores=errores, editando=False)


@app.route("/citas/<int:id_cita>/editar", methods=["GET", "POST"])
def editar_cita(id_cita):
    datos = dict(buscar_cita(id_cita))
    errores = {}
    if request.method == "POST":
        datos = {**leer_formulario(), "id": id_cita}
        errores = validar(datos, id_actual=id_cita)
        if not errores:
            obtener_db().execute(
                "UPDATE citas SET paciente=:paciente, telefono=:telefono, servicio=:servicio, profesional=:profesional, "
                "fecha=:fecha, hora=:hora, estado=:estado, notas=:notas WHERE id=:id",
                datos,
            )
            obtener_db().commit()
            flash(f"Cita de {datos['paciente']} actualizada.", "exito")
            return redirect(url_for("inicio"))
    return render_template("formulario.html", datos=datos, errores=errores, editando=True)


@app.post("/citas/<int:id_cita>/estado")
def cambiar_estado(id_cita):
    cita = buscar_cita(id_cita)
    nuevo = request.form.get("estado")
    if nuevo not in ESTADOS:
        abort(400)
    obtener_db().execute("UPDATE citas SET estado = ? WHERE id = ?", (nuevo, id_cita))
    obtener_db().commit()
    flash(f"La cita de {cita['paciente']} ahora está {nuevo}.", "exito")
    return redirect(request.referrer or url_for("inicio"))


@app.post("/citas/<int:id_cita>/eliminar")
def eliminar_cita(id_cita):
    cita = buscar_cita(id_cita)
    obtener_db().execute("DELETE FROM citas WHERE id = ?", (id_cita,))
    obtener_db().commit()
    flash(f"Cita de {cita['paciente']} eliminada.", "info")
    return redirect(url_for("inicio"))


@app.errorhandler(404)
def no_encontrada(_e):
    return render_template("404.html"), 404


iniciar_db()

if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5175)), debug=True)
