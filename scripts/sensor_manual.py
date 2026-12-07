"""Sensor manual: un aparato de mentira al que se le escriben las medidas a mano.

Sirve para la demo y para probar alertas sin hardware:
1. Al abrirlo genera su clave (se guarda en `sensor_manual.json`, que no se sube a git).
2. En Agrotech, en el sector, «Conectar aparato» y se pega esa clave.
3. «Comprobar» pregunta a Agrotech qué sensores tiene ese sector (GET /api/device).
4. Se elige la medida, se escribe el valor y «Enviar» lo manda como un sensor real
   (POST /api/sensors/{sensor_id}/data con sensor_id, timestamp, type, value y unit).

    python scripts/sensor_manual.py
    python scripts/sensor_manual.py --url http://127.0.0.1:8000 --nueva-clave

Solo usa la librería estándar de Python (tkinter para la ventana).
"""
import argparse
import json
import secrets
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ARCHIVO_CLAVE = Path("sensor_manual.json")
URL_POR_DEFECTO = "http://127.0.0.1:8000"  # en Windows, «localhost» tarda unos 2 s más por envío
NOMBRES = {
    "temperature": "Temperatura",
    "air_humidity": "Humedad del aire",
    "soil_moisture": "Humedad del suelo (% capacidad de campo)",
    "light": "Luz",
    "ph": "pH del suelo",
}


# ---------- Lógica (sin ventana, para poder probarla) ----------

def cargar_o_crear_clave(archivo: Path = ARCHIVO_CLAVE, nueva: bool = False) -> str:
    """La clave de este aparato. Se guarda para que no cambie cada vez que se abre."""
    if not nueva and archivo.exists():
        try:
            clave = json.loads(archivo.read_text(encoding="utf-8")).get("clave", "")
            if clave:
                return clave
        except (ValueError, AttributeError):
            pass  # archivo estropeado: se crea una clave nueva
    # 32 caracteres, imposible de adivinar; sin «-» al principio para poder pasarla con --clave
    while (clave := secrets.token_urlsafe(24)).startswith("-"):
        pass
    archivo.write_text(json.dumps({"clave": clave}), encoding="utf-8")
    return clave


def leer_valor(texto: str) -> float:
    """Convierte lo escrito en número; admite coma decimal («21,5»)."""
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        raise ValueError("Escribe un número, por ejemplo 21,5.") from None


def construir_lectura(sensor: dict, valor: float, ahora: datetime | None = None) -> dict:
    """Lectura con el formato del enunciado: sensor_id, timestamp ISO, type, value, unit."""
    ahora = ahora or datetime.now().astimezone()
    return {
        "sensor_id": sensor["sensor_id"],
        "timestamp": ahora.isoformat(timespec="seconds"),
        "type": sensor["type"],
        "value": valor,
        "unit": sensor["unit"],
    }


def _peticion(url: str, clave: str, cuerpo: dict | None = None) -> tuple[int, dict]:
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, headers={"Content-Type": "application/json", "X-API-Key": clave})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {"detail": e.reason}


def pedir_aparato(url: str, clave: str) -> dict:
    """Sector y sensores conectados a esta clave. Lanza ValueError con un mensaje para la pantalla."""
    try:
        estado, datos = _peticion(f"{url.rstrip('/')}/api/device", clave)
    except OSError:
        raise ValueError(f"No se puede conectar con Agrotech en {url}. ¿Está la app en marcha?") from None
    if estado == 401:
        raise ValueError("Agrotech no conoce esta clave: pégala en el sector, en «Conectar aparato».")
    if estado != 200:
        raise ValueError(datos.get("detail", f"Agrotech respondió con el error {estado}."))
    return datos


def enviar_lectura(url: str, clave: str, lectura: dict) -> str:
    """Envía la lectura y devuelve el mensaje para la pantalla. Lanza ValueError si falla."""
    try:
        estado, datos = _peticion(f"{url.rstrip('/')}/api/sensors/{lectura['sensor_id']}/data", clave, lectura)
    except OSError:
        raise ValueError(f"No se puede conectar con Agrotech en {url}.") from None
    if estado != 201:
        raise ValueError(datos.get("detail", f"Error {estado}."))
    alerta = datos.get("alert")
    return f"Aviso creado: {alerta['message']}" if alerta else "Recibida: dentro de lo normal."


# ---------- Ventana ----------

def abrir_ventana(url: str, clave: str) -> None:
    import tkinter as tk
    from tkinter import ttk

    raiz = tk.Tk()
    raiz.title("Agrotech · sensor manual")
    raiz.minsize(460, 0)
    marco = ttk.Frame(raiz, padding=14)
    marco.pack(fill="both", expand=True)
    marco.columnconfigure(1, weight=1)
    sensores: dict[str, dict] = {}

    def fila(n: int, etiqueta: str, widget) -> None:
        ttk.Label(marco, text=etiqueta).grid(row=n, column=0, sticky="w", pady=4, padx=(0, 8))
        widget.grid(row=n, column=1, sticky="ew", pady=4)

    # Clave: se puede seleccionar y copiar, pero no cambiar a mano
    clave_var = tk.StringVar(value=clave)
    caja_clave = ttk.Entry(marco, textvariable=clave_var, state="readonly")
    fila(0, "Clave del aparato", caja_clave)

    def copiar() -> None:
        raiz.clipboard_clear()
        raiz.clipboard_append(clave)
        estado_var.set("Clave copiada. Pégala en Agrotech: sector → «Conectar aparato».")

    ttk.Button(marco, text="Copiar clave", command=copiar).grid(row=1, column=1, sticky="w")

    url_var = tk.StringVar(value=url)
    fila(2, "Dirección de Agrotech", ttk.Entry(marco, textvariable=url_var))

    sector_var = tk.StringVar(value="Sin comprobar")
    fila(3, "Sector", ttk.Label(marco, textvariable=sector_var))

    medida_var = tk.StringVar()
    lista = ttk.Combobox(marco, textvariable=medida_var, state="readonly")
    fila(5, "Medida", lista)

    valor_var = tk.StringVar()
    caja_valor = ttk.Entry(marco, textvariable=valor_var)
    fila(6, "Valor", caja_valor)

    estado_var = tk.StringVar(value="Copia la clave, conéctala en Agrotech y pulsa «Comprobar».")
    ttk.Label(marco, textvariable=estado_var, wraplength=420, foreground="#1b5e20").grid(
        row=8, column=0, columnspan=2, sticky="w", pady=(10, 4)
    )
    historial = tk.Listbox(marco, height=6)
    historial.grid(row=9, column=0, columnspan=2, sticky="nsew")

    def comprobar() -> None:
        try:
            aparato = pedir_aparato(url_var.get(), clave)
        except ValueError as error:
            estado_var.set(str(error))
            return
        sensores.clear()
        for sensor in aparato["sensors"]:
            nombre = f"{NOMBRES.get(sensor['type'], sensor['type'])} ({sensor['unit']})"
            sensores[nombre] = sensor
        lista["values"] = list(sensores)
        if sensores:
            lista.current(0)
        sector_var.set(f"{aparato['parcel_name']} · {aparato['sector_name']}")
        estado_var.set(
            f"Conectado: {len(sensores)} sensores." if sensores
            else "Conectado, pero el sector no tiene sensores: añádelos en Agrotech."
        )

    def enviar(_evento=None) -> None:
        sensor = sensores.get(medida_var.get())
        if sensor is None:
            estado_var.set("Pulsa «Comprobar» y elige una medida.")
            return
        try:
            lectura = construir_lectura(sensor, leer_valor(valor_var.get()))
            mensaje = enviar_lectura(url_var.get(), clave, lectura)
        except ValueError as error:
            estado_var.set(str(error))
            return
        estado_var.set(mensaje)
        historial.insert(0, f"{lectura['timestamp'][11:19]}  {medida_var.get()}: {lectura['value']:g}  → {mensaje}")
        valor_var.set("")
        caja_valor.focus_set()

    ttk.Button(marco, text="Comprobar", command=comprobar).grid(row=4, column=1, sticky="w")
    ttk.Button(marco, text="Enviar", command=enviar).grid(row=7, column=1, sticky="w")
    caja_valor.bind("<Return>", enviar)
    raiz.mainloop()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=URL_POR_DEFECTO, help=f"dirección de la API (def. {URL_POR_DEFECTO})")
    ap.add_argument("--nueva-clave", action="store_true", help="olvida la clave guardada y crea otra")
    a = ap.parse_args(argv)
    abrir_ventana(a.url, cargar_o_crear_clave(nueva=a.nueva_clave))


if __name__ == "__main__":
    main()
