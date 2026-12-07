"""Lectura y control de mandos compatibles con DualShock 4 en Windows."""

import ctypes as ct
from ctypes import wintypes as win
from dataclasses import dataclass
from struct import unpack_from
from time import monotonic
from zlib import crc32


@dataclass(frozen=True)
class Mando:
    ruta: str
    nombre: str
    fabricante: int
    producto: int
    salida: int
    entrada: int = 0

    @property
    def es_bluetooth(self):
        return self.salida in (78, 547)

    @property
    def es_ds4(self):
        return self.fabricante == 0x054C and self.producto in (0x05C4, 0x09CC, 0x0BA0)

    @property
    def etiqueta(self):
        conexion = "Bluetooth" if self.es_bluetooth else "USB"
        compatibilidad = "" if self.es_ds4 else " · compatibilidad por confirmar"
        return (
            f"{self.nombre} [{self.fabricante:04X}:{self.producto:04X}]"
            f" · {conexion}{compatibilidad}"
        )


def rgb_con_brillo(rgb, brillo):
    return tuple((canal * brillo + 50) // 100 for canal in rgb)


def reporte_led(salida, rgb, compatible=False, motores=None):
    """Formato DS4: 0x05 por USB, 0x11 con CRC32 por Bluetooth."""
    if salida == 32:
        reporte = bytearray(32)
        reporte[0] = 0x05
        inicio = 1
    elif salida == 78:
        reporte = bytearray(78)
        reporte[:2] = b"\x11\xc4"  # HID + CRC; intervalo de 4 ms.
        inicio = 3
    else:
        raise ValueError("El formato HID de este mando no es compatible.")

    # Actualizar color y desactivar el parpadeo, sin modificar la vibración.
    reporte[inicio] = 0x06
    if rgb is not None and salida == 78 and compatible:
        # Variante de DS4Windows para mandos que requieren el formato completo
        # y omiten la instrucción de parpadeo.
        reporte[2:5] = b"\xa0\xf3\x04"
    elif rgb is None:
        reporte[inicio] = 0
    if rgb is not None:
        reporte[inicio + 5:inicio + 8] = bytes(rgb)
    if motores is not None:
        reporte[inicio] |= 0x01
        reporte[inicio + 3:inicio + 5] = bytes(motores)
    if salida == 78:
        reporte[-4:] = crc32(b"\xa2" + reporte[:-4]).to_bytes(4, "little")
    return bytes(reporte)


BOTONES = (
    "Cuadrado", "Cruz", "Círculo", "Triángulo", "L1", "R1", "L2", "R2",
    "Share", "Options", "L3", "R3", "PS", "Panel táctil",
)
CRUCETA = ("↑", "↗", "→", "↘", "↓", "↙", "←", "↖")


@dataclass(frozen=True)
class EstadoMando:
    ejes: tuple[int, ...]
    gatillos: tuple[int, ...]
    cruceta: str
    botones: tuple[str, ...]
    giroscopio: tuple[int, ...] | None
    acelerometro: tuple[int, ...] | None
    contactos: tuple[tuple[int, int], ...]
    bateria: int | None = None
    cargando: bool = False


def leer_estado(reporte, bluetooth):
    if not reporte:
        return None
    identificador = reporte[0]
    if identificador == 0x01:
        inicio = 1
        completo = not bluetooth and len(reporte) >= 64
    elif bluetooth and 0x11 <= identificador <= 0x19:
        if len(reporte) < 78 or not reporte[1] & 0x80:
            return None
        inicio = 3
        completo = True
    else:
        return None
    if len(reporte) < inicio + 9:
        return None

    datos = reporte[inicio:]
    cruceta = datos[4] & 0x0F
    bits = (datos[4] >> 4) | (datos[5] << 4) | ((datos[6] & 3) << 12)
    botones = tuple(nombre for i, nombre in enumerate(BOTONES) if bits & (1 << i))
    giroscopio = unpack_from("<3h", datos, 12) if completo else None
    acelerometro = unpack_from("<3h", datos, 18) if completo else None
    estado_bateria = datos[29] if completo else 0x0F
    nivel = estado_bateria & 0x0F
    bateria = min(nivel * 10, 100) if nivel <= 11 else None
    cargando = bateria is not None and bool(estado_bateria & 0x10)
    contactos = []
    if completo and datos[32]:
        cantidad = min(datos[32], 4 if bluetooth else 3)
        # Los registros llegan en orden cronológico, con hasta dos dedos por registro.
        inicio_dedos = 34 + (cantidad - 1) * 9
        for pos in (inicio_dedos, inicio_dedos + 4):
            id_dedo, x, xy, y = datos[pos:pos + 4]
            if not id_dedo & 0x80:
                contactos.append((x | ((xy & 0x0F) << 8), (xy >> 4) | (y << 4)))
    return EstadoMando(
        tuple(datos[:4]), tuple(datos[7:9]), CRUCETA[cruceta] if cruceta < 8 else "—",
        botones, giroscopio, acelerometro, tuple(contactos), bateria, cargando,
    )


class Overlapped(ct.Structure):
    _fields_ = [
        ("Internal", ct.c_size_t), ("InternalHigh", ct.c_size_t),
        ("Offset", win.DWORD), ("OffsetHigh", win.DWORD), ("hEvent", win.HANDLE),
    ]


class GUID(ct.Structure):
    _fields_ = [
        ("Data1", win.DWORD), ("Data2", win.WORD), ("Data3", win.WORD),
        ("Data4", ct.c_ubyte * 8),
    ]


class AtributosHID(ct.Structure):
    _fields_ = [
        ("Size", win.ULONG), ("VendorID", win.USHORT),
        ("ProductID", win.USHORT), ("VersionNumber", win.USHORT),
    ]


class CapacidadesHID(ct.Structure):
    _fields_ = [
        ("Usage", win.USHORT), ("UsagePage", win.USHORT),
        ("InputReportByteLength", win.USHORT), ("OutputReportByteLength", win.USHORT),
        ("FeatureReportByteLength", win.USHORT), ("Reserved", win.USHORT * 17),
        ("NumberLinkCollectionNodes", win.USHORT),
        ("NumberInputButtonCaps", win.USHORT), ("NumberInputValueCaps", win.USHORT),
        ("NumberInputDataIndices", win.USHORT), ("NumberOutputButtonCaps", win.USHORT),
        ("NumberOutputValueCaps", win.USHORT), ("NumberOutputDataIndices", win.USHORT),
        ("NumberFeatureButtonCaps", win.USHORT), ("NumberFeatureValueCaps", win.USHORT),
        ("NumberFeatureDataIndices", win.USHORT),
    ]


def api(dll, nombre, resultado, *argumentos):
    funcion = getattr(dll, nombre)
    funcion.restype = resultado
    funcion.argtypes = argumentos
    return funcion


class HIDWindows:
    def __init__(self):
        hid = ct.WinDLL("hid", use_last_error=True)
        cfg = ct.WinDLL("cfgmgr32")
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        guid = ct.POINTER(GUID)
        puntero = ct.c_void_p
        boolean = ct.c_ubyte  # BOOLEAN de Windows, no BOOL.
        self._guid_hid = api(hid, "HidD_GetHidGuid", None, guid)
        self._tamano_lista = api(
            cfg, "CM_Get_Device_Interface_List_SizeW", win.ULONG,
            ct.POINTER(win.ULONG), guid, win.LPCWSTR, win.ULONG,
        )
        self._lista = api(
            cfg, "CM_Get_Device_Interface_ListW", win.ULONG,
            guid, win.LPCWSTR, win.LPWSTR, win.ULONG, win.ULONG,
        )
        self._abrir = api(
            kernel, "CreateFileW", win.HANDLE, win.LPCWSTR, win.DWORD, win.DWORD,
            puntero, win.DWORD, win.DWORD, win.HANDLE,
        )
        self._cerrar = api(kernel, "CloseHandle", win.BOOL, win.HANDLE)
        self._atributos = api(
            hid, "HidD_GetAttributes", boolean, win.HANDLE, ct.POINTER(AtributosHID),
        )
        self._producto = api(
            hid, "HidD_GetProductString", boolean, win.HANDLE, puntero, win.ULONG,
        )
        self._preparar = api(
            hid, "HidD_GetPreparsedData", boolean, win.HANDLE, ct.POINTER(puntero),
        )
        self._liberar = api(hid, "HidD_FreePreparsedData", boolean, puntero)
        self._capacidades = api(
            hid, "HidP_GetCaps", win.LONG, puntero, ct.POINTER(CapacidadesHID),
        )
        self._escribir = api(
            kernel, "WriteFile", win.BOOL, win.HANDLE, puntero, win.DWORD,
            ct.POINTER(win.DWORD), puntero,
        )
        self._leer = api(
            kernel, "ReadFile", win.BOOL, win.HANDLE, puntero, win.DWORD,
            ct.POINTER(win.DWORD), ct.POINTER(Overlapped),
        )
        self._evento = api(kernel, "CreateEventW", win.HANDLE, puntero, win.BOOL, win.BOOL, win.LPCWSTR)
        self._resultado_lectura = api(
            kernel, "GetOverlappedResultEx", win.BOOL, win.HANDLE, ct.POINTER(Overlapped),
            ct.POINTER(win.DWORD), win.DWORD, win.BOOL,
        )
        self._cancelar = api(kernel, "CancelIoEx", win.BOOL, win.HANDLE, ct.POINTER(Overlapped))
        self._set_output = api(
            hid, "HidD_SetOutputReport", boolean, win.HANDLE, puntero, win.ULONG,
        )
        self._leer_feature = api(
            hid, "HidD_GetFeature", boolean, win.HANDLE, puntero, win.ULONG,
        )

    def _rutas(self):
        interfaz = GUID()
        self._guid_hid(ct.byref(interfaz))
        # La lista puede crecer entre la consulta de tamaño y la lectura.
        for _ in range(3):
            tamano = win.ULONG()
            codigo = self._tamano_lista(ct.byref(tamano), ct.byref(interfaz), None, 0)
            if codigo != 0:
                break
            rutas = ct.create_unicode_buffer(tamano.value)
            codigo = self._lista(ct.byref(interfaz), None, rutas, tamano.value, 0)
            if codigo == 0:
                return [ruta for ruta in rutas[:].split("\0") if ruta]
            if codigo != 0x1A:  # CR_BUFFER_SMALL
                break
        raise OSError(f"Windows no pudo listar los dispositivos HID (0x{codigo:X}).")

    def _inspeccionar(self, ruta, handle):
        atributos = AtributosHID(Size=ct.sizeof(AtributosHID))
        if not self._atributos(handle, ct.byref(atributos)):
            return None
        datos = ct.c_void_p()
        if not self._preparar(handle, ct.byref(datos)):
            return None
        try:
            capacidades = CapacidadesHID()
            if self._capacidades(datos, ct.byref(capacidades)) != 0x00110000:
                return None
        finally:
            self._liberar(datos)
        if capacidades.UsagePage != 1 or capacidades.Usage not in (4, 5):
            return None
        salida = capacidades.OutputReportByteLength
        # Por Bluetooth, Windows puede anunciar el máximo de todos los informes
        # (547 bytes), aunque el informe 0x11 de la luz solo ocupa 78 bytes.
        if salida not in (32, 78, 547):
            return None
        nombre = ct.create_unicode_buffer(128)
        self._producto(handle, nombre, ct.sizeof(nombre))
        return Mando(
            ruta, nombre.value.strip() or "Mando HID",
            atributos.VendorID, atributos.ProductID, salida, capacidades.InputReportByteLength,
        )

    def buscar_mandos(self):
        mandos = []
        for ruta in self._rutas():
            handle = self._abrir(ruta, 0, 3, None, 3, 0, None)
            if handle == ct.c_void_p(-1).value:
                continue
            try:
                mando = self._inspeccionar(ruta, handle)
                if mando is not None:
                    mandos.append(mando)
            finally:
                self._cerrar(handle)
        return sorted(mandos, key=lambda mando: (not mando.es_ds4, mando.etiqueta, mando.ruta))

    def _conectar(self, mando, acceso, opciones=0):
        handle = self._abrir(mando.ruta, acceso, 3, None, 3, opciones, None)
        if handle == ct.c_void_p(-1).value:
            raise ct.WinError(ct.get_last_error())
        if mando.es_bluetooth:
            # La lectura de calibración activa el modo completo. Algunos genéricos
            # no la ofrecen y solo envían los botones y ejes básicos.
            calibracion = ct.create_string_buffer(b"\x05", 41)
            self._leer_feature(handle, calibracion, len(calibracion))
        return handle

    def _enviar(self, mando, handle, reporte, canal_control):
        buffer = ct.create_string_buffer(reporte, mando.salida)
        if canal_control and mando.es_bluetooth:
            if not self._set_output(handle, buffer, mando.salida):
                raise ct.WinError(ct.get_last_error())
            return
        escritos = win.DWORD()
        if self._escribir(handle, buffer, mando.salida, ct.byref(escritos), None):
            if escritos.value not in (len(reporte), mando.salida):
                raise OSError("Windows solo envió una parte del comando.")
            return
        error = ct.get_last_error()
        if mando.es_bluetooth and self._set_output(handle, buffer, mando.salida):
            return
        raise ct.WinError(error)

    def cambiar_led(self, mando, rgb, *, compatible=False, canal_control=False):
        reporte = reporte_led(78 if mando.es_bluetooth else 32, rgb, compatible)
        handle = self._conectar(mando, 0x40000000)
        try:
            self._enviar(mando, handle, reporte, canal_control)
        finally:
            self._cerrar(handle)

    def probar_vibracion(self, mando, motores, detener, *, duracion=1.0, rgb=None,
                         compatible=False, canal_control=False):
        salida = 78 if mando.es_bluetooth else 32
        inicio = reporte_led(salida, rgb, compatible, motores)
        fin = reporte_led(salida, rgb, compatible, (0, 0))
        handle = self._conectar(mando, 0x40000000)
        try:
            if detener.is_set():
                return
            try:
                self._enviar(mando, handle, inicio, canal_control)
                limite = monotonic() + duracion
                # Algunos mandos apagan los motores si no reciben nuevos informes.
                while not detener.wait(min(0.1, max(0, limite - monotonic()))):
                    if monotonic() >= limite:
                        break
                    self._enviar(mando, handle, inicio, canal_control)
            finally:
                self._enviar(mando, handle, fin, canal_control)
        finally:
            self._cerrar(handle)

    def monitorear(self, mando, detener, publicar):
        if mando.entrada < 10:
            raise OSError("Este mando no anuncia informes de entrada compatibles.")
        handle = self._conectar(mando, 0x80000000, 0x40000000)  # GENERIC_READ, OVERLAPPED
        evento = None
        pendiente = False
        try:
            evento = self._evento(None, True, False, None)
            if not evento:
                raise ct.WinError(ct.get_last_error())
            buffer = ct.create_string_buffer(mando.entrada)
            leidos = win.DWORD()
            while not detener.is_set():
                lectura = Overlapped(hEvent=evento)
                if not self._leer(handle, buffer, len(buffer), ct.byref(leidos), ct.byref(lectura)):
                    if ct.get_last_error() != 997:  # ERROR_IO_PENDING
                        raise ct.WinError(ct.get_last_error())
                    pendiente = True
                    while not detener.is_set():
                        if self._resultado_lectura(handle, ct.byref(lectura), ct.byref(leidos), 150, False):
                            pendiente = False
                            break
                        if ct.get_last_error() != 258:  # WAIT_TIMEOUT
                            pendiente = False
                            raise ct.WinError(ct.get_last_error())
                    if pendiente:
                        break
                estado = leer_estado(buffer.raw[:leidos.value], mando.es_bluetooth)
                if estado is not None:
                    publicar(estado)
        finally:
            if pendiente:
                # Windows debe terminar la operación antes de liberar el búfer.
                self._cancelar(handle, ct.byref(lectura))
                self._resultado_lectura(handle, ct.byref(lectura), ct.byref(leidos), 0xFFFFFFFF, False)
            if evento:
                self._cerrar(evento)
            self._cerrar(handle)
