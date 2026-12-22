"""Uso:
  python -m sintaxis                              abre la interfaz web
  python -m sintaxis "Juan come pan."             análisis en la terminal
  python -m sintaxis "..." --teoria xbarra --formato latex > arbol.tex
"""
import argparse
import json

from .arbol import PREAMBULO


def main():
    p = argparse.ArgumentParser(prog="sintaxis", description="Analizador sintáctico generativo (es, en, ru).")
    p.add_argument("texto", nargs="?")
    p.add_argument("--idioma", choices=("es", "en", "ru"))
    p.add_argument("--teoria", choices=("xbarra", "minimista"), default="minimista")
    p.add_argument("--formato", choices=("corchetes", "latex", "pasos", "json"), default="corchetes")
    p.add_argument("--etiquetas", choices=("int", "es"), default="int", help="int: CP, TP, VP · es: SC, ST, SV")
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--no-abrir", action="store_true")
    a = p.parse_args()
    if not a.texto:
        from .servidor import servir
        return servir(a.puerto, not a.no_abrir)
    from .analisis import analizar_texto
    r = analizar_texto(a.texto, a.idioma, {"etiquetas": a.etiquetas})
    if a.formato == "json":
        return print(json.dumps(r, ensure_ascii=False, indent=1))
    if a.formato == "latex":
        print(PREAMBULO)
    for o in r["oraciones"]:
        c = o[a.teoria]
        if "error" in c:
            print("%", o["oracion"], "—", c["error"])
        elif a.formato == "latex":
            print(c["latex"] + "\n")
        elif a.formato == "pasos":
            print(o["oracion"])
            for i, s in enumerate(c["pasos"], 1):
                print(f"  {i:>2}. {s['op']}: {s['desc']}")
        else:
            print(o["oracion"], c["corchetes"], *("  ! " + x for x in c["avisos"]), sep="\n")
    if a.formato == "latex":
        print("\\end{document}")


if __name__ == "__main__":
    main()
