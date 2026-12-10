# Biblioteca de cuadernos de repaso

Cuadernos de repaso gamificados (un HTML autosuficiente por tema) publicados con GitHub Pages.
El niño abre la portada, elige asignatura y tema, y juega. El progreso se guarda en su navegador.

## Publicar un cuaderno

```bash
python herramientas/publicar.py RUTA/al/cuaderno.html --asignatura "Matemáticas" --tema "Tema 5 · Fracciones" \
    --titulo "Nombre del juego" --emoji "🍕" --descripcion "Qué se repasa" --subir
```

El archivo siempre se llama `cuadernos/<asignatura>/tema-<N>.html`: el número sale de `--tema`, que tiene que empezar por «Tema N» (también en inglés: nada de «Unit»). El título del tema solo aparece en la portada.

El comando revisa la privacidad, copia el cuaderno, regenera la portada, hace un commit con la dirección anónima de GitHub, lo sube y espera a que la web se actualice.

## Privacidad

- Solo se publica el HTML de cada cuaderno, nunca fotos ni apuntes. El `.gitignore` es una lista blanca: fuentes, fotos, capturas, apuntes y OCR no pueden entrar en el repositorio.
- Los datos personales de un cuaderno van en el bloque `/*PRIVADO*/ … /*FIN-PRIVADO*/`, que se vacía al publicar.
- Si se detecta un email, un teléfono, un DNI, una ruta del ordenador, un enlace privado, una fecha, una foto incrustada o un nombre de `~/.cuadernos-privado.txt`, **no se publica**.
- `python herramientas/publicar.py --auditar` revisa todo lo que ya está publicado.

La rama publicada es `gh-pages`.
