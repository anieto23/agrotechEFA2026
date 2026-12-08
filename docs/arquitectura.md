# Arquitectura

## Aplicación y panel

- `agrotechEFA2026/agrotechEFA2026.py` crea la aplicación Reflex y registra la página principal.
- `agrotechEFA2026/pages/login.py` contiene el inicio de sesión y el registro; las rutas del
  panel redirigen a esa página cuando no hay una sesión autenticada.
- `agrotechEFA2026/state/auth_state.py` mantiene la identidad en el estado del servidor por
  sesión. `agrotechEFA2026/db/usuarios.py` comprueba credenciales y registra agricultores,
  guardando las contraseñas con hash.
- `agrotechEFA2026/pages/dashboard.py` compone el listado de parcelas, el resumen y las vistas de parcela y sector.
- `agrotechEFA2026/state/dashboard_state.py` carga por sesión las parcelas visibles, sectores,
  cultivos, últimas lecturas y alertas pendientes mediante `db/consultas.py`. También guarda
  las altas, cambios y eliminaciones con las funciones de consultas; los permisos se verifican
  en la base de datos. El técnico ve los datos compartidos sin controles de edición. El estado
  presenta carga y errores de conexión. La consulta meteorológica se ejecuta en segundo plano.
- `agrotechEFA2026/services/municipios.py` lee `data/municipios.json` (INE, 1-ene-2026) para
  elegir provincia y municipio al crear una parcela.
- `agrotechEFA2026/services/meteorologia.py` encuentra las coordenadas del municipio y la
  provincia con Open-Meteo Geocoding (acepta nombres bilingües y los nombres de provincia del
  servicio; si no lo encuentra, usa la capital y lo indica) y obtiene sus condiciones actuales. El widget atribuye
  los datos a Open-Meteo bajo CC BY 4.0; el acceso gratuito del proveedor es no comercial.
- `agrotechEFA2026/components/parcel_map.py` muestra la forma de una parcela y permite abrir
  sectores rectangulares o con contorno dibujado.
- `agrotechEFA2026/components/sensor_card.py` contiene la tarjeta reutilizable de lectura.
- `agrotechEFA2026/components/colors.py` centraliza los colores usados por el panel.
- `agrotechEFA2026/components/cuenta.py`: botón y ventana «Mi cuenta» (foto, nombre, contraseña, salir); las comprobaciones están en `db/usuarios.py`.
- `agrotechEFA2026/components/estilo.py` (tarjeta y títulos comunes) y `assets/agrotech.css` (cristal, animaciones y fondo; sin animaciones si el sistema pide reducir movimiento).

El panel trabaja con datos de la cuenta autenticada. Las parcelas y sectores dibujados guardan
sus vértices en JSON normalizado (0–100); para los sectores, `outline` es opcional y vacío
significa que se usan los límites rectangulares existentes. Al guardar un sector nuevo, el panel
recorta el dibujo con `shapely` a la parte libre dentro de la parcela (sin solapes; si queda
partido, el trozo mayor). Los dibujos no representan coordenadas
reales ni están a escala. La media de cada magnitud incluye los sectores que sí tienen una
lectura y excluye los que no tienen sensor o dato disponible. Las opciones de cultivo salen
de `crops`; los rangos solo se usan cuando están guardados con una fuente.

## Base de datos

- `agrotechEFA2026/db/models.py`: tablas del contrato con **SQLModel** (lo que recomienda Reflex 0.10 para apps nuevas), tipos de medida —incluido pH en su escala 0–14, sin óptimos de cultivo inventados— y acciones permitidas según la parcela sea de interior o exterior.
- `agrotechEFA2026/db/session.py`: conexión. SQLite por defecto; para cambiar de motor basta `AGROTECH_DB_URL` en el `.env` (p. ej. PostgreSQL de Supabase, con el driver psycopg 3). Las migraciones valen para los dos motores.
- `agrotechEFA2026/db/seguridad.py`: contraseñas con PBKDF2-SHA256 y claves de aparatos con SHA-256 (solo librería estándar).
- `agrotechEFA2026/db/seed.py`: datos de ejemplo con los mismos ids que el simulador.
- `agrotechEFA2026/db/consultas.py`: funciones que usa la interfaz para leer y guardar. Comprueban permisos y validan las reglas de cada operación; la geometría dibujada además se valida en el estado del panel antes de persistirla.

- `agrotechEFA2026/db/lecturas.py`: valida y guarda las lecturas de los aparatos (clave del sector, tipo, unidad, rango y fecha) y crea una alerta si salen del umbral o del óptimo, sin repetirla mientras haya otra igual sin leer.
- `agrotechEFA2026/db/acciones.py`: órdenes a distancia. `CORRECCIONES` (en `models.py`) dice qué orden corrige cada aviso y `ACCIONES_POR_TIPO` cuáles valen en interior o exterior. Si el sector tiene la automatización activa, `db/lecturas.py` llama a `automatizar()` al crear un aviso y se crea la orden con `origin="auto"` (sin repetir una igual pendiente o en marcha). El aparato las recoge y cambia su estado `pending → running → done/failed`; mientras, sus lecturas muestran el efecto. El panel relee el sector cada 2 s mientras hay órdenes activas (cada 5 s si solo está la automatización) en un evento de fondo de Reflex; si esa vigilancia deja de dar señales (o la app se reinicia), la siguiente la sustituye. Las órdenes que nadie recoge caducan (`expired`) y sin sensor conectado no se crean.

- `agrotechEFA2026/db/migrar.py` y `migrations/`: migraciones con **Alembic** sobre `SQLModel.metadata`. La app aplica las pendientes al arrancar (`actualizar_bd()`), así un cambio de tablas no borra datos. La configuración no va en un `alembic.ini` en la raíz porque Reflex usa ese nombre para su propio sistema. En SQLite se usa el modo *batch* (copia la tabla por dentro para poder cambiar columnas). Una base creada antes de las migraciones se adopta como revisión `0001` si ya tiene sectores. La `0002` añade el contorno de las parcelas dibujadas; `0003` incorpora municipio y provincia
obligatorios para nuevas parcelas, dejando esos campos vacíos (sin inventar ubicaciones) en
los registros antiguos. La `0004` añade `sectors.outline` nullable para conservar los sectores
poligonales dibujados junto a los rectangulares anteriores. La `0005` añade nombre visible y foto a
`users`; la `0006` y la `0007`, el estado resuelto de las alertas (con su hora) y el cultivo propio
del sector; la `0008`, la automatización de los sectores y el sector, origen y hora de inicio de
las órdenes; la `0009`, cuándo habló por última vez el sensor de cada sector.

## API REST

`agrotechEFA2026/api/` es una app **FastAPI** que Reflex monta junto a la suya con `rx.App(api_transformer=api)` (así una sola app sirve la web y la API). Las rutas solo traducen HTTP ↔ funciones de `db/`: la lógica está en `db/` para poder probarla sin servidor. Un aparato puede traer su propia clave (`scripts/sensor_manual.py`): se conecta al sector desde el panel y `GET /api/device` le dice qué sensores tiene. Los errores de validación se devuelven como `{"detail": "<texto>"}`, como pide el contrato.

Decisiones: la parcela guarda superficie y forma; sus sectores persistentes pueden ser rectangulares o poligonales (en % del plano), cada uno con su cultivo y como mucho un sensor de cada tipo. Una parcela dibujada guarda su contorno como lista de vértices en % (JSON), sin cruces; los sensores de un sector comparten la clave de su aparato; las fechas se guardan en UTC con zona horaria; los rangos óptimos de cultivo van en tabla aparte y con fuente obligatoria (no se inventan). Las tablas no validan rangos: lo hacen las funciones de acceso y la API.
