# Biblioteca de cuadernos de repaso

Cuadernos de repaso gamificados (un HTML autosuficiente por tema) publicados con GitHub Pages.
El niño abre la portada, elige asignatura y tema, y juega. El progreso se guarda en su navegador.

## Añadir o actualizar un cuaderno

```bash
python herramientas/publicar.py RUTA/al/cuaderno.html --asignatura "Matemáticas" --tema "Tema 5 · Fracciones" \
    --titulo "Nombre del juego" --emoji "🍕" --descripcion "Qué se repasa"
git add -A && git commit -m "Añade Matemáticas tema 5" && git push
```

Antes de copiar el cuaderno, el script revisa que no tenga emails, rutas del ordenador ni enlaces privados de claude.ai.
Si es un fragmento de artefacto de claude.ai, lo envuelve en una página completa. Después regenera `index.html` a partir de `catalogo.json`.
La web se actualiza sola 1 o 2 minutos después del push.

La rama publicada es `gh-pages`.
