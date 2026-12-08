"""Restaura la iluminación al conectar un mando sin abrir la interfaz."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from time import sleep

from dualshock import HIDWindows, rgb_con_brillo
from perfiles_luz import leer_luces, opciones_salida


class Restaurador:
    def __init__(self, hid):
        self.hid = hid
        self.intentos = {}

    def revisar(self):
        mandos = self.hid.buscar_mandos()
        pendientes = {
            mando.ruta.casefold(): self.intentos.get(mando.ruta.casefold(), 3)
            for mando in mandos
        }
        if any(pendientes.values()):
            perfiles = leer_luces()
            for mando in mandos:
                ruta = mando.ruta.casefold()
                perfil = perfiles.get(ruta)
                if not pendientes[ruta]:
                    continue
                if perfil is not None:
                    rgb = rgb_con_brillo(bytes.fromhex(perfil["color"][1:]), perfil["brillo"])
                    try:
                        self.hid.cambiar_led(mando, rgb, **opciones_salida(mando, perfil["modo"]))
                    except OSError:
                        pendientes[ruta] -= 1
                        continue
                pendientes[ruta] = 0
        self.intentos = pendientes


def tarea_inicio(activar):
    entorno = {
        **os.environ,
        "DSLAB_PYTHONW": str(Path(sys.executable).with_name("pythonw.exe")),
        "DSLAB_RESTAURADOR": str(Path(__file__).resolve()),
    }
    comun = r"""
    $ErrorActionPreference = 'Stop'
    $usuario = [Security.Principal.WindowsIdentity]::GetCurrent()
    $nombre = "DualShock Lab - Restaurar luz ($($usuario.Name.Replace('\','-')))"
    """
    if activar:
        orden = r"""
        if (!(Test-Path -LiteralPath $env:DSLAB_PYTHONW)) {
            throw 'No se encontro pythonw.exe para iniciar el restaurador.'
        }
        $accion = New-ScheduledTaskAction -Execute $env:DSLAB_PYTHONW -Argument ('-B "' + $env:DSLAB_RESTAURADOR + '"')
        $inicio = New-ScheduledTaskTrigger -AtLogOn -User $usuario.Name
        $cuenta = New-ScheduledTaskPrincipal -UserId $usuario.Name -LogonType Interactive -RunLevel Limited
        $ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
        Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger $inicio -Principal $cuenta -Settings $ajustes -Force | Out-Null
        Start-ScheduledTask -TaskName $nombre
        """
    else:
        orden = r"""
        if (Get-ScheduledTask -TaskName $nombre -ErrorAction SilentlyContinue) {
            Stop-ScheduledTask -TaskName $nombre
            Unregister-ScheduledTask -TaskName $nombre -Confirm:$false
        }
        """
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", comun + orden],
                   env=entorno, check=True)
    print("Restauración automática activada." if activar else "Restauración automática desactivada.")


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("modo", choices=("activar", "desactivar"), nargs="?")
    modo = argumentos.parse_args().modo
    if modo:
        tarea_inicio(modo == "activar")
    else:
        restaurador = Restaurador(HIDWindows())
        while True:
            try:
                restaurador.revisar()
            except OSError:
                pass
            sleep(2)
