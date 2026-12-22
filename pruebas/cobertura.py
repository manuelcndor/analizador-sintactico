"""Cobertura con oraciones no vistas:  python -m pruebas.cobertura es [-v]"""
import sys
from sintaxis.analisis import analizar_texto
from pruebas.oraciones_nuevas import ORACIONES
l, n, ok = sys.argv[1], 0, {"xbarra": 0, "minimista": 0}
for s in ORACIONES[l]:
    for o in analizar_texto(s, l, {"rasgos": False, "compacto": True})["oraciones"]:
        n += 1
        for m in ok:
            c = o[m]
            bien = c.get("orden_ok", False)
            ok[m] += bien
            if m == "minimista" and (not bien or "-v" in sys.argv):
                print(("OK  " if bien else "MAL ") + o["oracion"], "|", c.get("corchetes") or c["error"])
            if m == "minimista" and not bien:
                print("      ", c.get("avisos", [""])[:1], " ".join(f"{t['id']}.{t['forma']}/{t['upos']}/{t['cabeza']}:{t['rel']}" for t in o["tokens"] if t["upos"] != "PUNCT"))
print(l, "oraciones:", n, "orden reproducido:", ok)
