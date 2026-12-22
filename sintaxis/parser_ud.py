"""Análisis morfosintáctico con Stanza (Universal Dependencies) para es, en y ru."""
import re
import threading
from dataclasses import dataclass, field, asdict
from functools import lru_cache

IDIOMAS = ("es", "en", "ru")
PROCESADORES = {"es": "tokenize,mwt,pos,lemma,depparse", "en": "tokenize,mwt,pos,lemma,depparse",
                "ru": "tokenize,pos,lemma,depparse"}  # el ruso no tiene palabras multitoken
_cand = threading.Lock()
_pipes = {}


@dataclass
class Token:
    id: int
    forma: str
    lema: str
    upos: str
    feats: dict = field(default_factory=dict)
    cabeza: int = 0
    rel: str = "root"

    def dic(self):
        return asdict(self)

    @staticmethod
    def de_dic(d):
        return Token(int(d["id"]), str(d["forma"]), str(d.get("lema") or d["forma"]).lower(), str(d["upos"]),
                     dict(d.get("feats") or {}), int(d["cabeza"]), str(d["rel"]))


def detectar_idioma(texto):
    if re.search(r"[а-яё]", texto, re.I):
        return "ru"
    if re.search(r"[ñáéíóú¿¡ü]", texto, re.I):
        return "es"
    pal = re.findall(r"[a-z']+", texto.lower())
    es = {"el", "la", "los", "las", "de", "que", "un", "una", "en", "y", "se", "no", "por", "con", "su", "lo", "le",
          "es", "del", "al", "para", "mi", "tu", "me", "te", "yo", "ella", "son", "hay", "ha", "muy", "a"}
    en = {"the", "a", "of", "and", "to", "in", "is", "that", "it", "he", "she", "was", "for", "on", "are", "with",
          "his", "they", "i", "you", "not", "have", "has", "what", "who", "did", "does", "do", "my", "an", "will",
          "her", "him", "be", "we", "there", "this"}
    pe, pi = sum(p in es for p in pal), sum(p in en or p.endswith(("ing", "ed", "'t")) for p in pal)
    if pe == pi:  # sin pistas claras: las palabras españolas suelen acabar en vocal, -s o -n
        fin = sum(p[-1] in "aeo" for p in pal)
        return "es" if fin * 2 > len(pal) else "en"
    return "es" if pe > pi else "en"


def _pipe(idioma):
    with _cand:
        if idioma not in _pipes:
            import stanza
            kw = dict(lang=idioma, processors=PROCESADORES[idioma], verbose=False)
            try:
                _pipes[idioma] = stanza.Pipeline(download_method=None, **kw)
            except FileNotFoundError:
                # primera vez: el modelo todavía no está en el disco
                stanza.download(idioma, processors=PROCESADORES[idioma], verbose=False)
                _pipes[idioma] = stanza.Pipeline(download_method=None, **kw)
        return _pipes[idioma]


@lru_cache(maxsize=256)
def _analizar(texto, idioma):
    p = _pipe(idioma)
    with _cand:
        doc = p(texto)
    sal = []
    for s in doc.sentences:
        toks = []
        for w in s.words:
            f = dict(x.split("=", 1) for x in w.feats.split("|")) if w.feats else {}
            toks.append(Token(w.id, w.text, (w.lemma or w.text).lower(), w.upos, f, w.head, w.deprel))
        sal.append((s.text, toks))
    return sal


def analizar(texto, idioma):
    """Devuelve [(oración, [Token])]."""
    return [(t, [Token.de_dic(k.dic()) for k in ts]) for t, ts in _analizar(texto.strip(), idioma)]


def _sub(toks, i):
    r = {i}
    for t in toks:
        if t.cabeza == i and t.upos != "PUNCT":
            r |= _sub(toks, t.id)
    return r


def corregir(toks, idioma):
    """Arregla errores sistemáticos del analizador estadístico. Devuelve la lista de cambios hechos."""
    from .lexico import WH, CLITICOS_ES, REESTRUCTURACION
    por = {t.id: t for t in toks}
    hijos = lambda t: [k for k in toks if k.cabeza == t.id and k.upos != "PUNCT"]
    notas = []

    def cambiar(t, rel, cabeza=None, upos=None):
        notas.append(f"«{t.forma}»: {t.rel} → {rel}")
        t.rel, t.cabeza, t.upos = rel, cabeza or t.cabeza, upos or t.upos

    for t in toks:
        h = por.get(t.cabeza)
        if not h:
            continue
        if t.rel == "cop" and h.upos == "VERB" and h.feats.get("VerbForm") in ("Part", "Ger"):
            cambiar(t, "aux")
        if idioma in ("es", "ru") and t.rel == "nsubj" and any(k.rel == "case" for k in hijos(t)):
            cambiar(t, "obl")
        # «What do you think that Mary bought?»: that es complementante y what sale de la subordinada
        if idioma == "en" and t.forma.lower() == "that" and t.upos == "PRON" and h.rel == "ccomp" and not hijos(t) and t.id < h.id \
                and any(k.rel.startswith("nsubj") and k.id > t.id for k in hijos(h)):
            rel = t.rel
            cambiar(t, "mark", upos="SCONJ")
            m = por.get(h.cabeza)
            for w in hijos(m) if m else []:
                if w.rel == "obj" and w.id < m.id and w.forma.lower() in WH["en"]:
                    notas.append(f"«{w.forma}» se interpreta como extraído de «{h.forma}»")
                    w.cabeza, w.rel = h.id, rel
        # «¿Qué quieres que compre Ana?», «lo quiero comprar»: el objeto adelantado es de la subordinada
        if t.rel == "obj" and t.id < h.id and h.upos == "VERB":
            sub = next((k for k in hijos(h) if k.rel in ("ccomp", "xcomp") and k.upos == "VERB" and k.id > h.id), None)
            f = t.forma.lower()
            if sub and not any(k.rel in ("obj", "ccomp") for k in hijos(sub)) and (
                    (f in WH[idioma] and (sub.rel == "ccomp" or h.lema in REESTRUCTURACION)) or
                    (idioma == "es" and f in CLITICOS_ES and sub.rel == "xcomp" and h.lema in REESTRUCTURACION)):
                notas.append(f"«{t.forma}» se interpreta como argumento de «{sub.forma}», no de «{h.forma}»")
                t.cabeza = sub.id
        if idioma == "es":
            f, per = t.forma.lower(), h.feats.get("Person")
            # «los libros que me prestaste»: que no puede ser sujeto de un verbo en 1.ª o 2.ª persona
            if f == "que" and t.rel == "nsubj" and per in ("1", "2") and not any(k.rel == "obj" for k in hijos(h)):
                cambiar(t, "obj")
            # «te llamaré»: me/te/nos/os solo son reflexivos si concuerdan con el verbo
            suya = {"me": "1", "nos": "1", "te": "2", "os": "2"}.get(f)
            if suya and t.rel.startswith("expl") and h.feats.get("VerbForm") == "Fin" and per and per != suya:
                hay_obj = any(k.rel == "obj" for k in hijos(h))
                cambiar(t, "iobj" if hay_obj or any(k.rel.startswith("nsubj") and k.id > h.id for k in hijos(h)) else "obj")
            # «ese vino me lo recomendó un amigo»: tópico retomado por un clítico acusativo
            if t.rel == "obl:arg" and t.upos in ("NOUN", "PROPN") and t.id < h.id and not any(k.rel == "case" for k in hijos(t)) \
                    and any(k.forma.lower() in ("lo", "la", "los", "las") and k.rel == "obj" for k in hijos(h)):
                cambiar(t, "obj")
        # un dependiente no puede quedar en medio de una subordinada hermana
        if t.rel.split(":")[0] in ("obl", "advmod", "obj", "iobj") or (t.rel == "advcl" and t.upos in ("NOUN", "PRON", "PROPN")):
            for k in hijos(h):
                if k.rel in ("advcl", "ccomp", "xcomp") and k is not t:
                    s = _sub(toks, k.id)
                    if min(s) < t.id < max(s):
                        notas.append(f"«{t.forma}» pasa a depender de «{k.forma}»")
                        t.cabeza, t.rel = k.id, "obl" if t.rel == "advcl" else t.rel
                        break
        if idioma == "en" and t.lema in ("very", "too", "so") and t.rel == "amod":
            sig = por.get(t.id + 1)
            if sig and sig.upos == "ADJ":
                cambiar(t, "advmod", sig.id, "ADV")
    return notas
