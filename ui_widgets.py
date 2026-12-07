"""Componentes visuales del panel de diagnóstico."""

import math
import re
import tkinter as tk
from colorsys import hsv_to_rgb, rgb_to_hsv
from tkinter import ttk

THEMES = {
    "dark": {
        "bg_main": "#121418", "bg_card": "#1B1F26", "bg_input": "#242933",
        "border": "#2A303C", "text_primary": "#F3F4F6", "text_secondary": "#9CA3AF",
        "canvas_bg": "#15181E", "data": "#E5E7EB", "hover": "#343B48",
        "contour": "#495364", "detail": "#657084", "disabled": "#8590A1",
        "danger_bg": "#582B31", "danger_hover": "#79343D", "danger_text": "#FFE4E6",
        "success_text": "#10B981", "warning_text": "#F59E0B", "error_text": "#EF4444",
    },
    "light": {
        "bg_main": "#F3F4F6", "bg_card": "#FFFFFF", "bg_input": "#E5E7EB",
        "border": "#D1D5DB", "text_primary": "#111827", "text_secondary": "#4B5563",
        "canvas_bg": "#F9FAFB", "data": "#1F2937", "hover": "#DDE3EB",
        "contour": "#94A3B8", "detail": "#64748B", "disabled": "#667085",
        "danger_bg": "#FEE2E2", "danger_hover": "#FECACA", "danger_text": "#991B1B",
        "success_text": "#047857", "warning_text": "#92400E", "error_text": "#B91C1C",
    },
}
VERDE = "#10B981"
AMBAR = "#F59E0B"
ROJO = "#EF4444"
MONO = ("Consolas", 10)


def mezclar(base, color, factor):
    a = bytes.fromhex(base[1:])
    b = bytes.fromhex(color[1:])
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * factor) for x, y in zip(a, b))


def texto_sobre(color):
    r, g, b = bytes.fromhex(color[1:])
    return "#121418" if (299 * r + 587 * g + 114 * b) / 1000 > 140 else "#FFFFFF"


def tema(estilo, paleta):
    estilo.theme_use("clam")
    fondo, tarjeta, entrada, borde = (paleta[k] for k in ("bg_main", "bg_card", "bg_input", "border"))
    texto, secundario, dato = (paleta[k] for k in ("text_primary", "text_secondary", "data"))
    estilo.configure(".", background=fondo, foreground=texto, font=("Segoe UI", 10))
    estilo.configure("Panel.TLabel", background=tarjeta)
    estilo.configure("Suave.TLabel", background=tarjeta, foreground=secundario, font=("Segoe UI", 9))
    estilo.configure("Dato.TLabel", background=tarjeta, foreground=dato, font=MONO)
    estilo.configure("Numero.TLabel", background=tarjeta, foreground=dato, font=("Consolas", 19, "bold"))
    estilo.configure("Titulo.TLabel", font=("Segoe UI", 16, "bold"))
    estilo.configure("Marca.TLabel", background=tarjeta, font=("Segoe UI", 11, "bold"))
    estilo.configure("Pie.TLabel", foreground=secundario, font=("Segoe UI", 9))
    estilo.configure("Lateral.TLabel", background=tarjeta, foreground=secundario, font=("Segoe UI", 9))
    estilo.configure("TButton", background=entrada, bordercolor=borde, lightcolor=entrada,
                     darkcolor=entrada, focuscolor=secundario, padding=(10, 6))
    estilo.map("TButton", background=[("disabled", tarjeta), ("pressed", borde), ("active", paleta["hover"])],
               foreground=[("disabled", paleta["disabled"])])
    estilo.configure("Detener.TButton", background=paleta["danger_bg"], foreground=paleta["danger_text"])
    estilo.map("Detener.TButton", background=[("disabled", tarjeta), ("active", paleta["danger_hover"])])
    estilo.configure("Nav.TButton", anchor="w", background=tarjeta, bordercolor=tarjeta,
                     lightcolor=tarjeta, darkcolor=tarjeta, padding=(12, 9))
    estilo.configure("NavActiva.TButton", anchor="w", background=entrada, foreground=texto,
                     bordercolor=entrada, lightcolor=entrada, darkcolor=entrada, padding=(12, 9))
    estilo.configure("Cabecera.TButton", font=("Segoe UI", 9), padding=(7, 7))


class MarcoTema(tk.Frame):
    def __init__(self, padre, fondo="bg_card", borde=False, **opciones):
        self.fondo = fondo
        self.con_borde = borde
        oscuro = THEMES["dark"]
        super().__init__(padre, bg=oscuro[fondo], highlightbackground=oscuro["border"],
                         highlightcolor=oscuro["border"], highlightthickness=int(borde), **opciones)

    def aplicar_tema(self, paleta):
        self.configure(bg=paleta[self.fondo])
        if self.con_borde:
            self.configure(highlightbackground=paleta["border"], highlightcolor=paleta["border"])


def tarjeta(padre, padding=16):
    borde = MarcoTema(padre, borde=True)
    panel = MarcoTema(borde, padx=padding, pady=padding)
    panel.pack(fill="both", expand=True)
    return borde, panel


class Lienzo(tk.Canvas):
    def __init__(self, padre, ancho, alto, **opciones):
        self.paleta = THEMES["dark"]
        self.colores = {}
        super().__init__(padre, width=ancho, height=alto, bg=self.paleta["bg_card"],
                         highlightthickness=0, **opciones)

    def tematizar(self, item, **roles):
        self.colores[item] = roles
        self.itemconfigure(item, **{opcion: self.paleta[rol] for opcion, rol in roles.items()})
        return item

    def aplicar_tema(self, paleta):
        self.paleta = paleta
        self.configure(bg=paleta["bg_card"])
        for item, roles in self.colores.items():
            self.itemconfigure(item, **{opcion: paleta[rol] for opcion, rol in roles.items()})


class CustomDropdown(tk.Frame):
    def __init__(self, padre, values=(), command=None, acento=None):
        super().__init__(padre, width=110, height=34, highlightthickness=1, takefocus=True)
        self.valores = tuple(values)
        self.command = command
        self.acento = acento
        self.indice = -1
        self.deshabilitado = False
        self.popup = None
        self.vinculos = []
        self.revision_foco = None
        self.pack_propagate(False)
        self.flecha = tk.Label(self, text="▾", bd=0, font=("Segoe UI", 10))
        self.flecha.pack(side="right", padx=(4, 9))
        self.rotulo = tk.Label(self, anchor="w", bd=0, font=("Segoe UI", 10))
        self.rotulo.pack(side="left", padx=(10, 0), fill="both", expand=True)
        for zona in (self, self.rotulo, self.flecha):
            zona.bind("<Button-1>", self.alternar)
        for tecla in ("<space>", "<Return>", "<Down>", "<Alt-Down>"):
            self.bind(tecla, self.alternar)
        self.bind("<Destroy>", lambda _: self.cerrar())
        self.aplicar_tema(THEMES["dark"])

    def configure(self, cnf=None, **opciones):
        if isinstance(cnf, dict):
            opciones = {**cnf, **opciones}
            cnf = None
        if "values" in opciones:
            actual = self.get()
            self.cerrar()
            self.valores = tuple(opciones.pop("values"))
            self.set(actual)
        if "state" in opciones:
            deshabilitado = opciones.pop("state") == "disabled"
            if self.deshabilitado != deshabilitado:
                self.deshabilitado = deshabilitado
                self.aplicar_tema(self.paleta)
        return super().configure(cnf, **opciones)

    def current(self, indice=None):
        if indice is None:
            return self.indice
        if not -1 <= indice < len(self.valores):
            raise IndexError("Opción fuera del menú.")
        self.indice = indice
        self.rotulo.configure(text=self.get() or "Seleccionar…")

    def get(self):
        return self.valores[self.indice] if self.indice >= 0 else ""

    def set(self, valor):
        self.current(self.valores.index(valor) if valor in self.valores else -1)

    def aplicar_tema(self, paleta):
        self.cerrar()
        self.paleta = paleta
        fondo = paleta["bg_card"] if self.deshabilitado else paleta["bg_input"]
        tinta = paleta["disabled"] if self.deshabilitado else paleta["text_primary"]
        super().configure(bg=fondo, highlightbackground=paleta["border"], highlightcolor=paleta["contour"],
                          cursor="" if self.deshabilitado else "hand2", takefocus=not self.deshabilitado)
        for etiqueta in (self.rotulo, self.flecha):
            etiqueta.configure(bg=fondo, fg=tinta)
        self.rotulo.configure(text=self.get() or "Seleccionar…")

    def alternar(self, _evento=None):
        if self.popup is not None:
            self.cerrar(devolver_foco=True)
        elif not self.deshabilitado and self.valores:
            self.abrir()
        return "break"

    def abrir(self):
        p = self.paleta
        popup = self.popup = tk.Toplevel(self)
        popup.withdraw()
        popup.overrideredirect(True)
        popup.transient(self.winfo_toplevel())
        popup.configure(bg=p["border"], padx=1, pady=1)
        ancho = max(1, self.winfo_width())
        lienzo = self.lista = tk.Canvas(popup, bg=p["bg_card"], bd=0, highlightthickness=0)
        lienzo.pack(fill="both", expand=True)
        opciones = tk.Frame(lienzo, bg=p["bg_card"])
        lienzo.create_window(0, 0, anchor="nw", width=ancho - 2, window=opciones)
        self.filas = []
        for i, valor in enumerate(self.valores):
            prefijo = "✓" if i == self.indice else " "
            fila = tk.Label(opciones, text=f"{prefijo}    {valor}", anchor="w", padx=10, pady=8,
                            bd=0, font=("Segoe UI", 10), cursor="hand2")
            fila.pack(fill="x")
            fila.bind("<Enter>", lambda _, n=i: self.resaltar(n))
            fila.bind("<ButtonRelease-1>", lambda _, n=i: self.elegir(n))
            self.filas.append(fila)
        self.resaltado = -1
        self.alto_fila = self.filas[0].winfo_reqheight()
        total = self.alto_fila * len(self.filas)
        alto = min(total, self.alto_fila * 7)
        lienzo.configure(width=ancho - 2, height=alto, scrollregion=(0, 0, ancho - 2, total),
                         yscrollincrement=self.alto_fila)
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        if y + alto + 2 > self.winfo_screenheight():
            y = max(0, self.winfo_rooty() - alto - 2)
        popup.geometry(f"{ancho}x{alto + 2}{x:+d}{y:+d}")
        self.resaltar(max(0, self.indice), ver=True)
        popup.bind("<Escape>", lambda _: self.cerrar(devolver_foco=True))
        popup.bind("<Return>", lambda _: self.elegir(self.resaltado))
        popup.bind("<space>", lambda _: self.elegir(self.resaltado))
        popup.bind("<Up>", lambda _: self.resaltar(self.resaltado - 1, ver=True))
        popup.bind("<Down>", lambda _: self.resaltar(self.resaltado + 1, ver=True))
        popup.bind("<Home>", lambda _: self.resaltar(0, ver=True))
        popup.bind("<End>", lambda _: self.resaltar(len(self.filas) - 1, ver=True))
        popup.bind("<Tab>", lambda e: self.salir_con_tab(bool(e.state & 1)))
        popup.bind("<MouseWheel>", lambda e: lienzo.yview_scroll(-int(e.delta / 120), "units"))
        popup.bind("<FocusOut>", self.al_perder_foco)
        raiz = self.winfo_toplevel()
        self.vinculos = [
            ("<ButtonPress-1>", raiz.bind("<ButtonPress-1>", self.clic_fuera, add="+")),
            ("<Configure>", raiz.bind("<Configure>", self.mover_ventana, add="+")),
        ]
        popup.deiconify()
        popup.lift()
        popup.focus_force()

    def resaltar(self, indice, ver=False):
        self.resaltado = max(0, min(len(self.filas) - 1, indice))
        p = self.paleta
        tono = mezclar(p["bg_card"], self.acento(), 0.20) if self.acento else p["hover"]
        for i, fila in enumerate(self.filas):
            fondo = tono if i == self.resaltado else p["bg_input"] if i == self.indice else p["bg_card"]
            fila.configure(bg=fondo, fg=p["text_primary"])
        if ver:
            inicio, fin = self.lista.yview()
            total = len(self.filas)
            if self.resaltado / total < inicio:
                self.lista.yview_moveto(self.resaltado / total)
            elif (self.resaltado + 1) / total > fin:
                visibles = int(self.lista.cget("height")) // self.alto_fila
                self.lista.yview_moveto(max(0, self.resaltado - visibles + 1) / total)
        return "break"

    def clic_fuera(self, evento):
        if evento.widget not in (self, self.flecha, self.rotulo):
            self.cerrar()

    def mover_ventana(self, evento):
        if evento.widget is self.winfo_toplevel():
            self.cerrar()

    def comprobar_foco(self):
        self.revision_foco = None
        if self.popup is not None and self.focus_get() != self.popup:
            self.cerrar()

    def al_perder_foco(self, _evento):
        if self.popup is not None and self.revision_foco is None:
            self.revision_foco = self.after_idle(self.comprobar_foco)

    def salir_con_tab(self, atras):
        vecino = self.tk_focusPrev() if atras else self.tk_focusNext()
        self.cerrar()
        if vecino:
            vecino.focus_set()
        return "break"

    def elegir(self, indice):
        if self.popup is not None:
            anterior = self.indice
            self.current(indice)
            self.cerrar(devolver_foco=True)
            if self.command is not None and indice != anterior:
                self.command()
        return "break"

    def cerrar(self, devolver_foco=False):
        if self.popup is not None:
            popup, self.popup = self.popup, None
            if self.revision_foco is not None:
                self.after_cancel(self.revision_foco)
                self.revision_foco = None
            raiz = self.winfo_toplevel()
            for evento, vinculo in self.vinculos:
                raiz.unbind(evento, vinculo)
            self.vinculos.clear()
            if popup.winfo_exists():
                popup.destroy()
            if devolver_foco:
                self.focus_set()
        return "break"


class AliasDialog(tk.Toplevel):
    def __init__(self, padre, nombre, paleta):
        super().__init__(padre, bg=paleta["bg_card"], padx=20, pady=20)
        self.resultado = None
        self.withdraw()
        self.title("Alias del mando")
        self.transient(padre)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.columnconfigure(0, weight=1)
        ttk.Label(self, text="Alias del mando", style="Marca.TLabel",
                  font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Nombre personalizado en esta aplicación. Déjalo vacío para restaurar el nombre original.",
                  style="Suave.TLabel", wraplength=340, justify="left").grid(row=1, column=0, sticky="w", pady=(5, 12))
        self.entrada = tk.Entry(self, width=36, bg=paleta["bg_input"], fg=paleta["text_primary"],
                                insertbackground=paleta["text_primary"], selectbackground=paleta["contour"],
                                selectforeground=texto_sobre(paleta["contour"]), font=("Segoe UI", 11),
                                relief="flat", highlightthickness=1, highlightbackground=paleta["border"],
                                highlightcolor=paleta["contour"])
        self.entrada.grid(row=2, column=0, sticky="ew", ipady=6)
        self.entrada.insert(0, nombre)
        self.entrada.selection_range(0, "end")
        botones = tk.Frame(self, bg=paleta["bg_card"])
        botones.grid(row=3, column=0, sticky="e", pady=(14, 0))
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botones, text="Guardar alias", style="Acento.TButton", command=self.guardar).pack(side="left")
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self.guardar())
        self.update_idletasks()
        x = padre.winfo_rootx() + (padre.winfo_width() - self.winfo_reqwidth()) // 2
        y = padre.winfo_rooty() + (padre.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"{max(0, x):+d}{max(0, y):+d}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self.entrada.focus_set()

    def guardar(self):
        self.resultado = self.entrada.get()
        self.destroy()


class ColorDialog(tk.Toplevel):
    ANCHO, ALTO = 240, 152

    def __init__(self, padre, color, paleta, cambio):
        super().__init__(padre, bg=paleta["bg_card"], padx=18, pady=16)
        self.withdraw()
        self.title("Color de la barra LED")
        self.transient(padre)
        self.resizable(False, False)
        self.resultado = None
        self.cambio = cambio
        self.color = color
        self.hue, self.saturacion, self.valor = rgb_to_hsv(*(v / 255 for v in bytes.fromhex(color[1:])))
        self.hue_dibujado = None
        self.editando = False
        self.valido = True

        ttk.Label(self, text="Color de la barra LED", style="Marca.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w",
        )
        ttk.Label(self, text="Elige en la paleta o escribe un color en RGB o HEX.",
                  style="Suave.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 12))
        self.plano = tk.Canvas(self, width=self.ANCHO, height=self.ALTO, bg=paleta["canvas_bg"],
                               highlightthickness=0, cursor="crosshair")
        self.plano.grid(row=2, column=0, sticky="nw", padx=(0, 15))
        self.imagen_plano = self.plano.create_image(0, 0, anchor="nw")
        self.cursor_plano = self.plano.create_oval(0, 0, 0, 0, outline="#FFFFFF", width=2)
        self.banda = tk.Canvas(self, width=self.ANCHO, height=18, highlightthickness=0, cursor="crosshair")
        self.banda.grid(row=3, column=0, sticky="w", pady=(8, 0))
        for x in range(0, self.ANCHO, 3):
            tinta = self.hexadecimal(hsv_to_rgb(x / self.ANCHO, 1, 1))
            self.banda.create_rectangle(x, 0, x + 3, 18, fill=tinta, outline="")
        self.cursor_banda = self.banda.create_rectangle(0, 1, 0, 17, outline="#FFFFFF", width=2)
        for evento in ("<Button-1>", "<B1-Motion>"):
            self.plano.bind(evento, self.elegir_saturacion)
            self.banda.bind(evento, self.elegir_tono)

        datos = tk.Frame(self, bg=paleta["bg_card"])
        datos.grid(row=2, column=1, rowspan=2, sticky="nsew")
        self.muestra = tk.Label(datos, width=17, height=2, font=MONO)
        self.muestra.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        self.entradas_rgb = [tk.StringVar(self) for _ in range(3)]
        for i, (nombre, valor) in enumerate(zip("RGB", self.entradas_rgb)):
            ttk.Label(datos, text=nombre, style="Suave.TLabel").grid(row=1, column=i, sticky="w")
            entrada = self.crear_entrada(datos, valor, 4, paleta)
            entrada.grid(row=2, column=i, sticky="ew", padx=(0, 5))
            valor.trace_add("write", self.editar_rgb)
        self.entrada_hex = tk.StringVar(self)
        ttk.Label(datos, text="HEX", style="Suave.TLabel").grid(row=3, column=0, sticky="w", pady=(8, 0))
        hex_widget = self.crear_entrada(datos, self.entrada_hex, 11, paleta)
        hex_widget.grid(row=4, column=0, columnspan=3, sticky="ew", padx=(0, 5))
        self.entrada_hex.trace_add("write", self.editar_hex)
        self.aviso = ttk.Label(datos, style="Suave.TLabel", wraplength=155)
        self.aviso.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))

        botones = tk.Frame(self, bg=paleta["bg_card"])
        botones.grid(row=4, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botones, text="Aceptar color", style="Acento.TButton", command=self.aceptar).pack(side="left")
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self.aceptar())
        self.actualizar(color)
        self.update_idletasks()
        x = padre.winfo_rootx() + (padre.winfo_width() - self.winfo_reqwidth()) // 2
        y = padre.winfo_rooty() + (padre.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"{max(0, x):+d}{max(0, y):+d}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        hex_widget.focus_set()
        hex_widget.selection_range(0, "end")

    @staticmethod
    def crear_entrada(padre, variable, ancho, paleta):
        return tk.Entry(padre, textvariable=variable, width=ancho, bg=paleta["bg_input"],
                        fg=paleta["text_primary"], insertbackground=paleta["text_primary"], font=MONO,
                        relief="flat", highlightthickness=1, highlightbackground=paleta["border"],
                        highlightcolor=paleta["contour"])

    @staticmethod
    def hexadecimal(rgb):
        return "#%02x%02x%02x" % tuple(round(v * 255) for v in rgb)

    def elegir_saturacion(self, evento):
        self.saturacion = min(1, max(0, evento.x / (self.ANCHO - 1)))
        self.valor = 1 - min(1, max(0, evento.y / (self.ALTO - 1)))
        self.actualizar(self.hexadecimal(hsv_to_rgb(self.hue, self.saturacion, self.valor)))

    def elegir_tono(self, evento):
        self.hue = min(self.ANCHO - 1, max(0, evento.x)) / self.ANCHO
        self.actualizar(self.hexadecimal(hsv_to_rgb(self.hue, self.saturacion, self.valor)))

    def editar_rgb(self, *_):
        if self.editando:
            return
        valores = [campo.get().strip() for campo in self.entradas_rgb]
        self.valido = all(re.fullmatch(r"[0-9]{1,3}", dato) and int(dato) <= 255 for dato in valores)
        if self.valido:
            self.desde_texto("#%02x%02x%02x" % tuple(map(int, valores)), "rgb")
        else:
            self.aviso.configure(text="RGB: escribe valores de 0 a 255.")

    def editar_hex(self, *_):
        if self.editando:
            return
        texto = self.entrada_hex.get().strip()
        self.valido = bool(re.fullmatch(r"#?[0-9a-fA-F]{6}", texto))
        if self.valido:
            self.desde_texto("#" + texto.lstrip("#").lower(), "hex")
        else:
            self.aviso.configure(text="HEX: escribe seis dígitos, por ejemplo FF0000.")

    def desde_texto(self, color, origen):
        hue, self.saturacion, self.valor = rgb_to_hsv(*(v / 255 for v in bytes.fromhex(color[1:])))
        if self.saturacion:
            self.hue = hue
        self.actualizar(color, origen)

    def actualizar(self, color, origen=None):
        anterior, self.color = self.color, color
        self.valido = True
        self.aviso.configure(text="")
        self.editando = True
        if origen != "hex":
            self.entrada_hex.set(color.upper())
        if origen != "rgb":
            for campo, valor in zip(self.entradas_rgb, bytes.fromhex(color[1:])):
                campo.set(str(valor))
        self.editando = False
        self.muestra.configure(bg=color, fg=texto_sobre(color), text=color.upper())
        if self.hue != self.hue_dibujado:
            self.dibujar_plano()
        x = self.saturacion * (self.ANCHO - 1)
        y = (1 - self.valor) * (self.ALTO - 1)
        self.plano.coords(self.cursor_plano, x - 5, y - 5, x + 5, y + 5)
        self.plano.itemconfigure(self.cursor_plano, outline=texto_sobre(color))
        tono = min(self.ANCHO - 3, max(3, self.hue * self.ANCHO))
        self.banda.coords(self.cursor_banda, tono - 3, 1, tono + 3, 17)
        if color != anterior:
            self.cambio(color)

    def dibujar_plano(self):
        ancho, alto = self.ANCHO // 2, self.ALTO // 2
        columnas = [hsv_to_rgb(self.hue, x / (ancho - 1), 1) for x in range(ancho)]
        filas = []
        for y in range(alto):
            valor = 1 - y / (alto - 1)
            filas.append("{" + " ".join(self.hexadecimal(canal * valor for canal in rgb)
                                        for rgb in columnas) + "}")
        base = tk.PhotoImage(master=self, width=ancho, height=alto)
        base.put(" ".join(filas))
        self.gradiente = base.zoom(2)
        self.plano.itemconfigure(self.imagen_plano, image=self.gradiente)
        self.hue_dibujado = self.hue

    def aceptar(self):
        if self.valido:
            self.resultado = self.color
            self.destroy()


class Bateria(MarcoTema):
    def __init__(self, padre):
        super().__init__(padre)
        self.icono = Lienzo(self, 24, 12)
        self.icono.pack(side="left", padx=(0, 3))
        self.contorno = self.icono.create_rectangle(1, 1, 20, 11)
        self.terminal = self.icono.create_rectangle(21, 4, 23, 8, outline="")
        self.carga = self.icono.create_rectangle(3, 3, 3, 9, outline="")
        self.texto = tk.Label(self, text="N/D", font=("Segoe UI", 9), bd=0, width=6, anchor="w")
        self.texto.pack(side="left")
        self.valor = (None, False)
        self.aplicar_tema(THEMES["dark"])

    def aplicar_tema(self, paleta):
        super().aplicar_tema(paleta)
        self.paleta = paleta
        self.icono.aplicar_tema(paleta)
        self.dibujar()

    def actualizar(self, porcentaje, cargando):
        if self.valor != (porcentaje, cargando):
            self.valor = porcentaje, cargando
            self.dibujar()

    def dibujar(self):
        porcentaje, cargando = self.valor
        p = self.paleta
        if porcentaje is None:
            color, tinta, texto = p["text_secondary"], p["text_secondary"], "N/D"
        else:
            if cargando or porcentaje > 30:
                color, tinta = VERDE, p["success_text"]
            elif porcentaje >= 15:
                color, tinta = AMBAR, p["warning_text"]
            else:
                color, tinta = ROJO, p["error_text"]
            texto = f"⚡ {porcentaje}%" if cargando else f"{porcentaje}%"
        self.icono.itemconfigure(self.contorno, outline=tinta)
        self.icono.itemconfigure(self.terminal, fill=tinta)
        self.icono.coords(self.carga, 3, 3, 3 + round((porcentaje or 0) * 0.16), 9)
        self.icono.itemconfigure(self.carga, fill=color, state="normal" if porcentaje else "hidden")
        self.texto.configure(text=texto, bg=p["bg_card"], fg=tinta)


class SliderAcento(Lienzo):
    def __init__(self, padre, variable, minimo, cambiar, maximo=100):
        super().__init__(padre, 135, 24, takefocus=True, cursor="hand2")
        self.variable = variable
        self.minimo = minimo
        self.maximo = maximo
        self.cambiar = cambiar
        self.color = AMBAR
        self.pista = self.tematizar(self.create_line(0, 0, 0, 0, width=5, capstyle="round"), fill="border")
        self.relleno = self.create_line(0, 0, 0, 0, width=5, capstyle="round")
        self.punto = self.create_oval(0, 0, 0, 0, outline="")
        self.bind("<Configure>", lambda _: self.actualizar())
        self.bind("<Button-1>", self.arrastrar)
        self.bind("<B1-Motion>", self.arrastrar)
        self.bind("<FocusIn>", lambda _: self.actualizar())
        self.bind("<FocusOut>", lambda _: self.actualizar())
        self.bind("<Left>", lambda _: self.ajustar(self.variable.get() - 1))
        self.bind("<Right>", lambda _: self.ajustar(self.variable.get() + 1))
        self.bind("<Home>", lambda _: self.ajustar(self.minimo))
        self.bind("<End>", lambda _: self.ajustar(self.maximo))

    def ajustar(self, valor):
        if self.cget("state") != "disabled":
            self.variable.set(round(max(self.minimo, min(self.maximo, valor))))
            self.cambiar()
        return "break"

    def arrastrar(self, evento):
        if self.cget("state") == "disabled":
            return
        self.focus_set()
        fraccion = (evento.x - 8) / max(1, self.winfo_width() - 16)
        self.ajustar(self.minimo + (self.maximo - self.minimo) * fraccion)

    def actualizar(self, color=None):
        if color is not None:
            self.color = color
        final = max(9, self.winfo_width() - 8)
        x = 8 + (final - 8) * (self.variable.get() - self.minimo) / (self.maximo - self.minimo)
        tinta = self.paleta["text_secondary"] if self.cget("state") == "disabled" else self.color
        self.coords(self.pista, 8, 12, final, 12)
        self.coords(self.relleno, 8, 12, x, 12)
        self.coords(self.punto, x - 6, 6, x + 6, 18)
        self.itemconfigure(self.relleno, fill=tinta)
        self.itemconfigure(self.punto, fill=tinta, outline=(
            self.paleta["text_primary"] if self.focus_get() == self else ""
        ))


class PresetColor(Lienzo):
    def __init__(self, padre, color, accion):
        super().__init__(padre, 27, 31, takefocus=True, cursor="hand2")
        self.color = color
        self.accion = accion
        self.circulo = self.create_oval(4, 5, 23, 24, fill=color, outline=self.paleta["border"], width=2)
        for tecla in ("<Button-1>", "<space>", "<Return>"):
            self.bind(tecla, self.invocar)
        self.bind("<FocusIn>", lambda _: self.itemconfigure(self.circulo, outline=self.paleta["text_primary"]))
        self.bind("<FocusOut>", lambda _: self.itemconfigure(self.circulo, outline=self.paleta["border"]))

    def aplicar_tema(self, paleta):
        super().aplicar_tema(paleta)
        self.itemconfigure(self.circulo, outline=paleta["text_primary"] if self.focus_get() == self else paleta["border"])
        self.disponible(self.cget("state") != "disabled")

    def invocar(self, _evento=None):
        if self.cget("state") != "disabled":
            self.focus_set()
            self.accion()
        return "break"

    def disponible(self, habilitado):
        self.configure(state="normal" if habilitado else "disabled", takefocus=habilitado,
                       cursor="hand2" if habilitado else "")
        self.itemconfigure(self.circulo, disabledfill=mezclar(self.paleta["bg_card"], self.color, 0.4))


class MandoPreview(Lienzo):
    def __init__(self, padre):
        super().__init__(padre, 205, 156)
        self.figuras = []
        cuerpo = (18, 49, 38, 32, 70, 31, 83, 24, 137, 24, 150, 31, 182, 32, 202, 49,
                  217, 109, 209, 138, 193, 145, 177, 136, 155, 101, 65, 101, 43, 136,
                  27, 145, 11, 138, 3, 109)
        self.tematizar(self.figura(self.create_polygon, cuerpo, width=2, smooth=True),
                       fill="bg_input", outline="contour")
        self.halos = [
            self.figura(self.create_polygon, (65 - d, 25 - d, 155 + d, 25 - d, 140 + d, 43 + d, 80 - d, 43 + d),
                         outline="", smooth=True)
            for d in (10, 5, 2)
        ]
        self.led = self.figura(self.create_polygon, (70, 25, 150, 25, 137, 42, 83, 42), fill=AMBAR, width=2)
        self.tematizar(self.figura(self.create_polygon, (78, 48, 142, 48, 137, 70, 83, 70)),
                       fill="canvas_bg", outline="border")
        for x in (83, 137):
            self.tematizar(self.figura(self.create_oval, (x - 13, 75, x + 13, 101)),
                           fill="canvas_bg", outline="contour")
            self.tematizar(self.figura(self.create_oval, (x - 9, 79, x + 9, 97)),
                           fill="bg_input", outline="border")
        for x, y in ((176, 49), (163, 62), (189, 62), (176, 75)):
            self.tematizar(self.figura(self.create_oval, (x - 4, y - 4, x + 4, y + 4), outline=""), fill="detail")
        cruceta = (38, 48, 48, 48, 48, 57, 57, 57, 57, 67, 48, 67, 48, 76,
                   38, 76, 38, 67, 29, 67, 29, 57, 38, 57)
        self.tematizar(self.figura(self.create_polygon, cruceta), fill="detail")
        self.bind("<Configure>", self.resize)

    def figura(self, dibujar, puntos, **opciones):
        item = dibujar(*puntos, **opciones)
        self.figuras.append((item, puntos))
        return item

    def resize(self, evento):
        escala = min((evento.width - 8) / 220, (evento.height - 8) / 156)
        dx = (evento.width - 220 * escala) / 2
        dy = (evento.height - 156 * escala) / 2
        for item, puntos in self.figuras:
            self.coords(item, *(p * escala + (dy if i % 2 else dx) for i, p in enumerate(puntos)))

    def actualizar(self, color, brillo):
        fondo = self.paleta["bg_card"]
        for item, factor in zip(self.halos, (0.13, 0.30, 0.55)):
            self.itemconfigure(item, fill=mezclar(fondo, color, brillo * factor))
        self.itemconfigure(self.led, fill=color, outline=mezclar(fondo, color, brillo))


class Radar(Lienzo):
    def __init__(self, padre):
        super().__init__(padre, 150, 150)
        self.tematizar(self.create_oval(9, 9, 141, 141, width=2), fill="canvas_bg", outline="border")
        self.tematizar(self.create_line(12, 75, 138, 75), fill="border")
        self.tematizar(self.create_line(75, 12, 75, 138), fill="border")
        self.tematizar(self.create_oval(69, 69, 81, 81, dash=(2, 2)), outline="text_secondary")
        self.punto = self.tematizar(
            self.create_oval(69, 69, 81, 81, state="hidden"), outline="text_primary",
        )

    def actualizar(self, xy, color):
        if xy is None:
            self.itemconfigure(self.punto, state="hidden")
            return
        x, y = (75 + 63 * (v - 128) / (128 if v <= 128 else 127) for v in xy)
        self.coords(self.punto, x - 6, y - 6, x + 6, y + 6)
        self.itemconfigure(self.punto, fill=color, state="normal")


class BarraValor(Lienzo):
    def __init__(self, padre, ancho, bipolar=False):
        super().__init__(padre, ancho, 12)
        self.ancho = ancho
        self.bipolar = bipolar
        self.tematizar(self.create_rectangle(1, 3, ancho - 1, 9), fill="bg_input", outline="border")
        self.relleno = self.create_rectangle(0, 0, 0, 0, outline="", state="hidden")
        if bipolar:
            self.tematizar(self.create_line(ancho / 2, 1, ancho / 2, 11), fill="text_secondary")

    def actualizar(self, valor, color):
        if not valor:
            self.itemconfigure(self.relleno, state="hidden")
            return
        inicio = self.ancho / 2 if self.bipolar else 1
        espacio = self.ancho / 2 - 1 if self.bipolar else self.ancho - 2
        fin = inicio + espacio * max(-1, min(1, valor))
        self.coords(self.relleno, min(inicio, fin), 3, max(inicio, fin), 9)
        self.itemconfigure(self.relleno, fill=color, state="normal")


class Insignias(Lienzo):
    def __init__(self, padre, etiquetas):
        super().__init__(padre, 344, 54)
        self.items = {}
        self.pulsados = set()
        self.color = AMBAR
        for indice, (clave, texto) in enumerate(etiquetas):
            x, y = (indice % 11) * 31 + 2, (indice // 11) * 25 + 3
            placa = self.tematizar(self.create_rectangle(x, y, x + 28, y + 21), outline="border")
            rotulo = self.create_text(x + 14, y + 10, text=texto, font=("Segoe UI", 8))
            self.items[clave] = placa, rotulo
        self.actualizar(self.pulsados, self.color)

    def aplicar_tema(self, paleta):
        super().aplicar_tema(paleta)
        self.actualizar(self.pulsados, self.color)

    def actualizar(self, pulsados, color):
        self.pulsados = pulsados
        self.color = color
        tinta = texto_sobre(color)
        for clave, (placa, rotulo) in self.items.items():
            activo = clave in pulsados
            self.itemconfigure(placa, fill=color if activo else self.paleta["bg_input"])
            self.itemconfigure(rotulo, fill=tinta if activo else self.paleta["text_secondary"])


class Touchpad(Lienzo):
    def __init__(self, padre):
        super().__init__(padre, 204, 102)
        self.tematizar(self.create_rectangle(1, 1, 203, 101, width=2), fill="canvas_bg", outline="border")
        for x in (51, 102, 153):
            self.tematizar(self.create_line(x, 4, x, 98, dash=(2, 3)), fill="border")
        self.tematizar(self.create_line(4, 51, 200, 51, dash=(2, 3)), fill="border")
        self.puntos = [
            self.tematizar(self.create_oval(0, 0, 0, 0, state="hidden"), outline="text_primary")
            for _ in range(2)
        ]

    def actualizar(self, contactos, color):
        for i, punto in enumerate(self.puntos):
            if i >= len(contactos):
                self.itemconfigure(punto, state="hidden")
                continue
            x, y = contactos[i]
            x = 7 + 190 * min(x, 1919) / 1919
            y = 7 + 88 * min(y, 942) / 942
            self.coords(punto, x - 5, y - 5, x + 5, y + 5)
            self.itemconfigure(punto, state="normal", fill=color)


class Horizonte(Lienzo):
    def __init__(self, padre):
        super().__init__(padre, 220, 160)
        self.tematizar(self.create_rectangle(1, 1, 219, 159, width=2), fill="canvas_bg", outline="border")
        self.lineas = [
            self.create_line(0, 0, 0, 0, width=2 if paso == 0 else 1, state="hidden")
            for paso in (-24, -12, 0, 12, 24)
        ]
        for i, linea in enumerate(self.lineas):
            if i != 2:
                self.tematizar(linea, fill="text_secondary")
        self.tematizar(self.create_oval(62, 32, 158, 128, dash=(2, 3)), outline="border")
        self.tematizar(self.create_line(70, 80, 100, 80, 110, 87, 120, 80, 150, 80, width=2), fill="data")
        self.tematizar(self.create_oval(108, 78, 112, 82, outline=""), fill="data")

    def actualizar(self, angulos, color):
        if angulos is None:
            for linea in self.lineas:
                self.itemconfigure(linea, state="hidden")
            return
        pitch, roll = angulos
        angulo = math.radians(roll)
        seno, coseno = math.sin(angulo), math.cos(angulo)
        desplazamiento = max(-35, min(35, pitch / 2))
        for paso, linea in zip((-24, -12, 0, 12, 24), self.lineas):
            centro_x = 110 - (paso + desplazamiento) * seno
            centro_y = 80 + (paso + desplazamiento) * coseno
            largo = 61 if paso == 0 else 19
            self.coords(linea, centro_x - largo * coseno, centro_y - largo * seno,
                        centro_x + largo * coseno, centro_y + largo * seno)
            self.itemconfigure(linea, fill=color if paso == 0 else self.paleta["text_secondary"], state="normal")
