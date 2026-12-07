import json
import math
import os
import re
import tkinter as tk
from collections import deque
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from tempfile import NamedTemporaryFile
from threading import Event, Thread
from tkinter import messagebox, ttk

from dualshock import BOTONES, CRUCETA, HIDWindows, rgb_con_brillo
from ui_widgets import (
    AMBAR, THEMES, AliasDialog, BarraValor, Bateria, ColorDialog, CustomDropdown, Horizonte,
    Insignias, Lienzo, MandoPreview, MarcoTema, PresetColor, Radar, SliderAcento,
    Touchpad, mezclar, tarjeta, tema, texto_sobre,
)


def leer_configuracion(ruta):
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar_configuracion(ruta, datos):
    temporal = None
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=ruta.parent, delete=False) as archivo:
            temporal = Path(archivo.name)
            json.dump(datos, archivo, ensure_ascii=False, indent=2)
        temporal.replace(ruta)
    finally:
        if temporal is not None:
            with suppress(OSError):
                temporal.unlink(missing_ok=True)


class VentanaLuz:
    MODOS_BLUETOOTH = ("Compatible para genéricos", "Compatible por canal de control", "Estándar DS4")
    PRESETS = (
        ("Ámbar tenue", "#ffaa00", 12), ("Azul PlayStation", "#0066ff", 60),
        ("Verde Esmeralda", "#10b981", 50), ("Rojo puro", "#ff0000", 60),
        ("Blanco Puro", "#ffffff", 40),
    )

    def __init__(self, ventana, hid):
        self.ventana = ventana
        self.hid = hid
        self.mandos = []
        self.rgb_enviado = {}
        self.detener_lectura = None
        self.detener_vibracion = None
        self.siguiente_lectura = None
        self.siguiente_operacion = None
        self.siguiente_busqueda = None
        self.siguiente_envio_luz = None
        self.siguiente_guardado = None
        self.luces_pendientes = {}
        self.guardados_pendientes = {}
        self.buscando = False
        self.conexion_perdida = None
        self.cerrando = False
        self.ocupado = False
        self.error_hid = False
        self.ultima_lectura = None
        self.error_lectura = None
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
        self.archivo_alias = base / "Luz del mando PS4" / "mandos.json"
        self.archivo_config = self.archivo_alias.with_name("config.json")
        self.archivo_luces = self.archivo_alias.with_name("luces.json")
        preferido = leer_configuracion(self.archivo_config).get("tema")
        self.tema_actual = "light" if preferido == "light" else "dark"
        self.paleta = THEMES[self.tema_actual]
        self.alias = self.leer_alias()
        self.luces = {
            ruta: perfil for ruta, perfil in leer_configuracion(self.archivo_luces).items()
            if isinstance(perfil, dict)
            and isinstance(perfil.get("color"), str)
            and re.fullmatch(r"#[0-9a-fA-F]{6}", perfil["color"])
            and type(perfil.get("brillo")) is int and 0 <= perfil["brillo"] <= 100
            and type(perfil.get("modo")) is int and 0 <= perfil["modo"] < len(self.MODOS_BLUETOOTH)
        }
        self.color = "#ffaa00"
        self.brillo = tk.DoubleVar(ventana, value=12)
        self.porcentaje = tk.StringVar(ventana)
        self.estado = tk.StringVar(ventana)
        self.modo_activo = tk.StringVar(ventana)
        self.angulos = None
        self.offset = (0.0, 0.0)
        self.motores_activos = (False, False)
        self.vista = None

        ventana.title("DualShock Lab · Diagnóstico PS4")
        ventana.geometry("940x610")
        ventana.minsize(760, 540)
        ventana.columnconfigure(0, weight=1)
        ventana.rowconfigure(1, weight=1)
        ventana.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.estilo = ttk.Style(ventana)
        self.crear_cabecera()
        self.crear_cuerpo()
        self.crear_pie()
        self.mostrar_vista("Iluminación")
        self.aplicar_tema(self.tema_actual)
        self.habilitar_controles(ocupado=False)
        self.actualizar()

    def aplicar_tema(self, nombre_tema):
        self.tema_actual = nombre_tema
        self.paleta = THEMES[nombre_tema]
        self.ventana.configure(bg=self.paleta["bg_main"])
        tema(self.estilo, self.paleta)
        pendientes = self.ventana.winfo_children()
        while pendientes:
            widget = pendientes.pop()
            aplicar = getattr(widget, "aplicar_tema", None)
            if aplicar:
                aplicar(self.paleta)
            pendientes.extend(widget.winfo_children())
        self.boton_tema.configure(text="☀ Claro" if nombre_tema == "dark" else "☾ Oscuro")
        self.actualizar_muestra()
        self.actualizar_conexion()

    def alternar_tema(self):
        nombre = "light" if self.tema_actual == "dark" else "dark"
        self.aplicar_tema(nombre)
        datos = leer_configuracion(self.archivo_config)
        datos["tema"] = nombre
        try:
            guardar_configuracion(self.archivo_config, datos)
        except OSError:
            self.estado.set("Tema aplicado, pero Windows no permitió guardar la preferencia.")

    def crear_cabecera(self):
        cabecera = MarcoTema(self.ventana, height=52, padx=12)
        cabecera.grid(row=0, column=0, sticky="ew")
        cabecera.grid_propagate(False)
        cabecera.columnconfigure(2, weight=1)
        cabecera.rowconfigure(0, weight=1)
        icono = Lienzo(cabecera, 22, 21)
        icono.grid(row=0, column=0, padx=(0, 7))
        icono.tematizar(icono.create_polygon(11, 1, 21, 10, 11, 20, 1, 10, outline=AMBAR, width=2),
                        fill="bg_main")
        icono.create_oval(8, 7, 14, 13, fill=AMBAR, outline="")
        ttk.Label(cabecera, text="DualShock Lab", style="Marca.TLabel").grid(
            row=0, column=1, sticky="w", padx=(0, 12),
        )
        self.selector = CustomDropdown(cabecera, command=self.cambiar_mando, acento=lambda: self.color)
        self.selector.grid(row=0, column=2, sticky="ew")
        self.buscar = ttk.Button(cabecera, text="↻ Actualizar", width=-1,
                                 style="Cabecera.TButton", command=self.actualizar)
        self.buscar.grid(row=0, column=3, padx=(8, 0))
        self.renombrar = ttk.Button(cabecera, text="✎ Alias", width=-1,
                                     style="Cabecera.TButton", command=self.poner_alias)
        self.renombrar.grid(row=0, column=4, padx=(8, 0))
        self.boton_tema = ttk.Button(cabecera, width=8, style="Cabecera.TButton", command=self.alternar_tema)
        self.boton_tema.grid(row=0, column=5, padx=(8, 0))
        self.badge = Lienzo(cabecera, 92, 25)
        self.badge.grid(row=0, column=6, padx=(8, 0))
        self.badge.tematizar(self.badge.create_oval(1, 1, 24, 24, outline=""), fill="bg_input")
        self.badge.tematizar(self.badge.create_oval(68, 1, 91, 24, outline=""), fill="bg_input")
        self.badge.tematizar(self.badge.create_rectangle(12, 1, 80, 24, outline=""), fill="bg_input")
        self.badge_texto = self.badge.create_text(46, 12, text="● Sin mando", font=("Segoe UI", 9))
        self.bateria = Bateria(cabecera)
        self.bateria.grid(row=0, column=7, sticky="w", padx=(8, 0))

    def crear_cuerpo(self):
        cuerpo = ttk.Frame(self.ventana)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.columnconfigure(2, weight=1)
        cuerpo.rowconfigure(0, weight=1)
        lateral = MarcoTema(cuerpo, width=170, padx=12, pady=16)
        lateral.grid(row=0, column=0, sticky="ns")
        lateral.grid_propagate(False)
        lateral.columnconfigure(1, weight=1)
        ttk.Label(lateral, text="DIAGNÓSTICO", style="Lateral.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 8),
        )
        MarcoTema(cuerpo, fondo="border", width=1).grid(row=0, column=1, sticky="ns")
        contenido = ttk.Frame(cuerpo, padding=(16, 12))
        contenido.grid(row=0, column=2, sticky="nsew")
        contenido.columnconfigure(0, weight=1)
        contenido.rowconfigure(0, weight=1)
        self.vistas = {}
        self.nav = {}
        vistas = (
            ("☀", "Iluminación", self.crear_luz), ("≈", "Vibración", self.crear_vibracion),
            ("⊞", "Entradas", self.crear_entradas), ("⊕", "Movimiento", self.crear_movimiento),
        )
        for fila, (icono, nombre, crear) in enumerate(vistas, start=1):
            indicador = MarcoTema(lateral, width=3)
            indicador.grid(row=fila, column=0, sticky="ns", pady=3)
            boton = ttk.Button(lateral, text=f"{icono}   {nombre}", style="Nav.TButton",
                               command=lambda vista=nombre: self.mostrar_vista(vista))
            boton.grid(row=fila, column=1, sticky="ew", pady=3)
            self.nav[nombre] = indicador, boton
            panel = ttk.Frame(contenido)
            panel.columnconfigure(0, weight=1)
            ttk.Label(panel, text=nombre, style="Titulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
            self.vistas[nombre] = panel
            crear(panel)

    def mostrar_vista(self, nombre):
        if self.vista == nombre:
            return
        if self.vista is not None:
            self.vistas[self.vista].grid_remove()
        self.vista = nombre
        self.vistas[nombre].grid(row=0, column=0, sticky="nsew")
        for clave, (indicador, boton) in self.nav.items():
            indicador.configure(bg=self.color if clave == nombre else self.paleta["bg_card"])
            boton.configure(style="NavActiva.TButton" if clave == nombre else "Nav.TButton")
        self.presentar_lectura()

    def crear_pie(self):
        MarcoTema(self.ventana, fondo="border", height=1).grid(row=2, column=0, sticky="ew")
        pie = ttk.Frame(self.ventana, height=32, padding=(16, 0))
        pie.grid(row=3, column=0, sticky="ew")
        pie.grid_propagate(False)
        pie.columnconfigure(0, weight=1)
        pie.rowconfigure(0, weight=1)
        mensaje = ttk.Frame(pie)
        mensaje.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        estado = ttk.Label(mensaje, textvariable=self.estado, style="Pie.TLabel", justify="left")
        estado.place(relx=0, rely=0.5, relwidth=1, anchor="w")
        mensaje.bind("<Configure>", lambda e: estado.configure(wraplength=max(1, e.width - 3)))
        ttk.Label(pie, textvariable=self.modo_activo, style="Pie.TLabel").grid(row=0, column=1, sticky="e")

    def crear_luz(self, panel):
        distribucion = ttk.Frame(panel)
        distribucion.grid(row=1, column=0, sticky="nsew")
        panel.rowconfigure(1, weight=1)
        distribucion.columnconfigure((0, 1), weight=1, uniform="luz")
        distribucion.rowconfigure(0, weight=1)
        borde, previa = tarjeta(distribucion)
        borde.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        previa.columnconfigure(0, weight=1)
        previa.rowconfigure(1, weight=1)
        ttk.Label(previa, text="Vista previa en vivo", style="Marca.TLabel").grid(row=0, column=0, sticky="w")
        self.mando_previo = MandoPreview(previa)
        self.mando_previo.grid(row=1, column=0, sticky="nsew")
        self.codigo_color = ttk.Label(previa, style="Dato.TLabel")
        self.codigo_color.grid(row=2, column=0, sticky="w")
        self.rgb_previo = ttk.Label(previa, style="Suave.TLabel")
        self.rgb_previo.grid(row=3, column=0, sticky="w", pady=(3, 0))

        borde, controles = tarjeta(distribucion)
        borde.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        controles.columnconfigure(0, weight=1)
        ttk.Label(controles, text="Color de la barra LED", style="Marca.TLabel").grid(row=0, column=0, sticky="w")
        fila = MarcoTema(controles)
        fila.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.preset_info = ttk.Label(controles, text="Presets rápidos · cambios en directo", style="Suave.TLabel")
        self.preset_info.grid(row=2, column=0, sticky="w")
        self.presets = []
        for nombre, color, brillo in self.PRESETS:
            preset = PresetColor(fila, color, lambda c=color, b=brillo: self.usar_preset(c, b))
            preset.pack(side="left", padx=(0, 3))
            for evento in ("<Enter>", "<FocusIn>"):
                preset.bind(evento, lambda _, n=nombre, b=brillo: self.preset_info.configure(
                    text=f"{n} · {b} %"), add="+")
            self.presets.append(preset)
        self.elegir = ttk.Button(controles, text="Elegir color · RGB / HEX…", command=self.elegir_color,
                                 style="Acento.TButton")
        self.elegir.grid(
            row=3, column=0, sticky="ew", pady=(10, 12),
        )
        self.slider_brillo = self.crear_intensidad(
            controles, 4, "Brillo", self.brillo, 0, self.porcentaje, self.actualizar_brillo,
        )
        ttk.Label(controles, text="Modo Bluetooth", style="Suave.TLabel").grid(
            row=5, column=0, sticky="w", pady=(12, 3),
        )
        self.modo = CustomDropdown(controles, values=self.MODOS_BLUETOOTH, command=self.cambiar_modo,
                                   acento=lambda: self.color)
        self.modo.current(0)
        self.modo.grid(row=6, column=0, sticky="ew")
        self.apagar = ttk.Button(controles, text="Apagar luz", command=self.apagar_luz)
        self.apagar.grid(row=7, column=0, sticky="ew", pady=(14, 5))
        ttk.Label(controles, text="Se aplica automáticamente al mando.", style="Suave.TLabel").grid(
            row=8, column=0, sticky="w",
        )

    def crear_intensidad(self, padre, fila, nombre, variable, minimo, lectura, accion, maximo=100):
        panel = MarcoTema(padre)
        panel.grid(row=fila, column=0, sticky="ew")
        panel.columnconfigure(0, weight=1)
        ttk.Label(panel, text=nombre, style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(panel, textvariable=lectura, style="Numero.TLabel").grid(row=0, column=1, sticky="e")
        slider = SliderAcento(panel, variable, minimo, accion, maximo)
        slider.grid(row=1, column=0, columnspan=2, sticky="ew")
        return slider
    def crear_vibracion(self, panel):
        self.fuerza = tk.DoubleVar(panel, value=55)
        self.porcentaje_fuerza = tk.StringVar(panel, value="55 %")
        self.duracion = tk.IntVar(panel, value=1)
        self.segundos = tk.StringVar(panel, value="1 s")
        borde, potencia = tarjeta(panel)
        borde.grid(row=1, column=0, sticky="ew")
        potencia.columnconfigure((0, 1), weight=1, uniform="ajustes_vibracion")
        intensidad = MarcoTema(potencia)
        intensidad.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        intensidad.columnconfigure(0, weight=1)
        self.slider_fuerza = self.crear_intensidad(
            intensidad, 0, "Intensidad", self.fuerza, 1,
            self.porcentaje_fuerza, self.actualizar_fuerza,
        )
        tiempo = MarcoTema(potencia)
        tiempo.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        tiempo.columnconfigure(0, weight=1)
        self.slider_duracion = self.crear_intensidad(
            tiempo, 0, "Duración (1–30 s)", self.duracion, 1,
            self.segundos, self.actualizar_duracion, maximo=30,
        )

        fila = ttk.Frame(panel)
        fila.grid(row=2, column=0, sticky="ew", pady=9)
        fila.columnconfigure((0, 1), weight=1, uniform="motores")
        self.pruebas = []
        self.indicadores_motor = []
        for columna, (lado, detalle, derecho, izquierdo) in enumerate((
            ("Izquierdo", "Baja frecuencia · Pesado", False, True),
            ("Derecho", "Alta frecuencia · Ligero", True, False),
        )):
            borde, motor = tarjeta(fila)
            borde.grid(row=0, column=columna, sticky="nsew", padx=(0, 5) if columna == 0 else (5, 0))
            motor.columnconfigure(0, weight=1)
            ttk.Label(motor, text=f"Motor {lado.lower()}", style="Marca.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Label(motor, text=detalle, style="Suave.TLabel").grid(row=1, column=0, sticky="w")
            ondas = Lienzo(motor, 105, 46)
            ondas.grid(row=2, column=0, pady=7)
            barras = [
                ondas.create_line(x, 23 - alto, x, 23 + alto, width=4, capstyle="round")
                for x, alto in zip(range(9, 100, 14), (5, 10, 15, 20, 15, 10, 5))
            ]
            self.indicadores_motor.append((ondas, barras))
            boton = ttk.Button(motor, text=f"Probar {lado}",
                               command=lambda d=derecho, i=izquierdo: self.vibrar(d, i))
            boton.grid(row=3, column=0, sticky="ew")
            self.pruebas.append(boton)

        borde, acciones = tarjeta(panel, padding=10)
        borde.grid(row=3, column=0, sticky="ew")
        acciones.columnconfigure(0, weight=1)
        ambos = ttk.Button(
            acciones, text="Probar ambos motores", command=lambda: self.vibrar(True, True),
            style="Acento.TButton",
        )
        ambos.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.pruebas.append(ambos)
        self.parar = ttk.Button(acciones, text="Detener", command=self.parar_vibracion, style="Detener.TButton")
        self.parar.grid(row=0, column=1, sticky="e")
        ttk.Label(
            acciones, text="El modo Bluetooth para genéricos también envía el color de la luz.",
            style="Suave.TLabel", wraplength=460,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

    def crear_entradas(self, panel):
        fila = ttk.Frame(panel)
        fila.grid(row=1, column=0, sticky="ew")
        fila.columnconfigure((0, 1), weight=1, uniform="sticks")
        self.sticks = []
        for indice, titulo in enumerate(("Stick izquierdo", "Stick derecho")):
            borde, stick = tarjeta(fila, padding=2)
            borde.grid(row=0, column=indice, sticky="ew", padx=(0, 4) if indice == 0 else (4, 0))
            stick.columnconfigure(0, weight=1)
            ttk.Label(stick, text=titulo, style="Panel.TLabel").grid(row=0, column=0)
            radar = Radar(stick)
            radar.grid(row=1, column=0)
            dato = ttk.Label(stick, style="Dato.TLabel")
            dato.grid(row=2, column=0)
            self.sticks.append((radar, dato))

        borde, digital = tarjeta(panel, padding=6)
        borde.grid(row=2, column=0, sticky="ew", pady=5)
        digital.columnconfigure(0, weight=1)
        gatillos = MarcoTema(digital)
        gatillos.grid(row=0, column=0, sticky="w", padx=(4, 4))
        self.gatillos = []
        for indice, nombre in enumerate(("L2", "R2")):
            ttk.Label(gatillos, text=nombre, style="Suave.TLabel").grid(row=indice, column=0, sticky="w")
            barra = BarraValor(gatillos, 58)
            barra.grid(row=indice, column=1, padx=4)
            lectura = ttk.Label(gatillos, style="Dato.TLabel", width=10, anchor="e")
            lectura.grid(row=indice, column=2)
            self.gatillos.append((barra, lectura))
        nombres = ("□", "✕", "○", "△", "L1", "R1", "L2", "R2", "SH", "OPT", "L3", "R3", "PS", "PAD")
        insignias = tuple(zip(BOTONES, nombres)) + tuple((direccion, direccion) for direccion in CRUCETA)
        self.insignias = Insignias(digital, insignias)
        self.insignias.grid(row=0, column=1, sticky="e")

        borde, tactil = tarjeta(panel, padding=2)
        borde.grid(row=3, column=0, sticky="ew")
        tactil.columnconfigure(1, weight=1)
        tactil.rowconfigure(2, weight=1)
        self.touchpad = Touchpad(tactil)
        self.touchpad.grid(row=0, column=0, rowspan=3, sticky="w", padx=(0, 10))
        ttk.Label(tactil, text="Panel táctil", style="Marca.TLabel").grid(row=0, column=1, sticky="w")
        self.resumen_entradas = tk.StringVar(panel)
        self.panel_tactil = ttk.Label(tactil, style="Dato.TLabel", wraplength=280)
        self.panel_tactil.grid(row=1, column=1, sticky="w")
        ttk.Label(tactil, textvariable=self.resumen_entradas, style="Suave.TLabel", wraplength=240).grid(
            row=2, column=1, sticky="w",
        )

    def crear_movimiento(self, panel):
        borde, visual = tarjeta(panel)
        borde.grid(row=1, column=0, sticky="ew")
        visual.columnconfigure(1, weight=1)
        self.horizonte = Horizonte(visual)
        self.horizonte.grid(row=0, column=0, rowspan=4, sticky="w", padx=(0, 14))
        ttk.Label(visual, text="Horizonte artificial", style="Marca.TLabel").grid(row=0, column=1, sticky="w")
        self.inclinacion = ttk.Label(visual, style="Dato.TLabel", wraplength=220)
        self.inclinacion.grid(row=1, column=1, sticky="w")
        self.resumen_movimiento = tk.StringVar(panel)
        ttk.Label(visual, textvariable=self.resumen_movimiento, style="Suave.TLabel", wraplength=216).grid(
            row=2, column=1, sticky="w",
        )
        self.tarar = ttk.Button(visual, text="Centrar / Tarar vista", command=self.tarar_vista)
        self.tarar.grid(row=3, column=1, sticky="w", pady=(6, 0))
        self.tarar.state(["disabled"])

        fila = ttk.Frame(panel)
        fila.grid(row=2, column=0, sticky="ew", pady=(9, 0))
        fila.columnconfigure((0, 1), weight=1, uniform="sensores")
        self.telemetria = []
        for columna, nombre in enumerate(("Giroscopio · crudo", "Acelerómetro · crudo")):
            borde, lecturas = tarjeta(fila)
            borde.grid(row=0, column=columna, sticky="ew", padx=(0, 5) if columna == 0 else (5, 0))
            lecturas.columnconfigure(1, weight=1)
            ttk.Label(lecturas, text=nombre, style="Marca.TLabel").grid(
                row=0, column=0, columnspan=3, sticky="w", pady=(0, 6),
            )
            eje_widgets = []
            for i, eje in enumerate("XYZ", start=1):
                ttk.Label(lecturas, text=eje, style="Dato.TLabel").grid(row=i, column=0, sticky="w")
                barra = BarraValor(lecturas, 107, bipolar=True)
                barra.grid(row=i, column=1, padx=6, sticky="ew")
                dato = ttk.Label(lecturas, style="Dato.TLabel", width=7, anchor="e")
                dato.grid(row=i, column=2, sticky="e")
                eje_widgets.append((barra, dato))
            self.telemetria.append(eje_widgets)

    def actualizar_muestra(self, _valor=None):
        brillo = round(self.brillo.get())
        self.porcentaje.set(f"{brillo} %")
        self.codigo_color.configure(text=self.color.upper())
        self.rgb_previo.configure(text="RGB resultante: %d, %d, %d" % self.rgb_actual())
        self.mando_previo.actualizar(self.color, brillo / 100)
        self.slider_brillo.actualizar(self.color)
        self.slider_fuerza.actualizar(self.color)
        self.slider_duracion.actualizar(self.color)
        self.nav[self.vista][0].configure(bg=self.color)
        p = self.paleta
        tinta = texto_sobre(self.color)
        self.estilo.configure("Acento.TButton", background=self.color, foreground=tinta,
                              bordercolor=self.color, lightcolor=self.color, darkcolor=self.color)
        activo = mezclar(self.color, "#FFFFFF", 0.15)
        self.estilo.map("Acento.TButton",
                        background=[("disabled", p["bg_card"]), ("pressed", activo), ("active", activo)],
                        foreground=[("disabled", p["disabled"]), ("active", texto_sobre(activo))],
                        bordercolor=[("disabled", p["border"]), ("active", activo)],
                        lightcolor=[("disabled", p["bg_card"])], darkcolor=[("disabled", p["bg_card"])])
        self.actualizar_motores()

    def actualizar_fuerza(self):
        self.porcentaje_fuerza.set(f"{round(self.fuerza.get())} %")
        self.slider_fuerza.actualizar(self.color)

    def actualizar_duracion(self):
        self.segundos.set(f"{self.duracion.get()} s")
        self.slider_duracion.actualizar(self.color)

    def actualizar_motores(self):
        prueba = self.detener_vibracion is not None and not self.detener_vibracion.is_set()
        for activo, (lienzo, barras) in zip(self.motores_activos, self.indicadores_motor):
            for barra in barras:
                lienzo.itemconfigure(barra, fill=self.color if prueba and activo else self.paleta["border"])

    def rgb_actual(self):
        rgb = tuple(bytes.fromhex(self.color[1:]))
        return rgb_con_brillo(rgb, round(self.brillo.get()))

    def elegir_color(self):
        original = self.color
        indice = self.selector.current()
        pendiente = self.luces_pendientes.get(self.mandos[indice].ruta) if indice >= 0 else None

        def mostrar(color):
            self.color = color
            self.actualizar_muestra()
            self.enviar(guardar=False)

        dialogo = ColorDialog(self.ventana, original, self.paleta, mostrar)
        self.ventana.wait_window(dialogo)
        if self.cerrando:
            return
        if dialogo.resultado is not None:
            self.enviar()
        elif self.color != original or (pendiente and pendiente[2]):
            self.color = original
            self.actualizar_muestra()
            self.enviar(guardar=bool(pendiente and pendiente[2]))

    def actualizar_brillo(self):
        self.actualizar_muestra()
        self.enviar()

    def cambiar_modo(self):
        self.actualizar_conexion()
        self.enviar()

    def usar_preset(self, color, brillo):
        self.color = color
        self.brillo.set(brillo)
        self.actualizar_muestra()
        self.enviar()

    def apagar_luz(self):
        self.brillo.set(0)
        self.actualizar_muestra()
        self.enviar()

    def leer_alias(self):
        datos = leer_configuracion(self.archivo_alias)
        return {ruta: nombre for ruta, nombre in datos.items() if isinstance(nombre, str)}

    def mostrar_mandos(self):
        etiquetas = []
        for mando in self.mandos:
            alias = self.alias.get(mando.ruta.casefold())
            etiquetas.append(replace(mando, nombre=alias).etiqueta if alias else mando.etiqueta)
        self.selector["values"] = [
            f"{etiqueta} · #{i + 1}" if etiquetas.count(etiqueta) > 1 else etiqueta
            for i, etiqueta in enumerate(etiquetas)
        ]

    def poner_alias(self):
        indice = self.selector.current()
        if indice < 0:
            return
        mando = self.mandos[indice]
        ruta = mando.ruta.casefold()
        dialogo = AliasDialog(self.ventana, self.alias.get(ruta, ""), self.paleta)
        self.ventana.wait_window(dialogo)
        nombre = dialogo.resultado
        if nombre is None:
            return
        alias = self.leer_alias()
        if nombre.strip():
            alias[ruta] = nombre.strip()
        else:
            alias.pop(ruta, None)
        try:
            guardar_configuracion(self.archivo_alias, alias)
        except OSError as error:
            messagebox.showerror("Alias del mando", f"No se pudo guardar el alias:\n{error}", parent=self.ventana)
            return
        self.alias = alias
        self.mostrar_mandos()
        self.selector.current(indice)

    def cambiar_mando(self, _evento=None):
        self.offset = (0.0, 0.0)
        self.error_hid = False
        self.cargar_luz_seleccionada()
        self.habilitar_controles(self.ocupado)
        self.activar_monitoreo()

    def cargar_luz_seleccionada(self):
        indice = self.selector.current()
        if indice < 0:
            return
        perfil = self.luces.get(self.mandos[indice].ruta.casefold())
        if perfil is not None:
            self.color = perfil["color"]
            self.brillo.set(perfil["brillo"])
            self.modo.current(perfil["modo"])
            self.actualizar_muestra()

    def programar_busqueda(self):
        self.siguiente_busqueda = self.ventana.after(1500, lambda: self.actualizar(automatica=True))

    def actualizar(self, automatica=False):
        if self.cerrando or self.buscando:
            return
        if self.siguiente_busqueda is not None:
            self.ventana.after_cancel(self.siguiente_busqueda)
            self.siguiente_busqueda = None
        if self.siguiente_operacion is not None or self.ventana.grab_current() is not None:
            self.programar_busqueda()
            return
        if not automatica:
            self.estado.set("Buscando mandos…")
        self.buscando = True
        respuesta = SimpleQueue()

        def buscar():
            try:
                respuesta.put((self.hid.buscar_mandos(), None))
            except OSError as error:
                respuesta.put((None, error))

        def revisar():
            try:
                mandos, error = respuesta.get_nowait()
            except Empty:
                self.siguiente_busqueda = self.ventana.after(40, revisar)
                return
            self.buscando = False
            self.programar_busqueda()
            if self.siguiente_operacion is not None or self.ventana.grab_current() is not None:
                return
            if error is None:
                self.completar_busqueda(mandos, automatica)
            elif not automatica:
                self.estado.set(str(error))

        Thread(target=buscar, daemon=True).start()
        self.siguiente_busqueda = self.ventana.after(40, revisar)

    def completar_busqueda(self, mandos, automatica):
        if automatica and mandos == self.mandos and self.conexion_perdida is None:
            return
        indice = self.selector.current()
        anterior = self.mandos[indice].ruta if indice >= 0 else None
        perdida, self.conexion_perdida = self.conexion_perdida, None
        conectados = {mando.ruta for mando in self.mandos}
        nuevos = [mando for mando in mandos if mando.ruta not in conectados or mando.ruta == perdida]
        actuales = {mando.ruta for mando in mandos}
        self.luces_pendientes = {
            ruta: ajuste for ruta, ajuste in self.luces_pendientes.items() if ruta in actuales
        }
        self.rgb_enviado = {ruta: rgb for ruta, rgb in self.rgb_enviado.items() if ruta in actuales and ruta != perdida}

        if mandos != self.mandos:
            self.mandos = mandos
            self.mostrar_mandos()
            if mandos:
                indice = next((i for i, mando in enumerate(mandos) if mando.ruta == anterior), 0)
                self.selector.current(indice)
            else:
                self.selector.set("")
        if mandos:
            seleccion = mandos[self.selector.current()].ruta
            if seleccion != anterior:
                self.cambiar_mando()
            elif seleccion == perdida or (not automatica and self.error_lectura):
                self.activar_monitoreo()
            if not automatica or seleccion != anterior:
                self.estado.set("Mando listo. Ajusta la luz o elige una prueba.")
        else:
            self.activar_monitoreo()
            self.estado.set("En espera de un mando por Bluetooth o USB.")
        self.habilitar_controles(ocupado=False)
        self.restaurar_luces(nuevos)

    def restaurar_luces(self, mandos):
        envios = []
        for mando in mandos:
            perfil = self.luces.get(mando.ruta.casefold())
            if perfil is not None and mando.ruta not in self.luces_pendientes:
                rgb = rgb_con_brillo(bytes.fromhex(perfil["color"][1:]), perfil["brillo"])
                envios.append((mando, rgb, self.opciones_salida(mando, perfil["modo"])))
        if not envios:
            return

        def restaurar():
            enviados = {}
            for mando, rgb, opciones in envios:
                try:
                    self.hid.cambiar_led(mando, rgb, **opciones)
                except OSError:
                    continue
                enviados[mando.ruta] = rgb
            return enviados

        def completar(enviados):
            self.rgb_enviado.update(enviados)
            if len(enviados) == len(envios):
                self.estado.set("Se envió al mando la iluminación guardada.")
            else:
                self.estado.set("No se pudo restaurar toda la iluminación guardada. Prueba otro modo o color.")

        self.ejecutar(restaurar, completar, "Restaurando la iluminación guardada…")

    def opciones_salida(self, mando, modo=None):
        if modo is None:
            modo = self.modo.current()
        return {
            "compatible": mando.es_bluetooth and modo != 2,
            "canal_control": mando.es_bluetooth and modo == 1,
        }

    def enviar(self, guardar=True):
        indice = self.selector.current()
        if indice < 0:
            return
        mando = self.mandos[indice]
        perfil = {"color": self.color, "brillo": round(self.brillo.get()), "modo": self.modo.current()}
        self.luces_pendientes[mando.ruta] = (mando, perfil, guardar)
        self.programar_luz()

    def programar_luz(self):
        if self.luces_pendientes and self.siguiente_envio_luz is None and not self.cerrando:
            # Conserva el último ajuste durante el arrastre sin llenar la cola HID.
            self.siguiente_envio_luz = self.ventana.after(60, self.enviar_luz_pendiente)

    def enviar_luz_pendiente(self):
        self.siguiente_envio_luz = None
        if not self.luces_pendientes or self.siguiente_operacion is not None:
            return
        ruta = next(iter(self.luces_pendientes))
        mando, perfil, guardar = self.luces_pendientes.pop(ruta)
        rgb = rgb_con_brillo(bytes.fromhex(perfil["color"][1:]), perfil["brillo"])
        opciones = self.opciones_salida(mando, perfil["modo"])

        def completar(_):
            self.rgb_enviado[ruta] = rgb
            if guardar:
                clave = ruta.casefold()
                self.luces[clave] = perfil
                self.guardados_pendientes[clave] = perfil
                if self.siguiente_guardado is not None:
                    self.ventana.after_cancel(self.siguiente_guardado)
                self.siguiente_guardado = self.ventana.after(350, self.guardar_luces)
                self.estado.set("Comando de iluminación enviado al mando.")

        self.ejecutar(
            lambda: self.hid.cambiar_led(mando, rgb, **opciones),
            completar,
            mensaje=None,
        )

    def guardar_luces(self):
        self.siguiente_guardado = None
        if not self.guardados_pendientes:
            return
        datos = leer_configuracion(self.archivo_luces)
        datos.update(self.guardados_pendientes)
        try:
            guardar_configuracion(self.archivo_luces, datos)
        except OSError:
            self.estado.set("Se envió el ajuste, pero no se pudo guardar en la PC.")
        else:
            self.guardados_pendientes.clear()

    def vibrar(self, derecho, izquierdo):
        indice = self.selector.current()
        if indice < 0 or self.siguiente_operacion is not None:
            return
        mando = self.mandos[indice]
        fuerza = round(self.fuerza.get() * 255 / 100)
        duracion = self.duracion.get()
        motores = (fuerza if derecho else 0, fuerza if izquierdo else 0)
        opciones = self.opciones_salida(mando)
        rgb = self.rgb_enviado.get(mando.ruta, self.rgb_actual()) if opciones["compatible"] else None
        detener = self.detener_vibracion = Event()
        self.motores_activos = (izquierdo, derecho)

        def completar(_):
            if rgb is not None:
                self.rgb_enviado[mando.ruta] = rgb
            self.estado.set("Prueba terminada. Si no vibró, prueba otro modo Bluetooth o conecta por USB.")

        self.ejecutar(
            lambda: self.hid.probar_vibracion(mando, motores, detener, duracion=duracion, rgb=rgb, **opciones),
            completar, f"Probando la vibración durante {duracion} s…",
        )

    def parar_vibracion(self):
        if self.detener_vibracion is not None:
            self.detener_vibracion.set()
            self.parar.state(["disabled"])
            self.actualizar_motores()

    def cerrar(self):
        self.cerrando = True
        self.detener_monitoreo()
        if self.siguiente_busqueda is not None:
            self.ventana.after_cancel(self.siguiente_busqueda)
            self.siguiente_busqueda = None
        if self.siguiente_envio_luz is not None:
            self.ventana.after_cancel(self.siguiente_envio_luz)
            self.siguiente_envio_luz = None
        if self.detener_vibracion is not None:
            self.parar_vibracion()
        if self.siguiente_operacion is None:
            self.finalizar_cierre()

    def finalizar_cierre(self):
        if self.luces_pendientes:
            self.enviar_luz_pendiente()
            return
        if self.siguiente_guardado is not None:
            self.ventana.after_cancel(self.siguiente_guardado)
        self.guardar_luces()
        self.ventana.destroy()

    def detener_monitoreo(self):
        if self.detener_lectura is not None:
            self.detener_lectura.set()
            self.detener_lectura = None
        if self.siguiente_lectura is not None:
            self.ventana.after_cancel(self.siguiente_lectura)
            self.siguiente_lectura = None

    def activar_monitoreo(self):
        self.detener_monitoreo()
        self.ultima_lectura = None
        self.error_lectura = None
        self.bateria.actualizar(None, False)
        self.presentar_lectura()
        indice = self.selector.current()
        if indice < 0:
            return
        mando = self.mandos[indice]
        detener = self.detener_lectura = Event()
        lecturas = deque(maxlen=1)

        def trabajar():
            try:
                self.hid.monitorear(mando, detener, lecturas.append)
            except OSError as error:
                lecturas.append(error)

        def revisar():
            self.siguiente_lectura = None
            if detener.is_set():
                return
            if lecturas:
                lectura = lecturas.pop()
                if isinstance(lectura, OSError):
                    if self.ultima_lectura is not None:
                        self.conexion_perdida = mando.ruta
                    self.ultima_lectura = None
                    self.error_lectura = f"No se pudo leer el mando: {lectura}"
                    self.bateria.actualizar(None, False)
                    self.presentar_lectura()
                    self.error_hid = True
                    self.actualizar_conexion()
                    return
                if self.error_hid:
                    self.error_hid = False
                    self.actualizar_conexion()
                # Un solo lector alimenta la cabecera y la vista de diagnóstico visible.
                self.ultima_lectura = lectura
                self.bateria.actualizar(lectura.bateria, lectura.cargando)
                self.presentar_lectura()
            self.siguiente_lectura = self.ventana.after(40, revisar)

        Thread(target=trabajar, daemon=True).start()
        self.siguiente_lectura = self.ventana.after(40, revisar)

    def presentar_lectura(self):
        if self.vista == "Entradas":
            self.mostrar_entradas(self.ultima_lectura)
            resumen = self.resumen_entradas
        elif self.vista == "Movimiento":
            self.mostrar_movimiento(self.ultima_lectura)
            resumen = self.resumen_movimiento
        else:
            return
        if self.error_lectura:
            resumen.set(self.error_lectura)
        elif self.selector.current() < 0:
            resumen.set("Conecta un mando y pulsa Actualizar.")

    def mostrar_entradas(self, estado):
        for i, (radar, dato) in enumerate(self.sticks):
            xy = estado.ejes[i * 2:i * 2 + 2] if estado else None
            radar.actualizar(xy, self.color)
            dato.configure(text=f"X: {xy[0]:3}  |  Y: {xy[1]:3}" if xy else "X: —  |  Y: —")
        for i, (barra, lectura) in enumerate(self.gatillos):
            valor = estado.gatillos[i] if estado else None
            barra.actualizar(valor / 255 if valor is not None else None, self.color)
            lectura.configure(text=f"{valor:3} · {valor / 255:.0%}" if valor is not None else "—")
        pulsados = set(estado.botones) | {estado.cruceta} if estado else set()
        self.insignias.actualizar(pulsados, self.color)
        contactos = estado.contactos if estado else ()
        self.touchpad.actualizar(contactos, self.color)
        texto = " · ".join(f"({x}, {y})" for x, y in contactos)
        self.panel_tactil.configure(text=texto or (
            "Sin contacto" if estado and estado.giroscopio is not None else "Sin datos del panel táctil"
        ))
        self.resumen_entradas.set(
            "Zona muerta de referencia: 10 %" if estado else "Esperando datos del mando…",
        )

    def mostrar_movimiento(self, estado):
        gyro = estado.giroscopio if estado else None
        accel = estado.acelerometro if estado else None
        for widgets, ejes, escala in zip(self.telemetria, (gyro, accel), (4000, 8192)):
            for i, (barra, dato) in enumerate(widgets):
                valor = ejes[i] if ejes is not None else None
                barra.actualizar(valor / escala if valor is not None else None, self.color)
                dato.configure(text=f"{valor:+d}" if valor is not None else "—")
        self.angulos = None
        if accel and any(accel):
            x, y, z = accel
            self.angulos = (math.degrees(math.atan2(-z, math.hypot(x, y))),
                            math.degrees(math.atan2(x, y)))
        self.tarar.state(["!disabled" if self.angulos is not None and not self.ocupado else "disabled"])
        if not estado:
            mensaje = "Esperando datos del mando…"
        elif gyro is None:
            mensaje = "El mando solo envía datos básicos por Bluetooth. Conecta por cable USB para leer sensores."
        elif self.angulos is None:
            mensaje = "El acelerómetro no ofrece una inclinación útil."
        else:
            mensaje = "Inclina el mando para mover el horizonte. Los ángulos son aproximados."
        self.resumen_movimiento.set(mensaje)
        self.actualizar_horizonte()

    def actualizar_horizonte(self):
        relativo = None
        if self.angulos is not None:
            relativo = tuple((angulo - cero + 180) % 360 - 180
                             for angulo, cero in zip(self.angulos, self.offset))
        self.horizonte.actualizar(relativo, self.color)
        self.inclinacion.configure(
            text=f"Pitch {relativo[0]:+.1f}°\nRoll  {relativo[1]:+.1f}°" if relativo else "Pitch —\nRoll  —",
        )

    def tarar_vista(self):
        if self.angulos is not None:
            self.offset = self.angulos
            self.actualizar_horizonte()

    def actualizar_conexion(self):
        indice = self.selector.current()
        if indice < 0:
            nombre, rol, modo = "Sin mando", "text_secondary", ""
        elif self.mandos[indice].es_bluetooth:
            nombre = "Bluetooth"
            rol = "success_text" if self.modo.current() == 2 else "warning_text"
            modo = ("BT · Genéricos", "BT · Canal de control", "BT · Estándar DS4")[self.modo.current()]
        else:
            nombre, rol, modo = "USB", "success_text", ""
        self.badge.itemconfigure(self.badge_texto, text=f"● {nombre}",
                                 fill=self.paleta["error_text" if self.error_hid else rol])
        self.modo_activo.set(modo)

    def habilitar_controles(self, ocupado):
        self.ocupado = ocupado
        self.buscar.state(["disabled" if ocupado else "!disabled"])
        disponible = bool(self.mandos) and not ocupado
        self.selector.configure(state="readonly" if disponible else "disabled")
        indice = self.selector.current()
        bluetooth = disponible and indice >= 0 and self.mandos[indice].es_bluetooth
        self.modo.configure(state="readonly" if bluetooth else "disabled")
        for boton in (self.elegir, self.apagar, self.renombrar):
            boton.state(["!disabled" if disponible else "disabled"])
        for boton in self.pruebas:
            boton.state(["!disabled" if disponible and self.siguiente_operacion is None else "disabled"])
        for preset in self.presets:
            preset.disponible(disponible)
        for slider in (self.slider_fuerza, self.slider_duracion):
            slider.configure(state="normal" if disponible else "disabled", takefocus=disponible)
            slider.actualizar()
        self.parar.state(["!disabled" if self.detener_vibracion is not None else "disabled"])
        puede_tarar = disponible and self.vista == "Movimiento" and self.angulos is not None
        self.tarar.state(["!disabled" if puede_tarar else "disabled"])
        self.actualizar_motores()
        self.actualizar_conexion()

    def ejecutar(self, operacion, al_terminar, mensaje):
        respuesta = SimpleQueue()

        def trabajar():
            try:
                respuesta.put((operacion(), None))
            except OSError as error:
                respuesta.put((None, error))

        def revisar():
            self.siguiente_operacion = None
            try:
                resultado, error = respuesta.get_nowait()
            except Empty:
                self.siguiente_operacion = self.ventana.after(40, revisar)
                return
            self.detener_vibracion = None
            if error is None:
                self.error_hid = False
                al_terminar(resultado)
            else:
                self.error_hid = True
                self.estado.set(f"{error} Si el mando se desconectó, pulsa Actualizar.")
            if self.cerrando:
                self.finalizar_cierre()
            else:
                self.habilitar_controles(ocupado=False)
                self.programar_luz()

        if mensaje is not None:
            self.estado.set(mensaje)
            self.habilitar_controles(ocupado=True)
        else:
            for boton in self.pruebas:
                boton.state(["disabled"])
        Thread(target=trabajar, daemon=True).start()
        self.siguiente_operacion = self.ventana.after(40, revisar)


if __name__ == "__main__":
    ventana = tk.Tk()
    VentanaLuz(ventana, HIDWindows())
    ventana.mainloop()
