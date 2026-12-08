"""Configuración local compartida por la ventana y el restaurador de luz."""

import json
import os
import re
from pathlib import Path

DIRECTORIO = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Luz del mando PS4"
ARCHIVO_LUCES = DIRECTORIO / "luces.json"


def leer_configuracion(ruta):
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def leer_luces(ruta=ARCHIVO_LUCES):
    return {
        clave: perfil for clave, perfil in leer_configuracion(ruta).items()
        if isinstance(perfil, dict)
        and isinstance(perfil.get("color"), str)
        and re.fullmatch(r"#[0-9a-fA-F]{6}", perfil["color"])
        and type(perfil.get("brillo")) is int and 0 <= perfil["brillo"] <= 100
        and type(perfil.get("modo")) is int and 0 <= perfil["modo"] <= 2
    }


def opciones_salida(mando, modo):
    return {
        "compatible": mando.es_bluetooth and modo != 2,
        "canal_control": mando.es_bluetooth and modo == 1,
    }
