"""Muestra los análisis del corpus:  python -m pruebas.ver es [minimista|xbarra] [n]"""
import json, pathlib, sys, traceback
from sintaxis.parser_ud import Token, corregir
from sintaxis.constructor import Constructor

def cargar(l):
    for o in json.loads((pathlib.Path(__file__).parent / f"ud_{l}.json").read_text()):
        ts = [Token.de_dic(d) for d in o["tokens"]]
        corregir(ts, l)
        yield o["oracion"], ts

if __name__ == "__main__":
    l, modo = sys.argv[1], sys.argv[2]
    for n, (s, ts) in enumerate(cargar(l)):
        if len(sys.argv) > 3 and str(n) not in sys.argv[3:]: continue
        print(f"{n}. {s}")
        try:
            r = Constructor(ts, l, modo, {"rasgos": False, "compacto": True}).construir()
            print("   ", "OK " if r["orden_ok"] else "MAL", r["corchetes"])
            for a in r["avisos"]: print("    !", a)
        except Exception as e:
            print("    EXC", traceback.format_exc().splitlines()[-3:])
