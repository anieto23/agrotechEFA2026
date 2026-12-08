# Agrotech · EFA El Soto

Proyecto de EFA El Soto (Motril) para el **II Reto Agrotech Startup 2026**. Software libre (GPL v3).

Web hecha con **Python + Reflex** para dibujar una parcela, dividirla en sectores con su cultivo,
recibir las medidas de sus sensores en tiempo real, avisar cuando algo sale de lo normal y
**actuar a distancia** (regar, ventilar, calentar, nebulizar, luces, sombreo), a mano o de forma
automática.

- Idea completa y fases: [`docs/IDEA-PROYECTO.md`](docs/IDEA-PROYECTO.md)
- Cómo ha evolucionado el trabajo: [`docs/EVOLUCION.md`](docs/EVOLUCION.md)
- Tablas, API y funciones: [`docs/contrato.md`](docs/contrato.md) · Arquitectura: [`docs/arquitectura.md`](docs/arquitectura.md)

## Qué se puede hacer

- **Parcelas** de interior (invernadero) o exterior, creadas en 5 pasos: tipo, nombre y municipio
  (lista oficial del INE), superficie, contorno y sectores. El contorno se dibuja en una cuadrícula.
- **Sectores** dibujados a mano, cada uno con su cultivo (100 cultivos con pH y temperatura
  óptimos de FAO ECOCROP) o uno escrito por el agricultor, y sus sensores.
- **Medidas en directo**: temperatura, humedad del aire, humedad del suelo, luz y pH, con su estado
  frente al óptimo (texto e icono, no solo color) y el tiempo del municipio (Open-Meteo).
- **Avisos** cuando una medida sale de sus límites, con historial (hora, sector y estado).
- **Control a distancia** según el tipo de parcela, y **automatización**: cada aviso manda solo la
  orden que lo corrige. Las órdenes se pueden cancelar y las contrarias no van a la vez.
- **API REST** para que los aparatos (ESP32 o el sensor manual de prueba) envíen sus medidas y
  recojan sus órdenes.
- Dos roles: **agricultor** (lo gestiona todo) y **técnico** (solo consulta). Se ve bien en móvil.

## Guía de instalación (desde cero)

Probada clonando el repositorio en una carpeta vacía de Windows 11. En Linux o Mac los comandos
son los mismos salvo donde se indica.

### 0. Qué hace falta

| Programa | Para qué | Cómo comprobarlo |
|---|---|---|
| **Python 3.11 o superior** ([python.org](https://www.python.org/downloads/)). En Windows, marca «Add python.exe to PATH» al instalar | La aplicación | `python --version` |
| **Git** ([git-scm.com](https://git-scm.com/downloads)) | Descargar el repositorio | `git --version` |
| **Internet** | Instalar las librerías y, la primera vez, la parte web | |

No hace falta instalar Node ni ninguna base de datos: Reflex se descarga lo que necesita y, por
defecto, los datos se guardan en un archivo SQLite (`agrotech.db`) en la carpeta del proyecto.
Los puertos **3000** (web) y **8000** (API) tienen que estar libres.

### 1. Descargar el repositorio

```bash
git clone https://github.com/anieto23/agrotechEFA2026.git
cd agrotechEFA2026
```

### 2. Crear el entorno virtual e instalar las librerías

El entorno virtual (`.venv`) es una carpeta con las librerías del proyecto, para no mezclarlas
con las del ordenador.

Windows (PowerShell):

Para poder ejecutar el script Activate.ps1 es necesario cambiar ExecutionPolicy para la sesión actual:

```powershell
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
```

Creación del entorno virtual:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux / Mac:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Al activarlo, la línea del terminal empieza por `(.venv)`. Si PowerShell dice que «la ejecución
de scripts está deshabilitada», ejecuta antes `Set-ExecutionPolicy -Scope Process Bypass` (solo
afecta a esa ventana) y vuelve a activarlo. La instalación tarda unos minutos.

### 3. Contraseñas de los usuarios de ejemplo (opcional)

Si quieres elegir tú las contraseñas de las cuentas de ejemplo, copia `.env.example` como `.env`
y rellena `AGROTECH_PASS_FARMER` y `AGROTECH_PASS_TECHNICIAN`:

```powershell
copy .env.example .env      # Linux / Mac: cp .env.example .env
```

Si no, el paso siguiente las genera y las muestra una sola vez. El `.env` no se sube a GitHub.

### 4. Preparar la base de datos

```bash
python -m agrotechEFA2026.db.seed            # 2 usuarios, 3 parcelas de ejemplo y 15 sensores
python -m agrotechEFA2026.db.cargar_rangos   # 100 cultivos con su pH y temperatura óptimos
```

`seed` crea las cuentas **`agricultor`** y **`tecnico`** y escribe sus contraseñas en pantalla:
**apúntalas**. También guarda las claves de los aparatos de ejemplo en `claves_demo.json` (no se
sube). Si la base ya tiene datos, no la toca.

### 5. Comprobar que todo funciona (opcional)

```bash
python -m pytest -q
```

Tarda un par de minutos y termina con `334 passed`. Los tests usan una base en memoria: no tocan
`agrotech.db`.

### 6. Arrancar la aplicación

```bash
python -m reflex run
```

La **primera vez tarda unos minutos** (prepara la parte web). Cuando salga `App running at:
http://localhost:3000/`, abre esa dirección en el navegador. Para pararla: `Ctrl + C`.

### 7. Entrar

Inicia sesión con `agricultor` y la contraseña del paso 4, o pulsa **Registrarse** para crear una
cuenta nueva (las cuentas nuevas son de agricultor y empiezan sin parcelas). Con `tecnico` se ve
cómo queda la app para alguien que solo consulta.

### 8. Enviar medidas con el sensor manual

Sin hardware, el **sensor manual** hace de aparato: una ventana donde se escriben las medidas y
que también cumple las órdenes (regar, calentar...). Abre **otro terminal** en la carpeta del
proyecto, activa el entorno virtual (paso 2) y ejecuta:

```bash
python scripts/sensor_manual.py
```

1. Pulsa **Copiar clave**.
2. En la web, abre un sector → **Conectar sensor** → pega la clave → **Conectar**.
3. En el sensor manual pulsa **Comprobar**, elige una medida, escribe un valor y **Enviar**.
   El valor aparece en el sector; si sale de los límites, llega un aviso a la campana.
4. Pulsa un botón bajo una medida (por ejemplo **Regar**): el sensor manual recoge la orden y la
   medida sube poco a poco en la web.

La clave se guarda en `sensor_manual.json` (no se sube); `--nueva-clave` crea otra. En Linux, si
falta la ventana, instala `python3-tk`.

### Si algo falla

| Qué pasa | Qué hacer |
|---|---|
| `python` no se reconoce | Reinstala Python marcando «Add python.exe to PATH», o usa `py` en vez de `python` |
| PowerShell no deja activar el entorno | `Set-ExecutionPolicy -Scope Process Bypass` y vuelve a activarlo |
| `No module named ...` | El entorno no está activado (falta `(.venv)` al principio de la línea): paso 2 |
| `Address already in use` / puerto 3000 u 8000 ocupado | Cierra la otra app que lo usa (o un `reflex run` anterior) y vuelve a arrancar |
| He perdido la contraseña de `agricultor` | Para la app, borra `agrotech.db` y repite el paso 4 (se pierden los datos de prueba) |
| La web dice «Cannot connect to server» | La parte de servidor aún está arrancando: espera unos segundos y recarga |
| El sensor manual no conecta | La app tiene que estar en marcha; usa `http://127.0.0.1:8000` (en Windows, `localhost` va más lento) |

## Estructura del repositorio

```
agrotechEFA2026/        La aplicación
  agrotechEFA2026.py    Crea la app de Reflex, monta la API y aplica las migraciones al arrancar
  pages/                Pantallas: inicio de sesión y panel (parcelas, sectores, dibujo)
  state/                Estado de cada sesión y eventos (lo que pasa al pulsar)
  components/           Piezas de la interfaz: tarjetas de medida, plano, colores, cuenta
  db/                   Tablas (SQLModel), consultas con permisos, lecturas, órdenes y migraciones
  api/                  API REST (FastAPI) para los aparatos
  services/             Tiempo (Open-Meteo), municipios del INE, riego, Telegram y exportación
migrations/             Migraciones de la base de datos (Alembic)
scripts/                Sensor manual, simulador de sensores, ESP32 virtual y prueba de Telegram
firmware/esp32/         Programa para el ESP32 real (MicroPython)
tests/                  Tests con pytest
data/                   Cultivos, municipios y tablas
docs/                   Contrato, arquitectura, idea, evolución y documentos del equipo
assets/                 Imágenes y estilos de la web
```

## Base de datos

Por defecto, SQLite (`agrotech.db`, uno en cada ordenador). Para usar otra base basta con definir
`AGROTECH_DB_URL` en el `.env`.

**Supabase (PostgreSQL en la nube, opcional):**

1. En [supabase.com](https://supabase.com) crea un proyecto (plan gratuito) y apunta la
   contraseña de la base de datos.
2. Pulsa **Connect** → **Session pooler** y copia la URL (la «Direct connection» solo va por
   IPv6 y en muchas redes no conecta).
3. En el `.env` pon `AGROTECH_DB_URL=<esa URL>?sslmode=require`, cambiando `[YOUR-PASSWORD]` por
   la contraseña.
4. Repite el paso 4 de la guía para crear las tablas y los datos de ejemplo.

El plan gratuito se pausa tras una semana sin uso: se reactiva desde su panel.

**Cultivos.** El pH y la temperatura óptimos vienen de FAO ECOCROP, con la ficha de cada cultivo
como fuente. La humedad no tiene óptimo con fuente: cada agricultor pone sus **límites de aviso**
en el sector (dependen de su tierra). Sin límite, la medida se ve pero no avisa. No se inventan
valores.

**Migraciones.** Los cambios de tablas se guardan como «recetas» en `migrations/versions/`
(Alembic) y la app aplica las que falten al arrancar, sin borrar datos. A mano:

```bash
python -m agrotechEFA2026.db.migrar                          # poner agrotech.db al día
python -m agrotechEFA2026.db.migrar nueva "añade X a Y"      # tras cambiar db/models.py
python -m agrotechEFA2026.db.migrar unir                     # si dos personas crearon una a la vez
```

Quien cambie `db/models.py` sube también su migración (los tests fallan si falta).

## Funcionamiento

**Avisos.** Una medida fuera de los límites crea un aviso (campana). Al pulsarlo lleva al sector y
sale de la lista; el sector sigue marcado hasta que la medida vuelve a lo normal (por ejemplo, al
regar), y entonces el aviso se resuelve solo. Mientras el problema siga, no se repite. El
**Historial** de la campana guarda todos, también los resueltos.

**Control a distancia.** Debajo de cada medida del sector hay botones para corregirla.

| Medida | Invernadero | Exterior |
|---|---|---|
| Humedad del suelo | Regar | Regar |
| Temperatura | Calentar · Ventilar | — |
| Humedad del aire | Nebulizar · Ventilar | — |
| Luz | Encender luces · Sombrear | Sombrear |
| pH | — | — |

La tierra encharcada no se puede corregir: solo se deja de regar y se espera. El botón crea una
orden «Esperando al sensor»; el sensor del sector la recoge, avisa de que empieza y envía medidas
que suben o bajan poco a poco (en el sensor manual, cada minuto de orden dura 1 s y los efectos son
de demostración, no datos agronómicos). En el panel la barra de la medida se mueve con «Subiendo» o
«Bajando», y la orden pasa a «En marcha» y a «Hecha». Una orden que espera o está en marcha se
puede **cancelar**, y el sensor la para; si nadie la recoge en 2 minutos, pasa sola a «Sin
respuesta». Las órdenes contrarias no van a la vez: mientras se calienta, «Ventilar» sale con
candado. El sector indica si su sensor está **conectado** (ha hablado con la app en el último
minuto y medio); sin sensor conectado no se envían órdenes, porque nadie las cumpliría.

**Automatización.** Activada en un sector, cada aviso nuevo manda solo la orden que lo corrige
(p. ej. tierra seca → regar), marcada como «Automática». El aviso se guarda igual en el historial.

**Dibujo.** Los contornos de parcelas y sectores se guardan como vértices en una cuadrícula 0–100:
no son coordenadas geográficas ni distancias reales. Al dibujar un sector se pueden marcar puntos
fuera de la parcela o encima de otro sector: se guarda solo la parte libre dentro de la parcela
(con `shapely`).

**Tiempo.** Al abrir una parcela se consulta el tiempo actual de su municipio en Open-Meteo (si no
conoce un pueblo pequeño, usa la capital de la provincia y lo avisa), con atribución CC BY 4.0. El
acceso gratuito de Open-Meteo es para uso no comercial.

## API REST

La API (FastAPI) va dentro de la app, en el puerto 8000. Con la app en marcha, la documentación
interactiva está en http://127.0.0.1:8000/docs.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/sensors/{sensor_id}/data` | Guarda una lectura (cabecera `X-API-Key` del aparato) y crea el aviso si sale del rango |
| `GET /api/device` | Sensores del sector de esa clave y su última medida |
| `GET /api/device/actions` | Órdenes que el aparato tiene que hacer o está haciendo |
| `PATCH /api/actions/{id}` | El aparato avisa de que empieza (`running`) o termina (`done` / `failed`) una orden |

Ejemplo:

```bash
curl -X POST http://127.0.0.1:8000/api/sensors/3/data -H "X-API-Key: <clave>" -H "Content-Type: application/json" -d '{"value": 31.5, "type": "soil_moisture", "unit": "%"}'
```

Respuesta `201`: `{"id": 1, "sensor_id": 3, "timestamp": "...Z", "value": 31.5, "alert": {"type": "LOW", "message": "..."}}`.
Errores: `401` clave incorrecta, `404` sensor inexistente, `422` datos no válidos; siempre
`{"detail": "<motivo>"}`.

**Simulador.** Envía lecturas de las 3 parcelas de ejemplo con las claves que guardó `seed`:

```bash
python scripts/gen_sample_data.py --historico 1 --url http://127.0.0.1:8000 --claves claves_demo.json
```

`--historico 1` genera un día de historia y termina; sin él envía una lectura cada 5 s. El ESP32
real (`firmware/esp32/`) y `scripts/esp32_virtual.py` usan la misma API: ver
[`docs/hardware.md`](docs/hardware.md).

## Docker (opcional)

```bash
docker build -t agrotech .
docker run -p 3000:3000 -p 8000:8000 -v agrotech-datos:/app/datos agrotech
```

Crea los datos de ejemplo al arrancar y los guarda en el volumen `agrotech-datos`. Las contraseñas
generadas salen en el registro del contenedor (`docker logs`).

## Licencia

GPL v3 o posterior: ver [`LICENSE`](LICENSE).
