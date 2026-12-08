# Evolución del trabajo

Registro de cómo ha ido creciendo el proyecto, como piden las bases del reto. Lo más reciente, arriba.
**Cada PR añade aquí una línea** (fecha, quién, qué y número de PR). El detalle está en el historial de GitHub.

## 8-dic-2026
- **efapro (A, datos):** sin sensor conectado ya no se pueden mandar órdenes (el sector dice «Sensor conectado» o «Sensor sin conexión» y, al pulsar, un aviso explica qué hacer); una orden que nadie recoge en 2 minutos pasa sola a «Sin respuesta» (migración 0009: `device_seen_at` en `sectors`). «Conectar aparato» pasa a «Conectar sensor». Corregido: tras reiniciar la app, el sector dejaba de actualizarse en directo.
- **efapro (A, datos):** README nuevo para el jurado: guía de instalación desde cero paso a paso (probada clonando en una carpeta vacía), «Si algo falla», estructura del repositorio y funcionamiento. Reflex fijado en 0.10 (con «0.10 o superior» se instalaba la 0.11, no probada); el `Dockerfile` instala ya todas las librerías; la tarjeta «Interior» nombra las luces.
- **efapro (A, datos):** las órdenes se pueden cancelar (botón «Cancelar» mientras esperan o están en marcha; el aparato la para) y no se mandan órdenes contrarias a la vez (calentar y ventilar, nebulizar y ventilar, luces y sombreo): el botón sale con candado. La automatización tampoco lleva la contraria a lo que ha pedido el agricultor.
- **efapro (A, datos):** control a distancia y automatización: bajo cada medida del sector, botones para regar, calentar, ventilar, nebulizar, encender luces o sombrear según sea invernadero (todo menos el pH) o exterior (regar y sombrear); el sensor manual cumple las órdenes y la medida sube o baja poco a poco en el panel con una barra animada. Con la automatización del sector activa, cada aviso manda solo la orden que lo corrige y el aviso se guarda en el historial (migración 0008: `automation` en `sectors`; `sector_id`, `origin` y `started_at` en `actions`; API `GET /api/device/actions` y `PATCH /api/actions/{id}`). Dibujar los sectores por primera vez es más visual: guía de 3 pasos con iconos, leyenda de colores y los sectores nuevos como etiquetas.

## 7-dic-2026
- **efapro (A, datos):** crear parcela por pasos y más visual (5 pasos con iconos: primero dos tarjetas Interior / Exterior, luego nombre y ubicación, superficie con tamaños rápidos, contorno y sectores); provincia y municipio se eligen de la lista oficial del INE (52 provincias, 8.132 municipios, `data/municipios.json`) y el tiempo busca mejor cada municipio (nombres bilingües y de provincia; si el servicio no lo conoce, usa la capital y lo avisa). Al dibujar sectores ya se pueden marcar puntos fuera de la parcela o encima de otro sector: se guarda solo la parte libre de dentro (librería nueva `shapely`).
- **efapro (A, datos):** «Otro cultivo…» en el sector para escribir un cultivo que no está en la lista (sin datos de la FAO: los avisos usan los límites del agricultor) e «Historial» en la campana con todos los avisos, también los resueltos, con hora, parcela, sector y estado (migración 0007: `custom_crop` en `sectors` y `resolved_at` en `alerts`).
- **efapro (A, datos):** avisos útiles: al pulsar uno lleva a su sector y sale de la lista; se resuelve solo cuando la medida vuelve a lo normal (p. ej. al regar) y no se repite mientras el problema siga (migración 0006: `resolved` en `alerts`). Las claves de aparato ya no empiezan por «-» (fallaba `--clave`).
- **efapro (A, datos):** botón «Mi cuenta» a la derecha de los avisos para cambiar la foto de perfil, el nombre visible y la contraseña, o cerrar sesión (migración 0005: `display_name` y `photo` en `users`). Las etiquetas de los sectores pequeños (p. ej. junto a una diagonal) se resumen para no salirse.
- **efapro (A, datos):** diseño más profesional sin cambiar ninguna función: tema oscuro verde común, tarjetas de cristal, animaciones suaves al aparecer y al pasar el ratón, portada nueva en el inicio de sesión, cabecera fija, carga con tarjetas que brillan y pie de página. Respeta «reducir movimiento» del sistema. Corregido después: el botón de «Iniciar sesión / Registrarse» se descolocaba y los puntos de la cuadrícula de dibujo se movían al pulsarlos.

## 6-dic-2026
- **efapro (A, datos):** los 100 cultivos llevan el pH y la temperatura óptimos de FAO ECOCROP con su ficha como fuente (97 con ficha); se quitan las humedades sin fuente y el agricultor pone sus propios «Límites de aviso» en cada sensor desde el sector.
- **efapro (A, datos):** la humedad del suelo se mide en % de capacidad de campo, como la tabla de cultivos, y ya se compara con el óptimo; nuevo sensor manual (`scripts/sensor_manual.py`) que genera su clave, se conecta al sector desde el panel y envía medidas escritas a mano.
- **efapro (A, datos):** el panel carga mucho más rápido con Supabase (de unos 9 s a 0,7 s por pantalla): lee todo en 11 consultas en vez de 158. Se apuntan las tareas nuevas: contrastar los 100 cultivos, sensor manual y la humedad que no coincide.

## 3-dic-2026
- **anieto23 (B, panel):** carga opcional e idempotente de los 100 rangos del PDF para la demo; quedan marcados como no contrastados. La humedad del suelo (% CC) se conserva como referencia, pero no se compara con el sensor para evitar avisos falsos.

## 1-dic-2026
- **efapro (A, datos):** la app puede usar una base PostgreSQL de Supabase con solo poner su URL en el `.env` (comprobado que las migraciones se traducen bien a PostgreSQL); se apuntan las tareas pendientes para la entrega: crear usuario, menú del usuario con foto, campana de avisos y simulador.

## 24-nov-2026
- **efapro (A, datos):** los documentos de texto del equipo van en `docs/documentos/` y las tablas, fotos y la presentación en `data/`, cada carpeta con su README; las IAs lo saben y un test avisa si algo queda fuera de su sitio.

## 29-oct-2026
- **anieto23 (B, panel):** completa el registro histórico con los cambios de los PR #14–#18.
- **anieto23 (B, panel):** mejora del dibujo manual: los puntos coinciden con la cuadrícula, se distinguen los seleccionados, se mantiene visible la cuadrícula completa al dibujar sectores, se puede abrir cualquier sector y sus nombres quedan centrados. También se mejora la visibilidad de los bordes. (PR #18)
- **anieto23 (B, panel):** dibujo libre de sectores poligonales dentro de las parcelas, con validación para evitar solapamientos y sectores fuera del contorno. Los sectores dibujados se conservan al navegar por el panel durante la sesión. (PR #17)

## 28-oct-2026
- **efapro (A, datos):** la base de datos guarda el contorno de las parcelas dibujadas en el panel (forma `drawn`), con la misma validación que el panel: al menos 3 vértices, dentro del plano y sin cruces. Primera migración real (0002): la base de prueba conservó sus 1164 lecturas. 101 tests. (PR #15)
- **anieto23 (B, panel):** se añade el dibujo manual de parcelas sobre una cuadrícula, con edición de vértices, validación del contorno y actualización del panel y su documentación. (PR #14)
- **efapro (A, datos):** migraciones con Alembic: los cambios de tablas ya no borran datos; la app las aplica al arrancar y los tests avisan si alguien cambia las tablas sin su migración. Probado: añadir una columna a una copia de la base real conservó las 1164 lecturas. 83 tests. (PR #13)
- **efapro (A, datos):** la base de datos se adapta al panel de B: la parcela guarda superficie, forma e interior/exterior, y se divide en sectores con su cultivo y sus sensores. Nuevas funciones para el panel: listar, dividir y cambiar el cultivo de un sector, borrar una parcela con todo lo suyo y generar la clave del aparato de un sector. 77 tests. (PR #12)
- **anieto23 (B, panel):** maqueta del panel con varias parcelas, formas y sectores que se dividen, con cultivo y sensores por sector. (PR #11)

## 28-oct-2026 (D)
- **mhjosemi (D, sensores):** servicios de riego recomendado y avisos; bot de Telegram conectado a la base de datos que informa del estado de parcelas y avisa de nuevas alertas solo al chat configurado en `.env`; exportación CSV/PDF, firmware ESP32, simulador virtual, Docker, documentación y pruebas. (PR #16)

## 27-oct-2026
- **mhjosemi (D, sensores):** recomendación de riego (`services/riego.py`, reglas por cultivo y previsión de Open-Meteo con caché), avisos por Telegram con máximo 1 cada 30 min (`services/telegram.py`), exportar CSV e informe PDF (`services/export.py`), firmware MicroPython del ESP32 y ESP32 virtual como plan B, `docs/hardware.md` y `Dockerfile`. Cifras de cultivos pendientes de validar con el profesorado agrario.

## 26-oct-2026
- **efapro (A, datos):** API REST con FastAPI dentro de Reflex; primera ruta: entrada de lecturas de los sensores con clave del aparato, validación y alertas. Probada con el simulador: 1164 de 1164 lecturas guardadas. 65 tests. Las IAs del equipo comprueban ahora el entorno (Python, dependencias y tests) cada vez que traen lo de los demás. (PR #10)
- **efapro (A, datos):** se crea este registro y la regla de que cada PR añada su línea (`AGENTS.md`). (PR #9)
- **efapro (A, datos):** funciones de acceso a datos para la interfaz, con permisos por usuario y validación (posición dentro de la parcela, umbrales, acciones según interior o exterior). 50 tests. (PR #8)
- **efapro (A, datos):** base de datos con SQLModel: tablas del contrato, conexión, contraseñas y claves con hash y datos de ejemplo con los mismos ids que el simulador. Se corrige la versión de Python pedida (3.15 → 3.11+) y se completan las dependencias. (PR #7)
- **efapro (A, datos):** borrador del contrato de datos y API (`docs/contrato.md`): tablas, endpoints, funciones para la interfaz. (PR #6)
- **efapro:** idea del producto, fases y cosas a tener en cuenta (`docs/IDEA-PROYECTO.md`). (PR #5)
- **anieto23 (B, panel):** la maqueta del panel se separa en página, tarjeta reutilizable y colores; primer `docs/arquitectura.md`. (PR #4)

## 23-oct-2026
- **efapro:** forma de trabajar del equipo: rama corta por tarea, cada uno une su PR, guía de git para principiantes e instrucciones para las IAs. (PR #1, #3)
- **mhjosemi (D, sensores):** simulador de sensores con datos realistas de la Costa Tropical y sus tests (PR #2); scripts de prueba de avisos por Telegram.
- **mhjosemi:** guiones por persona y plan de equipo.
- **anieto23 (B, panel):** primera interfaz de prueba del panel, colores para tema oscuro y logo de Agrotech.

## 22-oct-2026
- **anieto23:** se crea el repositorio y se inicializa el proyecto con Reflex.
