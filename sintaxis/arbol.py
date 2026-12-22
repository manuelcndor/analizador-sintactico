"""Objetos sintácticos y su conversión a vista, corchetes y LaTeX (forest)."""
import itertools

_ids = itertools.count(1)


class Nodo:
    __slots__ = ("uid", "cat", "bar", "hijos", "partes", "nulo", "idx", "mudo", "rasgos", "amalgama",
                 "adj", "clave", "etiqueta", "orden")

    def __init__(self, cat, bar, hijos=(), partes=(), nulo=None, clave=None, etiqueta=None):
        self.uid = next(_ids)
        self.cat, self.bar = cat, bar          # bar: 0 núcleo, 1 X', 2 SX
        self.hijos = list(hijos)
        self.partes = list(partes)             # [(id_token, forma, categoría)]
        self.nulo = nulo                       # símbolo si el núcleo no tiene fonología
        self.idx = None                        # índice de cadena
        self.mudo = False                      # copia no pronunciada / huella
        self.rasgos = []
        self.amalgama = None                   # p. ej. "V+v+T"
        self.adj = None                        # nodo anfitrión si es un segmento de adjunción
        self.clave = clave                     # token del que es proyección completa
        self.etiqueta = etiqueta
        self.orden = 0

    def recorrer(self):
        yield self
        for h in self.hijos:
            yield from h.recorrer()

    def copiar(self):
        mapa = {}

        def dup(n):
            m = Nodo(n.cat, n.bar, [dup(h) for h in n.hijos], n.partes, n.nulo, n.clave, n.etiqueta)
            m.idx, m.mudo, m.rasgos, m.amalgama = n.idx, n.mudo, list(n.rasgos), n.amalgama
            mapa[n.uid] = m
            m.adj = mapa.get(n.adj.uid) if n.adj else None
            return m
        return dup(self)

    def tokens(self, todo=False):
        """Ids de tokens pronunciados, de izquierda a derecha."""
        if self.mudo and not todo:
            return []
        r = [p[0] for p in self.partes]
        for h in self.hijos:
            r += h.tokens(todo)
        return r

    def texto(self):
        """Lo que se pronuncia; si no hay nada, el elemento nulo que contiene (pro, PRO, Op, ∅)."""
        def dichos(n):
            return [p[1] for p in n.partes] + [f for h in n.hijos if not h.mudo for f in dichos(h)]
        s = " ".join(dichos(self))
        return s or next((n.nulo for n in self.recorrer() if n.nulo and n.nulo != "∅"), "∅" if self.nulo or self.hijos else "")


ESP = {"C": "C", "T": "T", "V": "V", "N": "N", "D": "D", "P": "P", "A": "A", "Adv": "Adv"}


def nombre(cat, bar, opts):
    if opts.get("flex") and cat == "T":
        cat = "I" if opts.get("etiquetas") != "es" else "Flex"
    if bar == 0:
        return cat
    if bar == 1:
        return cat + "'"
    if cat == "&":
        return "&P" if opts.get("etiquetas") != "es" else "S&"
    if cat in ("SC", "Det"):
        return cat if opts.get("etiquetas") != "es" or cat == "Det" else "CR"
    return "S" + cat if opts.get("etiquetas") == "es" else cat + "P"


LETRAS = "ijklmnopqrsuvwxyz"


def letra(i):
    return LETRAS[(i - 1) % len(LETRAS)] + ("" if i <= len(LETRAS) else str((i - 1) // len(LETRAS)))


def vista(n, modo, opts):
    """Árbol simplificado (diccionarios) tal como se dibuja."""
    et = n.etiqueta or nombre(n.cat, n.bar, opts)
    d = {"id": n.uid, "et": et, "hijos": []}
    if n.idx:
        d["idx"] = letra(n.idx)
    if opts.get("rasgos", True) and n.rasgos:
        d["rasgos"] = list(n.rasgos)
    if n.mudo:
        d["mudo"] = True
        d["term"] = "t" if modo == "xbarra" else n.texto()
        d["huella"] = modo == "xbarra"
        d.pop("rasgos", None)
        return d
    if n.amalgama:
        d["amalgama"] = n.amalgama
    if n.bar == 0 and not n.hijos:
        d["term"] = " ".join(p[1] for p in n.partes) or (n.nulo or "∅")
        d["nulo"] = not n.partes
        return d
    d["hijos"] = [vista(h, modo, opts) for h in n.hijos]
    if opts.get("compacto"):
        # Se omiten los niveles X' que no se ramifican, salvo los que alojan un adjunto:
        # ahí el nivel vacío es lo que distingue al adjunto del complemento.
        d["hijos"] = [v["hijos"][0] if h.bar == 1 and len(v["hijos"]) == 1 and n.adj is not h else v
                      for h, v in zip(n.hijos, d["hijos"])]
        if n.bar == 2 and len(n.hijos) == 1 and n.hijos[0].bar == 1 and d["hijos"][0]["id"] == n.hijos[0].uid:
            d["hijos"] = d["hijos"][0]["hijos"]
    return d


def ids_visibles(d, acc=None):
    acc = set() if acc is None else acc
    acc.add(d["id"])
    for h in d["hijos"]:
        ids_visibles(h, acc)
    return acc


def corchetes(d):
    et = d["et"] + (f"_{d['idx']}" if "idx" in d else "")
    if d["hijos"]:
        return f"[{et} " + " ".join(corchetes(h) for h in d["hijos"]) + "]"
    t = d.get("term", "")
    return f"[{et} {t}]" if d.get("huella") or not d.get("mudo") else f"[{et} <{t}>]"


_ESC = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}", "\\": r"\textbackslash{}", "∅": r"$\varnothing$", "φ": r"$\varphi$", "θ": r"$\theta$",
        "→": r"$\to$", "<": r"$\langle$", ">": r"$\rangle$"}


def esc(s):
    return "".join(_ESC.get(c, c) for c in s)


def _et_tex(d):
    e = esc(d["et"])
    if e.endswith("'"):
        e = e[:-1] + "$'$"
    if "idx" in d and not d.get("huella"):
        e += f"$_{{{d['idx']}}}$"
    return e


def latex(d, movs, documento=False, idioma="es"):
    """Código forest con un nodo por línea, para que dos versiones se puedan comparar línea a línea."""
    nombrados = {}
    for m in movs:
        for x in (m["de"], m["a"]):
            nombrados.setdefault(x, f"n{len(nombrados) + 1}")
    lineas = [r"\begin{forest}",
              r"  for tree={align=center, parent anchor=south, child anchor=north, l sep=6mm, s sep=4mm}"]

    def emitir(n, k):
        s = "  " * (k + 1)
        ras = "".join(r"\\{\scriptsize " + esc(r) + "}" for r in n.get("rasgos", []))
        am = r"\\{\scriptsize " + esc(n["amalgama"]) + "}" if "amalgama" in n else ""
        nom = f", name={nombrados[n['id']]}" if n["id"] in nombrados else ""
        cab = f"{s}[{{{_et_tex(n)}{am}{ras}}}{nom}"
        if n["hijos"]:
            lineas.append(cab)
            for h in n["hijos"]:
                emitir(h, k + 1)
            lineas.append(s + "]")
            return
        t = n.get("term", "")
        if n.get("huella"):
            hoja = f"$t_{{{n.get('idx', '')}}}$"
        elif n.get("mudo"):
            hoja = r"$\langle$\sout{" + esc(t) + r"}$\rangle$"
        elif n.get("nulo"):
            hoja = esc(t)
        else:
            hoja = r"\textit{" + esc(t) + "}"
        lineas.append(f"{cab} [{{{hoja}}}, tier=palabra]]")

    emitir(d, 0)
    for m in movs:
        lineas.append(rf"  \draw[->, dashed] ({nombrados[m['de']]}.south) to[out=south west, in=south west, looseness=1.2] "
                      rf"({nombrados[m['a']]}.south west);")
    lineas.append(r"\end{forest}")
    cuerpo = "\n".join(lineas)
    return PREAMBULO + cuerpo + "\n\\end{document}\n" if documento else cuerpo


PREAMBULO = r"""% Compilar con XeLaTeX (también sirve pdfLaTeX)
\documentclass[border=8mm]{standalone}
\usepackage{iftex}
\ifPDFTeX
  \usepackage[T1,T2A]{fontenc}
  \usepackage[utf8]{inputenc}
\else
  \usepackage{fontspec}
  \setmainfont{CMU Serif}[
    Extension=.otf, UprightFont=cmunrm, ItalicFont=cmunti, BoldFont=cmunbx]
\fi
\usepackage{amssymb}
\usepackage[normalem]{ulem}
\usepackage[linguistics]{forest}
\begin{document}
"""
