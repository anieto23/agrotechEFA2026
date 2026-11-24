# Documentos del equipo

Aquí van los **documentos de texto** que escribimos o consultamos: informes, investigación,
apuntes, fuentes de los datos de cultivos, normativa… En Markdown (`.md`), Word (`.docx`),
LibreOffice (`.odt`) o PDF.

- Los documentos oficiales del proyecto (arquitectura, contrato, registro) siguen en `docs/`,
  fuera de esta carpeta, para que el jurado los encuentre a la primera.
- Tablas, fotos, medidas y la presentación no van aquí, sino en [`data/`](../../data/README.md).
- Puedes crear subcarpetas por tema (nombre corto, en minúsculas y sin tildes).

## Normas
- **Nada de datos personales, contraseñas ni claves.**
- **Archivos de menos de 5 MB.** Si es más grande, deja aquí un `.md` con el enlace.
- **Pon de dónde sale cada dato**, sobre todo los valores de cultivos: no se inventan. Si el
  documento es de otra persona o de una web, comprueba que se puede compartir.
- **Un Word o un PDF, una persona cada vez:** GitHub no sabe juntar los cambios de dos
  personas en el mismo `.docx`. Si varias lo vais a editar a la vez, mejor en `.md`.

`tests/test_carpetas.py` falla si queda un Word o un PDF fuera de `docs/`, y dice a dónde moverlo.
