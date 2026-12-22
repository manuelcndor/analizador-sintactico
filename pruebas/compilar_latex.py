"""Compila con LaTeX todos los árboles del corpus:  python -m pruebas.compilar_latex DIR [xelatex|pdflatex]"""
import pathlib, subprocess, sys
from sintaxis.arbol import PREAMBULO
from sintaxis.constructor import Constructor
from pruebas.ver import cargar

d, motor = pathlib.Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "xelatex"
procs = []
for modo, idi in ((m, i) for m in ("xbarra", "minimista") for i in ("es", "en", "ru")):      # seis procesos en paralelo
    pre = PREAMBULO.replace(r"\documentclass[border=8mm]{standalone}", "\\documentclass{article}\\usepackage[paperwidth=90cm,paperheight=70cm,margin=1cm]{geometry}")
    cuerpo = "\n\\newpage\n".join(Constructor(ts, l, modo).construir()["latex"] for l in (idi,) for _, ts in cargar(l))
    f = d / f"{modo}_{idi}_{motor}.tex"
    f.write_text(pre + cuerpo + "\n\\end{document}\n")
    procs.append((f, subprocess.Popen([motor, "-interaction=nonstopmode", "-halt-on-error", f.name], cwd=d, stdout=subprocess.PIPE, text=True, errors="replace")))
for f, p in procs:
    sal = p.communicate(timeout=300)[0]
    print(f.name, "código", p.returncode, [x for x in sal.splitlines() if x.startswith(("!", "l.", "Output", "Missing"))][:6])
