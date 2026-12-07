# agrotechEFA2026
Proyecto de EFA El Soto para el Reto Agrotech 2026

App para dibujar la parcela a escala, colocar sus sensores, comparar cada lectura con
los valores óptimos del cultivo y actuar desde el móvil. Idea completa y fases en
[`docs/IDEA-PROYECTO.md`](docs/IDEA-PROYECTO.md). Cómo ha evolucionado el trabajo:
[`docs/EVOLUCION.md`](docs/EVOLUCION.md). Documentos del equipo:
[`docs/documentos/`](docs/documentos/README.md); tablas, fotos y presentación: [`data/`](data/README.md).

## Instalación

Requiere Python 3.11 o superior.

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows (en Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest                  # comprobar que todo funciona
python -m reflex run              # web en http://localhost:3000
```

## Base de datos

Tablas, API y funciones descritas en [`docs/contrato.md`](docs/contrato.md); el código está en
`agrotechEFA2026/db/`. Por defecto usa SQLite (`agrotech.db`, uno en cada ordenador); para
usar otra base (PostgreSQL de Supabase, MySQL…), define `AGROTECH_DB_URL` en el `.env`.

### Base de datos en Supabase (PostgreSQL en la nube)

1. En [supabase.com](https://supabase.com) crea un proyecto (plan gratuito) y apunta la
   contraseña de la base de datos.
2. Pulsa **Connect** → **Session pooler** y copia la URL (la «Direct connection» solo va por
   IPv6 y en muchas redes no conecta).
3. Copia `.env.example` como `.env` y pon `AGROTECH_DB_URL=<esa URL>?sslmode=require`,
   cambiando `[YOUR-PASSWORD]` por la contraseña. El `.env` no se sube a GitHub.
4. `python -m agrotechEFA2026.db.migrar` crea las tablas; `python -m agrotechEFA2026.db.seed`
   añade los datos de ejemplo.

Para programar, mejor cada uno con su SQLite: si alguien prueba en su rama una migración que
aún no está en `main`, la base compartida pasa a una versión que los demás no tienen y su app
no arranca hasta que la unan. Supabase es para la demo y la entrega. El plan gratuito se
pausa tras una semana sin uso: se reactiva desde el panel.

Datos de ejemplo (2 usuarios, las 3 parcelas del simulador y 15 sensores):

```bash
python -m agrotechEFA2026.db.seed
```

Muestra las contraseñas de `agricultor` y `tecnico` si no están en `AGROTECH_PASS_FARMER` /
`AGROTECH_PASS_TECHNICIAN`, y guarda las claves de los aparatos en `claves_demo.json` para
el simulador (`--claves claves_demo.json`).

## Acceso de usuarios

La aplicación abre `/login` cuando no hay una sesión iniciada. Desde esa página se puede
iniciar sesión o registrar una cuenta nueva; los registros se crean con el rol de agricultor
y las contraseñas se guardan con hash. Para empezar, también se pueden usar las cuentas de
ejemplo creadas por `db.seed`.

Los 100 cultivos con su pH y temperatura óptimos (FAO ECOCROP, con la ficha de cada uno como
fuente):

```bash
python -m agrotechEFA2026.db.cargar_rangos
```

La humedad no tiene óptimo de cultivo con fuente: cada agricultor pone sus **límites de aviso** en
el sector (dependen de su tierra). Sin límite, la medida se ve pero no avisa.

Cada parcela se divide en **sectores** (zonas con su cultivo y como mucho un sensor de cada
tipo). Si se dibuja a mano, guarda también su contorno.

### Migraciones (cambiar las tablas sin perder datos)

Los cambios de tablas se guardan como «recetas» en `migrations/versions/` (Alembic). La app
aplica las que falten al arrancar; también se puede hacer a mano:

```bash
python -m agrotechEFA2026.db.migrar                          # poner agrotech.db al día
python -m agrotechEFA2026.db.migrar nueva "añade X a Y"      # tras cambiar db/models.py
python -m agrotechEFA2026.db.migrar unir                     # si dos personas crearon una a la vez
```

Quien cambie `db/models.py` sube también su migración (los tests fallan si falta).

## API REST

La API (FastAPI) va dentro de la app de Reflex, en el puerto 8000. Con la app en marcha, la
documentación interactiva está en http://127.0.0.1:8000/docs.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/sensors/{sensor_id}/data` | Guarda una lectura (cabecera `X-API-Key` del aparato) y crea la alerta si sale del rango |
| `GET /api/device` | Sensores del sector de esa clave y su última medida |
| `GET /api/device/actions` | Órdenes que el aparato tiene que hacer (regar, ventilar...) |
| `PATCH /api/actions/{id}` | El aparato avisa de que empieza (`running`) o termina (`done` / `failed`) una orden |

Ejemplo:

```bash
curl -X POST http://127.0.0.1:8000/api/sensors/3/data -H "X-API-Key: <clave>" -H "Content-Type: application/json" -d '{"value": 31.5, "type": "soil_moisture", "unit": "%"}'
```

Respuesta `201`: `{"id": 1, "sensor_id": 3, "timestamp": "...Z", "value": 31.5, "alert": {"type": "LOW", "message": "..."}}`.
Errores: `401` clave incorrecta, `404` sensor inexistente, `422` datos no válidos; siempre `{"detail": "<motivo>"}`.

Probar con el simulador (solo la parte de servidor, sin la web):

```bash
python -m reflex run --backend-only
python scripts/gen_sample_data.py --historico 1 --url http://127.0.0.1:8000 --claves claves_demo.json
```

En Windows usa `127.0.0.1` y no `localhost`: con `localhost` cada envío tarda unos 2 segundos más.

### Sensor manual (escribir las medidas a mano)

Un aparato de mentira con ventana, para la demo o para provocar una alerta a propósito:

```bash
python scripts/sensor_manual.py --url http://127.0.0.1:8000
```

1. El programa muestra su **clave**: pulsa «Copiar clave».
2. En Agrotech, abre el sector → **Conectar aparato** → pega la clave → «Conectar».
3. En el programa, «Comprobar» (pide a `GET /api/device` los sensores del sector), elige la
   medida, escribe el valor y «Enviar». Llega por `POST /api/sensors/{id}/data` con
   `sensor_id, timestamp, type, value, unit`, como un sensor real, y en pantalla se ve si ha
   creado un aviso.

**Avisos.** Una medida fuera de los límites crea un aviso (campana). Al pulsarlo lleva al sector y
sale de la lista; el sector sigue marcado hasta que la medida vuelve a lo normal (por ejemplo, al
regar), y entonces el aviso se resuelve solo. Mientras el problema siga, no se repite.

La clave se guarda en `sensor_manual.json` (no se sube); `--nueva-clave` crea otra. Con la app
arrancada con `--single-port`, la dirección es `http://127.0.0.1:3000`.

### Control a distancia y automatización

Debajo de cada medida del sector hay botones para corregirla. **Invernadero:** regar (humedad
del suelo), calentar o ventilar (temperatura), nebulizar o ventilar (humedad del aire), encender
luces o sombrear (luz). **Exterior:** solo regar y sombrear. El pH no se controla, y la tierra
encharcada tampoco (solo se deja de regar y se espera).

El botón crea una orden «Esperando al aparato». El sensor manual hace también de aparato de
riego, calefacción, luces...: cada 2 s pide sus órdenes, avisa de que empieza y envía medidas que
suben o bajan poco a poco (cada minuto de orden dura 1 s; los efectos son de demostración, no
datos agronómicos). En el panel se ve la barra de la medida moverse con «Subiendo» o «Bajando», y
la orden pasa a «En marcha» y a «Hecha». Una orden que espera o está en marcha se puede
**cancelar** (si el aparato no responde, por ejemplo), y el aparato la para. Las órdenes
contrarias no van a la vez: mientras se calienta, «Ventilar» sale con candado.

Con **Automatización** activada en el sector, cada aviso nuevo manda solo la orden que lo
corrige (p. ej. tierra seca → regar), marcada como «Automática». El aviso se guarda igual en el
historial. La migración `0008` añade `automation` a los sectores y `sector_id`, `origin` y
`started_at` a las órdenes.

## Panel de control

La aplicación registra la página principal desde `agrotechEFA2026/agrotechEFA2026.py`.
El panel en `agrotechEFA2026/pages/dashboard.py` carga desde la base las parcelas visibles
para la cuenta, sus sectores, cultivos, últimas lecturas y alertas pendientes. Los cambios
de parcelas, sectores, cultivos y sensores se guardan en la base seleccionada por
`AGROTECH_DB_URL` (SQLite local por defecto; PostgreSQL/Supabase si se configura).
El agricultor puede crear parcelas de interior o exterior, dibujar contornos y sectores,
asignar cultivos y gestionar sensores; el técnico puede consultar los datos compartidos.
Al eliminar una parcela o sector también se eliminan sus datos dependientes.

La parcela se crea en 5 pasos: tipo (tarjetas Interior / Exterior), nombre y ubicación,
superficie, contorno y sectores. Provincia y municipio se eligen de la lista oficial del INE
(`data/municipios.json`). Al dibujar un sector se pueden marcar puntos fuera de la parcela o
encima de otro sector: se guarda solo la parte libre dentro de la parcela (con `shapely`).

Los contornos dibujados de parcelas y sectores se guardan como vértices JSON normalizados
en la cuadrícula 0–100; no representan coordenadas geográficas ni distancias reales. Los
sectores con `outline` vacío siguen usando límites rectangulares. Las medias ignoran
sectores sin lectura para esa magnitud. Los valores óptimos se muestran solo si existen en
la tabla de cultivos y rangos; no se inventan umbrales.

Al abrir una parcela se consulta el tiempo actual para su municipio mediante Open-Meteo
(si el servicio no conoce un pueblo pequeño, se usa la capital de la provincia y se avisa);
el widget muestra temperatura, sensación térmica, humedad, precipitación y viento, e
incluye la atribución CC BY 4.0. El acceso gratuito de Open-Meteo es para uso no comercial.
La migración `0004` añade el contorno opcional de los sectores sin alterar los sectores
rectangulares existentes. La aplicación aplica las migraciones pendientes al arrancar;
antes de arrancar contra una base Supabase compartida, avisa al equipo porque se actualizará
su esquema.
