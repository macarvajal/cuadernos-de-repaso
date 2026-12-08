#!/usr/bin/env python3
"""Añade (o actualiza) un cuaderno en la biblioteca y regenera la portada.

Uso:
  python herramientas/publicar.py RUTA.html --asignatura "Matemáticas" --tema "Tema 4 · Ángulos" \
      --titulo "La Brújula del Capitán" [--emoji 🧭] [--descripcion "..."] [--curso "6.º Primaria"]
  python herramientas/publicar.py --solo-portada        # regenera index.html desde catalogo.json

Después: git add -A && git commit && git push (la web se actualiza sola en 1-2 minutos).
"""
import argparse, datetime, html, json, os, re, shutil, sys, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGO = os.path.join(RAIZ, "catalogo.json")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

COLORES = {"matemáticas": "#2a7bc0", "lengua": "#c0392b", "ciencias": "#2f9e5b", "science": "#2f9e5b",
           "inglés": "#7d3c98", "francés": "#d35400", "sociales": "#b7950b"}
EMOJIS = {"matemáticas": "📐", "lengua": "📖", "ciencias": "🔬", "science": "🔬", "inglés": "🇬🇧", "francés": "🇫🇷", "sociales": "🌍"}

# Lo que no debe salir en una web pública
SENSIBLE = [
    (r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}\b", "un email"),
    (r"claude\.ai/(code/)?artifact", "un enlace a un artefacto privado de claude.ai"),
    (r"window\.claude", "código que solo funciona dentro de claude.ai"),
    (r"C:\\\\Users|C:/Users|/home/\w+", "una ruta de tu ordenador"),
]


def slug(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def cargar():
    if os.path.exists(CATALOGO):
        return json.load(open(CATALOGO, encoding="utf-8"))
    return {"titulo": "Biblioteca de cuadernos de repaso", "cuadernos": []}


def revisar(texto, nombres_extra):
    avisos = []
    for patron, que in SENSIBLE:
        m = re.search(patron, texto)
        if m:
            avisos.append(f"contiene {que}: «{m.group(0)[:60]}»")
    for n in nombres_extra:
        if n and re.search(r"\b" + re.escape(n) + r"\b", texto, re.I):
            avisos.append(f"contiene el nombre «{n}»")
    if not re.search(r"</(html|body|script)>\s*$", texto, re.I):
        avisos.append("parece incompleto (no termina en </html>, </body> ni </script>)")
    return avisos


def envolver(texto):
    """Los cuadernos hechos como artefacto de claude.ai son fragmentos: les pone la página completa."""
    if re.match(r"\s*<!doctype", texto, re.I):
        return texto
    t = re.search(r"<title>(.*?)</title>", texto, re.S)
    cabeza = ('<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="UTF-8">\n'
              '<meta name="viewport" content="width=device-width, initial-scale=1">\n')
    if not t:
        cabeza += "<title>Cuaderno de repaso</title>\n"
    return cabeza + "</head>\n<body>\n" + texto + "\n</body>\n</html>\n"


def portada(cat):
    hoy = datetime.date.today()
    por_asig = {}
    for c in cat["cuadernos"]:
        por_asig.setdefault(c["asignatura"], []).append(c)
    secciones = []
    for asig in sorted(por_asig, key=lambda a: a.lower()):
        color = COLORES.get(asig.lower(), "#555")
        tarjetas = []
        for c in sorted(por_asig[asig], key=lambda c: c["fecha"], reverse=True):
            nuevo = (hoy - datetime.date.fromisoformat(c["fecha"])).days <= 7
            tarjetas.append(f'''<a class="cuaderno" href="{html.escape(c["archivo"])}" style="--c:{color}">
  <span class="em">{c["emoji"]}</span>
  <span class="tema">{html.escape(c["tema"])}{' <span class="nuevo">¡Nuevo!</span>' if nuevo else ''}</span>
  <b>{html.escape(c["titulo"])}</b>
  <span class="desc">{html.escape(c.get("descripcion", ""))}</span>
  <span class="jugar">Jugar ▶</span></a>''')
        secciones.append(f'<section><h2 style="color:{color}">{EMOJIS.get(asig.lower(), "📚")} {html.escape(asig)}</h2><div class="rejilla">{"".join(tarjetas)}</div></section>')
    total = len(cat["cuadernos"])
    return f'''<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(cat["titulo"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@600;800&family=Nunito:wght@600;800&display=swap" rel="stylesheet">
<style>
:root{{--fondo:#fff8ec;--tinta:#2d2a26;--suave:#6f6a62;--tarjeta:#fff}}
@media (prefers-color-scheme:dark){{:root{{--fondo:#1d1b19;--tinta:#f3efe8;--suave:#b8b1a6;--tarjeta:#2a2725}}}}
*{{box-sizing:border-box}}body{{margin:0;font-family:Nunito,"Segoe UI",sans-serif;background:var(--fondo);color:var(--tinta)}}
.wrap{{max-width:1000px;margin:0 auto;padding:24px 16px 60px}}
h1{{font-family:"Baloo 2",sans-serif;font-size:clamp(30px,6vw,46px);margin:0}}
h2{{font-family:"Baloo 2",sans-serif;font-size:28px;margin:34px 0 10px}}
.intro{{color:var(--suave);font-size:17px;max-width:680px}}
.rejilla{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px}}
.cuaderno{{display:flex;flex-direction:column;gap:4px;background:var(--tarjeta);color:var(--tinta);text-decoration:none;border-radius:18px;padding:16px;
  border-top:8px solid var(--c);box-shadow:0 4px 14px rgba(0,0,0,.1);transition:transform .15s}}
.cuaderno:hover,.cuaderno:focus{{transform:translateY(-3px);outline:none;box-shadow:0 8px 20px rgba(0,0,0,.16)}}
.em{{font-size:40px;line-height:1}}.tema{{color:var(--suave);font-weight:800;font-size:14px}}
.cuaderno b{{font-family:"Baloo 2",sans-serif;font-size:22px;line-height:1.15}}.desc{{color:var(--suave);font-size:14px}}
.jugar{{margin-top:auto;padding-top:8px;color:var(--c);font-weight:800}}
.nuevo{{background:#f2b632;color:#3b2600;border-radius:99px;padding:1px 8px;font-size:12px;margin-left:4px}}
.nota{{margin-top:40px;color:var(--suave);font-size:14px;border-top:1px solid rgba(128,128,128,.3);padding-top:14px}}
@media (prefers-reduced-motion:reduce){{.cuaderno{{transition:none}}}}
</style></head><body><div class="wrap">
<h1>📚 {html.escape(cat["titulo"])}</h1>
<p class="intro">Elige tu asignatura y tu tema, ¡y a jugar! Tu progreso se guarda solo en este ordenador. Usa siempre el mismo navegador.</p>
{"".join(secciones) if secciones else "<p>Aún no hay cuadernos.</p>"}
<p class="nota">{total} cuaderno{"s" if total != 1 else ""} · Actualizado el {hoy.strftime("%d/%m/%Y")}</p>
</div></body></html>
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="?")
    ap.add_argument("--asignatura")
    ap.add_argument("--tema")
    ap.add_argument("--titulo")
    ap.add_argument("--emoji")
    ap.add_argument("--descripcion", default="")
    ap.add_argument("--curso", default="6.º Primaria")
    ap.add_argument("--nombres", default="", help="nombres a vigilar separados por comas (p. ej. el del niño)")
    ap.add_argument("--forzar", action="store_true", help="publicar aunque haya avisos")
    ap.add_argument("--solo-portada", action="store_true")
    a = ap.parse_args()
    cat = cargar()
    if not a.solo_portada:
        if not (a.html and a.asignatura and a.tema and a.titulo):
            sys.exit("Faltan datos: RUTA.html --asignatura --tema --titulo")
        texto = open(a.html, encoding="utf-8").read()
        avisos = revisar(texto, [n.strip() for n in a.nombres.split(",")])
        if avisos:
            print("AVISOS antes de publicar:\n - " + "\n - ".join(avisos))
            if not a.forzar:
                sys.exit("No se ha publicado. Corrige el HTML o repite con --forzar si es intencionado.")
        rel = f"cuadernos/{slug(a.asignatura)}/{slug(a.tema)}.html"
        destino = os.path.join(RAIZ, rel)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        open(destino, "w", encoding="utf-8").write(envolver(texto))
        entrada = {"asignatura": a.asignatura, "tema": a.tema, "titulo": a.titulo, "curso": a.curso,
                   "emoji": a.emoji or EMOJIS.get(a.asignatura.lower(), "📚"), "descripcion": a.descripcion,
                   "archivo": rel, "fecha": datetime.date.today().isoformat()}
        previa = next((c for c in cat["cuadernos"] if c["archivo"] == rel), None)
        if previa:
            cat["cuadernos"].remove(previa)
        cat["cuadernos"].append(entrada)
        json.dump(cat, open(CATALOGO, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(("Actualizado: " if previa else "Añadido: ") + rel)
    open(os.path.join(RAIZ, "index.html"), "w", encoding="utf-8").write(portada(cat))
    open(os.path.join(RAIZ, ".nojekyll"), "w").close()
    print("Portada regenerada:", len(cat["cuadernos"]), "cuadernos")


if __name__ == "__main__":
    main()
