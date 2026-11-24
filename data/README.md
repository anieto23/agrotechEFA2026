# Carpeta de datos

Aquí va **todo lo que no es código**: documentos, tablas, fotos, medidas, la presentación…
Así nadie tiene que buscar archivos por todo el proyecto. Si no sabes dónde poner algo que
no es código, va aquí.

| Carpeta | Qué va dentro | Ejemplos |
|---|---|---|
| `data/` (directamente) | Archivos que **lee la app**. No los muevas: el código los busca ahí | `cultivos.json` (lo usa el riego de D) |
| `data/documentos/` | Documentos de consulta y fuentes, con su origen | PDF de rangos de cultivo, apuntes, normativa |
| `data/tablas/` | Hojas de cálculo y datos en tabla | `.csv`, `.xlsx`, `.ods`, medidas reales de sensores |
| `data/imagenes/` | Fotos y capturas (no las que muestra la web) | fotos de la parcela o del montaje, capturas del panel |
| `data/presentacion/` | Material de la entrega y de la final | diapositivas, vídeo, póster |

Las subcarpetas se crean al guardar el primer archivo (git no guarda carpetas vacías). Si
falta una que necesitas, créala con un nombre corto, en minúsculas y sin tildes.

**Fuera de `data/` solo quedan dos excepciones:**
- `assets/`: imágenes que **muestra la web** (logo, iconos). Reflex solo las encuentra ahí.
- `docs/`: los documentos del proyecto en Markdown (`.md`): arquitectura, contrato, registro…

`tests/test_carpetas.py` falla si alguien deja un documento, tabla, imagen o vídeo fuera de
estas carpetas, y dice cuál es y dónde moverlo.

## Normas
- **Nada de datos personales, contraseñas ni claves** (eso va en `.env`, que no se sube).
- **Archivos de menos de 5 MB.** Un vídeo o un PDF enorme se comparte por otro lado y aquí se
  deja el enlace en un `.md`.
- **Pon de dónde sale cada dato** (enlace o referencia), sobre todo los valores de cultivos:
  no se inventan. Si un documento es de otra persona o web, comprueba que se puede compartir.
- No metas aquí `agrotech.db` ni `claves_demo.json`: son de cada ordenador.
