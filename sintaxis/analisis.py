"""Punto de entrada: texto → análisis en las dos teorías."""
from .constructor import Constructor
from .parser_ud import IDIOMAS, Token, analizar, corregir, detectar_idioma

OPCIONES = {"etiquetas": ("int", "es"), "sd": bool, "suj_interno": bool, "rasgos": bool, "compacto": bool, "flex": bool}


def _opciones(o):
    r = {"etiquetas": "int", "sd": True, "suj_interno": True, "rasgos": True, "compacto": False, "flex": False}
    for k, v in (o or {}).items():
        if k in OPCIONES:
            r[k] = bool(v) if OPCIONES[k] is bool else (v if v in OPCIONES[k] else r[k])
    return r


def _validar(toks):
    ids = {t.id for t in toks}
    if [t.id for t in toks] != list(range(1, len(toks) + 1)):
        raise ValueError("Los tokens deben ir numerados desde 1.")
    if sum(t.cabeza == 0 for t in toks) != 1:
        raise ValueError("Debe haber exactamente una raíz (cabeza 0).")
    por = {t.id: t for t in toks}
    for t in toks:
        visto, k = set(), t
        while k.cabeza:
            if k.id in visto or k.cabeza not in ids:
                raise ValueError(f"La dependencia de «{t.forma}» forma un ciclo o apunta fuera de la oración.")
            visto.add(k.id)
            k = por[k.cabeza]


def una(texto, toks, idioma, opts):
    r = {"oracion": texto, "idioma": idioma, "tokens": [t.dic() for t in toks]}
    for modo in ("xbarra", "minimista"):
        try:
            c = Constructor(toks, idioma, modo, opts).construir()
            c.pop("raiz")
        except Exception as e:      # una oración fuera de cobertura no debe impedir ver las demás
            c = {"error": f"Construcción fuera de cobertura ({type(e).__name__}: {e})."}
        r[modo] = c
    return r


def analizar_texto(texto, idioma=None, opciones=None):
    idioma = idioma if idioma in IDIOMAS else detectar_idioma(texto)
    sal = []
    for s, toks in analizar(texto, idioma):
        notas = corregir(toks, idioma)
        sal.append({**una(s, toks, idioma, _opciones(opciones)), "notas": notas})
    return {"idioma": idioma, "oraciones": sal}


def analizar_tokens(tokens, idioma, opciones=None):
    if idioma not in IDIOMAS:
        raise ValueError("Idioma no admitido.")
    toks = [Token.de_dic(d) for d in tokens]
    _validar(toks)
    return {**una(" ".join(t.forma for t in toks), toks, idioma, _opciones(opciones)), "notas": []}
