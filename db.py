"""Base de datos SQLite: conexión, creación de tablas y datos de ejemplo."""
import sqlite3
from datetime import date, timedelta
import os
from pathlib import Path

from flask import g

# En Vercel solo /tmp tiene escritura: la base se recrea con datos de ejemplo (demo).
RUTA_DB = Path("/tmp/citas.db") if os.environ.get("VERCEL") else Path(__file__).parent / "citas.db"

# Catálogo fijo de la clínica (en un sistema real también estaría en la base de datos)
SERVICIOS = {
    "Valoración": {"minutos": 20, "precio": 50000},
    "Limpieza dental": {"minutos": 30, "precio": 120000},
    "Resina": {"minutos": 45, "precio": 180000},
    "Control de ortodoncia": {"minutos": 30, "precio": 90000},
    "Blanqueamiento": {"minutos": 60, "precio": 450000},
}

PROFESIONALES = ["Dra. Valentina Ruiz", "Dr. Santiago Mejía", "Dra. Paula Herrera"]

ESTADOS = ["pendiente", "confirmada", "completada", "cancelada"]

ESQUEMA = """
CREATE TABLE IF NOT EXISTS citas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente    TEXT    NOT NULL,
    telefono    TEXT    NOT NULL,
    servicio    TEXT    NOT NULL,
    profesional TEXT    NOT NULL,
    fecha       TEXT    NOT NULL,   -- AAAA-MM-DD
    hora        TEXT    NOT NULL,   -- HH:MM
    estado      TEXT    NOT NULL DEFAULT 'pendiente',
    notas       TEXT    NOT NULL DEFAULT '',
    creada_en   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_citas_fecha ON citas (fecha, hora);
"""


def obtener_db():
    """Una conexión por petición, guardada en `g` y cerrada al terminar."""
    if "db" not in g:
        g.db = sqlite3.connect(RUTA_DB)
        g.db.row_factory = sqlite3.Row
    return g.db


def cerrar_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def iniciar_db():
    """Crea las tablas y, si la base está vacía, agrega citas de ejemplo."""
    con = sqlite3.connect(RUTA_DB)
    con.executescript(ESQUEMA)
    if con.execute("SELECT COUNT(*) FROM citas").fetchone()[0] == 0:
        hoy = date.today()
        dia = lambda n: (hoy + timedelta(days=n)).isoformat()
        ejemplos = [
            ("María Fernanda López", "3104567890", "Limpieza dental", PROFESIONALES[0], dia(0), "08:30", "confirmada", ""),
            ("Juan Camilo Restrepo", "3157894561", "Valoración", PROFESIONALES[1], dia(0), "09:00", "completada", "Primera visita"),
            ("Daniela Ortiz", "3001239876", "Blanqueamiento", PROFESIONALES[2], dia(0), "10:00", "pendiente", "Sensibilidad leve"),
            ("Carlos Andrés Gómez", "3209876543", "Control de ortodoncia", PROFESIONALES[1], dia(0), "14:30", "confirmada", ""),
            ("Luisa Martínez", "3112223344", "Resina", PROFESIONALES[0], dia(1), "11:00", "pendiente", ""),
            ("Sebastián Vargas", "3165554433", "Limpieza dental", PROFESIONALES[2], dia(1), "15:00", "confirmada", ""),
            ("Valeria Cárdenas", "3018887766", "Valoración", PROFESIONALES[0], dia(2), "09:30", "pendiente", "Dolor muela inferior"),
            ("Andrés Felipe Rojas", "3226665544", "Blanqueamiento", PROFESIONALES[1], dia(3), "16:00", "pendiente", ""),
            ("Natalia Suárez", "3141112233", "Resina", PROFESIONALES[2], dia(-1), "10:30", "completada", ""),
            ("Felipe Castaño", "3059998877", "Control de ortodoncia", PROFESIONALES[0], dia(-2), "17:00", "cancelada", "Reagendar"),
        ]
        con.executemany(
            "INSERT INTO citas (paciente, telefono, servicio, profesional, fecha, hora, estado, notas) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ejemplos,
        )
    con.commit()
    con.close()
