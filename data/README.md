# Carpeta de datos

Aquí van los **datos y el material** que no son código ni documentos de texto: tablas, fotos,
medidas, la presentación… Los documentos de texto van en
[`docs/documentos/`](../docs/documentos/README.md).

| Carpeta | Qué va dentro | Ejemplos |
|---|---|---|
| `data/` (directamente) | Archivos que **lee la app**. No los muevas: el código los busca ahí | `cultivos.json` (lo usa el riego de D), `municipios.json` (provincias y municipios del INE a 1-ene-2026) |
| `data/tablas/` | Hojas de cálculo y datos en tabla | `.csv`, `.xlsx`, `.ods`, medidas reales de sensores |
| `data/imagenes/` | Fotos y capturas (no las que muestra la web) | fotos de la parcela o del montaje, capturas del panel |
| `data/presentacion/` | Material de la entrega y de la final | diapositivas, vídeo, póster |

Las subcarpetas se crean al guardar el primer archivo (git no guarda carpetas vacías). Si
falta una que necesitas, créala con un nombre corto, en minúsculas y sin tildes.

Las imágenes que **muestra la web** (logo, iconos) van en `assets/`: Reflex solo las busca ahí.

`tests/test_carpetas.py` falla si queda una tabla, imagen o vídeo fuera de `data/` o `assets/`,
y dice a dónde moverlo.

## Normas
- **Nada de datos personales, contraseñas ni claves** (eso va en `.env`, que no se sube).
- **Archivos de menos de 5 MB.** Un vídeo enorme se comparte por otro lado y aquí se deja el
  enlace en un `.md`.
- **Pon de dónde sale cada dato** (enlace o referencia): los valores de cultivos no se inventan.
- No metas aquí `agrotech.db` ni `claves_demo.json`: son de cada ordenador.
