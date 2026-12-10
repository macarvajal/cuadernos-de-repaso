#!/usr/bin/env python3
"""Publica (o actualiza) un cuaderno en la biblioteca web, protegiendo la privacidad.

Uso normal (lo hace todo: revisa, copia, regenera la portada, commit, push y espera a la web):
  python herramientas/publicar.py RUTA.html --asignatura "Matemáticas" --tema "Tema 4 · Ángulos" \
      --titulo "La Brújula del Capitán" [--emoji 🧭] [--descripcion "..."] --subir

Otras órdenes:
  python herramientas/publicar.py RUTA.html ... --revisar      # solo revisa la privacidad, no publica nada
  python herramientas/publicar.py --auditar                    # revisa todos los cuadernos ya publicados
  python herramientas/publicar.py --solo-portada [--subir]     # regenera index.html desde catalogo.json

PRIVACIDAD
- Los datos personales de un cuaderno (fecha del examen, nombre del niño...) deben ir en un único bloque:
      /*PRIVADO*/ const PRIVADO={examen:"2026-11-25",nombre:"..."}; /*FIN-PRIVADO*/
  Al publicar, ese bloque se sustituye por valores vacíos (examen:null, nombre:""). El juego debe funcionar así.
- Si se detecta algo sensible fuera de ese bloque, NO se publica. --permitir REGLA solo para falsos positivos comprobados.
- Los commits de este repositorio usan siempre la dirección anónima de GitHub, nunca el email personal.
- .gitignore funciona como lista blanca: solo se suben los HTML de cuadernos/, la portada y estas herramientas.
  Las fuentes (fotos, capturas, apuntes, OCR, informes) nunca entran en el repositorio.

NOMBRES
- El archivo es siempre cuadernos/<asignatura>/tema-<N>.html, sacado de --tema «Tema N · Título».
"""
import argparse, datetime, html, json, os, re, subprocess, sys, time, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGO = os.path.join(RAIZ, "catalogo.json")
EMAIL_ANONIMO = "4366832+macarvajal@users.noreply.github.com"
NOMBRE_AUTOR = "macarvajal"
REPO = "macarvajal/cuadernos-de-repaso"
URL = "https://macarvajal.github.io/cuadernos-de-repaso/"
NOMBRES_PRIVADOS = os.path.expanduser("~/.cuadernos-privado.txt")  # opcional: un nombre por línea, fuera del repo
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

COLORES = {"matemáticas": "#2a7bc0", "lengua": "#c0392b", "ciencias": "#2f9e5b", "science": "#2f9e5b",
           "inglés": "#7d3c98", "francés": "#d35400", "sociales": "#b7950b"}
EMOJIS = {"matemáticas": "📐", "lengua": "📖", "ciencias": "🔬", "science": "🔬", "inglés": "💂", "francés": "🗼", "sociales": "🌍"}

MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre"
DIAS = "lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo"
# (regla, patrón, descripción). Todas bloquean la publicación.
REGLAS = [
    ("email", r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}\b", "un email"),
    ("telefono", r"(\+34[\s.-]?)?\b[6-9]\d{2}[\s.-]\d{2,3}[\s.-]\d{2,3}(?:[\s.-]\d{2})?\b|\b(?:tel[eé]fono|tlf|m[oó]vil)\W{0,3}\d", "un teléfono"),
    ("dni", r"\b\d{8}[\s-]?[A-HJ-NP-TV-Z]\b", "un DNI"),
    ("ruta", r"[A-Za-z]:\\\\?Users|[A-Za-z]:/Users|/home/\w+|/Users/\w+", "una ruta de tu ordenador"),
    ("artefacto", r"claude\.ai/(?:code/)?artifact", "un enlace a un artefacto privado de claude.ai"),
    ("fecha", rf"\b\d{{1,2}} de (?:{MESES})\b|\b(?:{DIAS})\b[^<\"]{{0,30}}\bexamen|\bexamen\b[^<\"]{{0,40}}\b(?:{DIAS})\b|new Date\(\s*20\d\d\s*,|\b20\d\d-\d\d-\d\d\b", "una fecha (¿del examen?)"),
    ("foto", r"data:image/(?:jpe?g|png|webp);base64,[A-Za-z0-9+/=]{40000,}", "una foto incrustada (¿de su libreta?)"),
    ("claude", r"window\.claude", "código de claude.ai (comprueba que tenga alternativa con localStorage)"),
]


def slug(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def ruta_cuaderno(asignatura, tema):
    """Nombre homogéneo: cuadernos/<asignatura>/tema-<N>.html. El título del tema solo va en el catálogo.

    Siempre «Tema N», también en las asignaturas en inglés (nada de «Unit»). Coincide con el nombre
    del workspace de Orca (tema-N) y la asignatura con el proyecto (sexto-primaria-<asignatura>)."""
    m = re.match(r"\s*tema\s+(\d+)\b", tema, re.I)
    if not m:
        sys.exit(f"El tema debe empezar por «Tema N» (p. ej. «Tema 2 · Let's be green»), no «{tema}».")
    return f"cuadernos/{slug(asignatura)}/tema-{int(m.group(1))}.html"


def cargar():
    if os.path.exists(CATALOGO):
        return json.load(open(CATALOGO, encoding="utf-8"))
    return {"titulo": "Biblioteca de cuadernos de repaso", "cuadernos": []}


def limpiar_privado(texto):
    """Vacía el bloque /*PRIVADO*/ ... /*FIN-PRIVADO*/ (fecha del examen, nombre...)."""
    return re.sub(r"/\*PRIVADO\*/.*?/\*FIN-PRIVADO\*/",
                  '/*PRIVADO*/const PRIVADO={examen:null,nombre:""};/*FIN-PRIVADO*/', texto, flags=re.S)


def nombres_privados(extra):
    ns = [n.strip() for n in (extra or "").split(",") if n.strip()]
    if os.path.exists(NOMBRES_PRIVADOS):
        ns += [l.strip() for l in open(NOMBRES_PRIVADOS, encoding="utf-8") if l.strip() and not l.startswith("#")]
    return ns


def revisar(texto, nombres, permitir):
    """Devuelve la lista de problemas (cada uno bloquea), salvo las reglas permitidas."""
    problemas = []
    for regla, patron, que in REGLAS:
        if regla in permitir:
            continue
        for m in list(re.finditer(patron, texto, re.I))[:3]:
            ctx = re.sub(r"\s+", " ", texto[max(0, m.start() - 40):m.end() + 40])
            problemas.append(f"[{regla}] {que}: «…{ctx}…»")
    for n in nombres:
        if re.search(r"\b" + re.escape(n) + r"\b", texto, re.I):
            problemas.append(f"[nombre] contiene «{n}»")
    if not re.search(r"</(html|body|script)>\s*$", texto, re.I):
        problemas.append("[incompleto] el archivo no termina en </html>, </body> ni </script>")
    return problemas


def envolver(texto):
    """Los cuadernos hechos como artefacto de claude.ai son fragmentos: les pone la página completa."""
    if re.match(r"\s*<!doctype", texto, re.I):
        return texto
    t = re.search(r"<title>(.*?)</title>", texto, re.S)
    cabeza = ('<!DOCTYPE html>\n<html lang="es">\n<head>\n<meta charset="UTF-8">\n'
              '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
              '<meta name="robots" content="noindex, nofollow">\n')
    if not t:
        cabeza += "<title>Cuaderno de repaso</title>\n"
    return cabeza + "</head>\n<body>\n" + texto + "\n</body>\n</html>\n"


def con_noindex(texto):
    if 'name="robots"' in texto:
        return texto
    return re.sub(r"(<head[^>]*>)", r'\1\n<meta name="robots" content="noindex, nofollow">', texto, count=1, flags=re.I)


def clave_guardado(texto):
    m = re.search(r"""(?:const|let|var)\s+(?:APP|KEY|SAVE_KEY|LS|STORAGE_KEY)\s*=\s*["']([^"']+)["']""", texto)
    return m.group(1) if m else None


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


def git(*args, check=True):
    r = subprocess.run(["git", "-C", RAIZ, *args], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)} falló:\n{r.stderr}")
    return r.stdout.strip()


def subir(mensaje):
    # Identidad anónima SIEMPRE en este repositorio público
    git("config", "user.email", EMAIL_ANONIMO)
    git("config", "user.name", NOMBRE_AUTOR)
    git("add", "-A")
    if not git("status", "--porcelain"):
        print("No hay cambios que subir.")
        return
    git("commit", "-q", "-m", mensaje)
    autores = set(git("log", "--format=%ae%n%ce").split())
    if autores - {EMAIL_ANONIMO, "noreply@github.com"}:
        sys.exit("ALTO: hay commits con un email no anónimo en el historial. No se sube nada.")
    git("push", "-q", "origin", "gh-pages")
    print("Subido. Esperando a que GitHub Pages publique la web…")
    for _ in range(40):
        r = subprocess.run(["gh", "api", f"repos/{REPO}/pages/builds/latest", "--jq", ".status"], capture_output=True, text=True)
        estado = r.stdout.strip()
        if estado in ("built", "errored"):
            print(f"Web: {estado} → {URL}")
            return
        time.sleep(10)
    print("La web aún se está publicando; estará lista en unos minutos:", URL)


def auditar(permitir, nombres):
    cat = cargar()
    malos = 0
    for c in cat["cuadernos"]:
        texto = open(os.path.join(RAIZ, c["archivo"]), encoding="utf-8").read()
        p = revisar(texto, nombres, permitir | set(c.get("permitido", [])))
        print(("✗ " if p else "✓ ") + c["archivo"] + ("\n   - " + "\n   - ".join(p) if p else ""))
        malos += bool(p)
    claves = {}
    for c in cat["cuadernos"]:
        k = clave_guardado(open(os.path.join(RAIZ, c["archivo"]), encoding="utf-8").read())
        if k:
            claves.setdefault(k, []).append(c["archivo"])
    for k, v in claves.items():
        if len(v) > 1:
            print(f"✗ clave de guardado repetida «{k}»: {', '.join(v)}")
            malos += 1
    print("Auditoría:", "todo bien" if not malos else f"{malos} problema(s)")
    return malos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="?")
    ap.add_argument("--asignatura"); ap.add_argument("--tema"); ap.add_argument("--titulo")
    ap.add_argument("--emoji"); ap.add_argument("--descripcion", default="")
    ap.add_argument("--curso", default="6.º Primaria")
    ap.add_argument("--nombres", default="", help="nombres a vigilar, separados por comas (además de ~/.cuadernos-privado.txt)")
    ap.add_argument("--permitir", default="", help="reglas a ignorar por falso positivo comprobado, separadas por comas (p. ej. claude)")
    ap.add_argument("--revisar", action="store_true", help="solo revisar la privacidad")
    ap.add_argument("--subir", action="store_true", help="commit anónimo, push y esperar a la web")
    ap.add_argument("--auditar", action="store_true")
    ap.add_argument("--solo-portada", action="store_true")
    a = ap.parse_args()
    permitir = {x.strip() for x in a.permitir.split(",") if x.strip()}
    nombres = nombres_privados(a.nombres)
    if a.auditar:
        sys.exit(1 if auditar(permitir, nombres) else 0)
    cat = cargar()
    if not a.solo_portada:
        if not (a.html and a.asignatura and a.tema and a.titulo):
            sys.exit("Faltan datos: RUTA.html --asignatura --tema --titulo")
        texto = con_noindex(envolver(limpiar_privado(open(a.html, encoding="utf-8").read())))
        problemas = revisar(texto, nombres, permitir)
        rel = ruta_cuaderno(a.asignatura, a.tema)
        k = clave_guardado(texto)
        for c in cat["cuadernos"]:
            if c["archivo"] != rel and k and k == clave_guardado(open(os.path.join(RAIZ, c["archivo"]), encoding="utf-8").read()):
                problemas.append(f"[clave] la clave de guardado «{k}» ya la usa {c['archivo']}")
        if problemas:
            print("NO SE PUBLICA. Problemas de privacidad o de calidad:\n - " + "\n - ".join(problemas))
            sys.exit(2)
        if a.revisar:
            print("Revisión de privacidad: todo bien.")
            return
        destino = os.path.join(RAIZ, rel)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        open(destino, "w", encoding="utf-8").write(texto)
        entrada = {"asignatura": a.asignatura, "tema": a.tema, "titulo": a.titulo, "curso": a.curso,
                   "emoji": a.emoji or EMOJIS.get(a.asignatura.lower(), "📚"), "descripcion": a.descripcion,
                   "archivo": rel, "fecha": datetime.date.today().isoformat()}
        if permitir:
            entrada["permitido"] = sorted(permitir)
        previa = next((c for c in cat["cuadernos"] if c["archivo"] == rel), None)
        if previa:
            cat["cuadernos"].remove(previa)
        cat["cuadernos"].append(entrada)
        json.dump(cat, open(CATALOGO, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(("Actualizado: " if previa else "Añadido: ") + rel)
    open(os.path.join(RAIZ, "index.html"), "w", encoding="utf-8").write(portada(cat))
    open(os.path.join(RAIZ, ".nojekyll"), "w").close()
    print("Portada regenerada:", len(cat["cuadernos"]), "cuadernos")
    if a.subir:
        subir(f"Publica {a.asignatura} · {a.tema}" if a.html else "Regenera la portada")


if __name__ == "__main__":
    main()
