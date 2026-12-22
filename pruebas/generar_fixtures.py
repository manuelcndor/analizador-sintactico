"""Vuelve a analizar el corpus con Stanza:  python -m pruebas.generar_fixtures es"""
import json, pathlib, sys
from sintaxis.parser_ud import analizar
from pruebas.oraciones import ORACIONES
from pruebas.oraciones_nuevas import ORACIONES as NUEVAS
for l in sys.argv[1:] or ("es", "en", "ru"):
    sal = [{"oracion": s, "tokens": [t.dic() for t in ts]} for x in ORACIONES[l] + NUEVAS[l] for s, ts in analizar(x, l)]
    (pathlib.Path(__file__).parent / f"ud_{l}.json").write_text(json.dumps(sal, ensure_ascii=False, indent=0))
