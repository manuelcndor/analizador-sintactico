"""Motor sintáctico: construye de abajo arriba un árbol a partir de dependencias universales.

El mismo motor sirve para las dos teorías; cambia la arquitectura:
  modo "xbarra"      SC > ST > SV, huellas, adjunción a X', Muévase-α (Chomsky 1981, 1986)
  modo "minimista"   Ensamble, Concuerda, Mueve (= Ensamble interno), v*, fases y copias (Chomsky 1995, 2001)

El árbol nunca se fuerza a coincidir con la oración: al final se compara el orden de palabras
que resulta con el original y, si difiere, se avisa.
"""
from . import lexico as L
from .arbol import Nodo, vista, latex, corchetes, ids_visibles

NOMINAL = {"NOUN", "PROPN", "PRON", "NUM", "SYM", "X", "DET"}
TEMA = {"obj", "comp", "xcomp", "pred", "S"}
ARGS = TEMA | {"meta"}


class Item:
    def __init__(self, rol, tok, ini, clave=None, **k):
        self.rol, self.tok, self.ini = rol, tok, ini
        self.clave = clave if clave is not None else (tok.id if tok else None)
        self.wh = self.cl = self.sale = self.varada = self.extr = False
        self.nulo = None
        self.__dict__.update(k)

    @property
    def arg(self):
        return self.rol in ARGS


class Constructor:
    def __init__(self, toks, idioma, modo, opts=None):
        self.toks = {t.id: t for t in toks}
        self.idi, self.modo = idioma, modo
        self.mp = modo == "minimista"
        self.o = {"sd": True, "suj_interno": True, **(opts or {})}
        self.hijos_de = {t.id: [] for t in toks}
        for t in toks:
            if t.cabeza in self.hijos_de and t.cabeza != t.id:
                self.hijos_de[t.cabeza].append(t)
        self.reg, self._idx, self.movs, self.pasos = {}, {}, [], []
        self.concuerda, self.fases, self.avisos, self.numeracion = [], [], [], []
        self.interrog = any(t.forma in "?¿" for t in toks)
        self.extr = self._extracciones()

    # ---------------------------------------------------------------- utilidades
    def dep(self, t, *rels):
        return [c for c in self.hijos_de[t.id] if c.rel in rels or c.rel.split(":")[0] in rels]

    def sub(self, t):
        r = {t.id}
        for c in self.hijos_de[t.id]:
            r |= self.sub(c)
        return r

    def ini(self, t):
        """Primera posición del constituyente encabezado por t, sin lo que se extrae de él."""
        r = [t.id]
        for c in self.hijos_de[t.id]:
            if c.upos != "PUNCT" and c.id not in self.extr:
                r.append(self.ini(c))
        return min(r)

    def _extracciones(self):
        """Dependientes separados de su verbo por material ajeno: extracción a larga distancia."""
        r = {}
        for d in self.toks.values():
            e = self.toks.get(d.cabeza)
            if not e or d.id > e.id or d.upos == "PUNCT" or d.rel.split(":")[0] not in (
                    "nsubj", "obj", "iobj", "obl", "advmod", "expl"):
                continue
            hueco = [t.id for t in self.toks.values() if d.id < t.id < e.id and t.upos != "PUNCT"]
            cur, camino = e, [e.id]
            while cur and not set(hueco) <= self.sub(cur):
                cur = self.toks.get(cur.cabeza)
                if cur:
                    camino.append(cur.id)
            if cur and len(camino) > 1 and all(self.es_oracion(self.toks[x]) for x in camino):
                r[d.id] = camino
        return r

    def es_oracion(self, t):
        if t.rel.split(":")[0] in ("amod", "det", "case", "aux", "cop"):
            return False
        if t.cabeza == 0 and self.idi == "ru" and t.upos in ("ADJ", "ADV") and t.forma.lower().endswith("о"):
            return True                      # predicados impersonales rusos: «Мне холодно»
        return t.upos in ("VERB", "AUX") or bool(self.dep(t, "cop", "nsubj", "csubj"))

    def indice(self, clave):
        return self._idx.setdefault(clave, len(self._idx) + 1)

    def paso(self, op, desc, arbol):
        opts = self.o
        v = vista(arbol, self.modo, opts)
        vis = ids_visibles(v)
        ms = [m for m in self.movs if m["de"] in vis and m["a"] in vis]
        self.pasos.append({"op": op, "desc": desc, "arbol": v, "movs": ms, "latex": latex(v, ms)})

    def nom(self, n):
        from .arbol import nombre
        return n.etiqueta or nombre(n.cat, n.bar, self.o)

    # ---------------------------------------------------------------- operaciones
    def nuc(self, cat, toks=(), nulo=None, rasgos=()):
        n = Nodo(cat, 0, partes=[(t.id, t.forma, cat) for t in toks], nulo=nulo)
        n.rasgos = list(rasgos)
        self.numeracion.append({"forma": n.texto() if toks else "∅", "cat": cat, "nodo": n})
        return n

    def proy(self, nucleo, comp=None, desc=None):
        x = Nodo(nucleo.cat, 1, [nucleo] + ([comp] if comp else []))
        if comp:
            t = nucleo.texto() or "∅"
            self.paso("Ensamble externo" if self.mp else "Proyección",
                      desc or f"{nucleo.cat} «{t}» selecciona {self.nom(comp)} «{comp.texto()}» como complemento.",
                      self._ver(x))
        return x

    def _ver(self, x):
        """En minimismo la proyección más alta construida hasta ahora es máxima."""
        if self.mp and x.bar == 1:
            y = x.copiar()
            for a, b in zip(y.recorrer(), x.recorrer()):
                a.uid = b.uid
            self._subir(y)
            return y
        return x

    @staticmethod
    def _subir(x):
        n = x
        while n is not None:
            n.bar = 2
            n = n.adj

    def cerrar(self, x):
        if x.bar != 1:
            return x
        if self.mp:
            self._subir(x)
            return x
        return Nodo(x.cat, 2, [x])

    def espec(self, x, s, desc=None, op=None):
        n = x
        while n is not None and n.bar == 2:   # especificadores múltiples
            n.bar = 1
            n = n.adj
        y = Nodo(x.cat, 2, [s, x])
        self.paso(op or ("Ensamble externo" if self.mp else "Proyección"),
                  desc or f"{self.nom(s)} «{s.texto()}» ocupa el especificador de {self.nom(y)}.", y)
        return y

    def adjuntar(self, x, a, der=False, desc=None, op=None):
        y = Nodo(x.cat, x.bar, [x, a] if der else [a, x])
        y.adj = x
        self.paso(op or ("Ensamble de par" if self.mp else "Adjunción"),
                  desc or f"{self.nom(a)} «{a.texto()}» se adjunta a {self.nom(x)}.", self._ver(y))
        return y

    def mover(self, clave, tipo):
        so = self.reg[clave]
        so.idx = self.indice(so.clave)
        nuevo = so.copiar()
        # los movimientos internos al constituyente se ven ahora en la copia alta
        mapa = {a.uid: b.uid for a, b in zip(so.recorrer(), nuevo.recorrer())}
        self.movs = [{**m, "de": mapa[m["de"]], "a": mapa[m["a"]]} if m["de"] in mapa and m["a"] in mapa
                     and m["a"] != so.uid else m for m in self.movs]
        so.mudo = True
        for n in nuevo.recorrer():
            if n.clave is not None and not n.mudo:
                self.reg[n.clave] = n
        self.movs.append({"de": so.uid, "a": nuevo.uid, "tipo": tipo, "idx": so.idx, "texto": nuevo.texto()})
        return nuevo

    def mover_nucleo(self, src, dst, arbol, desc):
        i = self.indice(("nuc", src.partes[0][0] if src.partes else src.uid))
        dst.partes = sorted(src.partes + dst.partes)
        dst.amalgama = (src.amalgama or src.cat) + "+" + (dst.amalgama or dst.cat)
        src.mudo, src.idx, dst.idx = True, src.idx or i, src.idx or i
        self.movs.append({"de": src.uid, "a": dst.uid, "tipo": "núcleo", "idx": dst.idx, "texto": dst.texto()})
        self.paso("Movimiento de núcleo", desc, self._ver(arbol))

    def registrar(self, nodo, clave):
        nodo.clave = clave
        self.reg[clave] = nodo
        if clave in self._idx:
            nodo.idx = self._idx[clave]
        return nodo

    # ---------------------------------------------------------------- rasgos
    def phi(self, t):
        f = t.feats
        if self.dep(t, "conj") and t.upos in NOMINAL:
            return {"per": "3", "num": "Plur"}
        r = {"per": f.get("Person", "3") if t.upos == "PRON" else "3", "num": f.get("Number") or ("Sing" if t.upos == "PROPN" else None)}
        if f.get("Gender"):
            r["gen"] = f["Gender"]
        return r

    def _flexion(self, v):
        """Rasgos φ que el verbo muestra de verdad. En inglés solo cuentan las formas que los distinguen."""
        if self.idi != "en":
            return v.feats
        f = v.forma.lower()
        if f in ("is", "'s", "was", "has", "does") or (v.feats.get("Tense") == "Pres" and f.endswith("s") and v.lema != f):
            return {"Number": "Sing"}
        return {}          # are/were valen también para «you»

    @staticmethod
    def fmt(p):
        g = {"Sing": "sg", "Plur": "pl", "Masc": "m", "Fem": "f", "Neut": "n"}
        return "φ:" + ".".join(g.get(x, x) for x in (p.get("per"), p.get("num"), p.get("gen")) if x)

    def concordar(self, sonda, nodo, item, caso, verbo, arbol):
        """Concuerda: la sonda valora φ y la meta recibe caso."""
        t = item.tok
        mor = {"Nom": "NOM", "Acc": "AC", "Gen": "GEN", "Dat": "DAT", "Ins": "INS", "Loc": "PREP"}
        real = mor.get(t.feats.get("Case")) if t and self.idi == "ru" else None
        fi = self.phi(t) if t and t.upos in NOMINAL else {"per": "3", "num": "Sing"} if t else None
        nota = ""
        if real and real != caso and nodo.cat != "C":
            nota = f" La morfología muestra {real}: se analiza como caso inherente."
            caso = real
        elif sonda == "T" and fi and verbo and nodo.cat != "C":
            vf = self._flexion(verbo)
            for k, u, n in (("num", "Number", "número"), ("per", "Person", "persona"), ("gen", "Gender", "género")):
                if fi.get(k) and vf.get(u) and fi[k] != vf[u] and not (k == "gen" and fi.get("num") == "Plur"):
                    m = f"No concuerdan en {n}: «{nodo.texto()}» ({fi[k]}) y «{verbo.forma}» ({vf[u]})."
                    self.avisos.append(m + " La oración puede ser agramatical o estar mal etiquetada.")
                    nota = " " + m
        if not fi and verbo:
            fi = {"per": verbo.feats.get("Person"), "num": verbo.feats.get("Number"), "gen": verbo.feats.get("Gender")}
        nodo.rasgos = [r for r in nodo.rasgos if not r.startswith("Caso")] + [f"Caso:{caso}"]
        rel = {"sonda": sonda, "meta": nodo.texto(), "phi": self.fmt(fi or {}), "caso": caso}
        self.concuerda.append(rel)
        self.paso("Concuerda" if self.mp else "Caso y concordancia",
                  (f"La sonda {sonda} [uφ] encuentra la meta «{nodo.texto()}»: valora {rel['phi']} y le asigna caso {caso}."
                   if self.mp else f"{sonda} asigna caso {caso} a «{nodo.texto()}» ({rel['phi']}).") + nota,
                  self._ver(arbol))

    # ---------------------------------------------------------------- palabras-qu
    def tiene_wh(self, t, rel=False):
        lista = L.WH[self.idi] | (L.REL[self.idi] if rel else set())
        f = t.forma.lower()
        if t.upos != "SCONJ" and (f in lista or (self.idi == "ru" and t.lema in lista)):
            return True
        return any(self.tiene_wh(c, rel) for c in self.hijos_de[t.id]
                   if c.rel.split(":")[0] in ("det", "nmod", "advmod", "amod", "nummod", "obl") and
                   (c.id < t.id or c.rel.startswith("nmod")))

    # ================================================================ SINTAGMAS
    def frase(self, t, excluir=(), tipo=None, **k):
        """Proyección máxima de t con sus dependientes, incluida la coordinación."""
        if not excluir and self.es_oracion(t):
            return self.oracion(t, tipo=tipo or "sub", **k)
        hs = [c for c in self.hijos_de[t.id] if c.upos != "PUNCT" and c.id not in excluir and c.id not in self.extr]
        conj = [c for c in hs if c.rel.split(":")[0] == "conj"]
        hs = [c for c in hs if c not in conj and not (c.rel == "cc" and t.rel.split(":")[0] == "conj" and c.id < t.id)]
        tope = min((self.ini(c) for c in conj), default=1e9)
        izq = sorted((c for c in hs if c.id < t.id), key=lambda c: -c.id)
        der = sorted((c for c in hs if t.id < c.id < tope), key=lambda c: c.id)
        tarde = sorted((c for c in hs if c.id > tope), key=lambda c: c.id)
        nominal = t.upos in NOMINAL or (t.upos in ("ADJ", "VERB", "ADV") and self.dep(t, "det"))
        caso = [c for c in izq if c.rel.split(":")[0] in ("case", "mark")]   # mark: «mejor que mi madre»
        lim = max((c.id for c in caso), default=-1)
        dentro, fuera = [c for c in izq if c.id > lim], [c for c in izq if c.id <= lim]
        x = self._nominal(t, dentro, der) if nominal else self._lexico(t, dentro, der)
        cp = [c for c in conj if self.dep(c, "case") and caso]      # «con Juan y con Ana»
        x = self.coordinar(x, [c for c in conj if c not in cp])
        for c in tarde:
            x = self.adjuntar(x, self.frase(c, tipo="rel" if c.rel.startswith("acl") else None), der=True)
        for c in fuera:
            if c.rel.split(":")[0] in ("case", "mark"):
                extra = self.dep(c, "fixed")
                dom = self.idi == "es" and c.lema == "a" and t.rel == "obj"
                x = self.cerrar(self.proy(self.nuc("K" if dom else "P", [c] + extra), x,
                                          f"«a» es marca diferencial de objeto (K) sobre «{x.texto()}»." if dom else None))
                for m in self.dep(c, "advmod"):
                    x = self.adjuntar(x, self.frase(m))
            else:
                x = self.adjuntar(x, self.frase(c))
        return self.coordinar(x, cp)

    def coordinar(self, x, conj, construir=None):
        if not conj:
            return x
        c, resto = conj[0], conj[1:]
        cc = [k for k in self.dep(c, "cc") if k.id < c.id]
        b = (construir or self.frase)(c)
        b = self.coordinar(b, resto, construir)
        y = self.proy(self.nuc("&", cc, nulo="∅"), b, f"La conjunción «{cc[0].forma if cc else '∅'}» toma «{b.texto()}» como complemento.")
        return self.espec(y, x, f"El primer coordinado «{x.texto()}» ocupa el especificador de &P.")

    def _nominal(self, t, izq, der):
        sd = self.o["sd"] or self.mp
        rel = lambda c: c.rel.split(":")[0]
        fi = [self.fmt(self.phi(t))]
        junto = [t]
        for c in list(der):
            if rel(c) in ("flat", "fixed", "goeswith") and c.id == junto[-1].id + 1:
                junto.append(c)
                junto += [d for d in self.dep(c, "flat", "fixed")]
                der.remove(c)
        # Pronombres y determinantes sin nombre: núcleos D
        if sd and t.upos in ("PRON", "DET") and not any(rel(c) in ("det", "amod", "nummod") for c in izq):
            d = self.nuc("D", junto)
            x = self.proy(d)
            for c in der:
                x = self.adjuntar(x, self.frase(c, tipo="rel" if rel(c) == "acl" else None), der=True)
            cerrado = False
        else:
            cat = "Num" if t.upos == "NUM" else "A" if t.upos == "ADJ" and not sd else "N"
            n = self.nuc(cat, junto)
            sube = self.mp and self.idi == "es" and der and rel(der[0]) == "amod"
            pos = []
            if sube:    # «casa blanca»: el nombre asciende a n y precede al adjetivo
                while der and rel(der[0]) == "amod":
                    pos.append(der.pop(0))
            x = None
            if der and rel(der[0]) == "nmod" and self._complemento_n(der[0]):
                x = self.proy(n, self.frase(der.pop(0)))
            x = x or self.proy(n)
            for c in reversed(pos):
                x = self.adjuntar(x, self.frase(c))
            if sube:
                nn = self.nuc("n", nulo="∅")
                x = self.proy(nn, self.cerrar(x))
                self.mover_nucleo(n, nn, x, f"«{t.forma}» asciende de N a n y precede al adjetivo.")
            for c in der:
                if rel(c) == "case":
                    x = self.cerrar(x)
                    x = Nodo("P", 2, [x, self.nuc("P", [c])])
                    continue
                x = self.adjuntar(x, self.frase(c, tipo="rel" if rel(c) == "acl" else None, ctrl=t.id) if rel(c) == "acl"
                                  else self.frase(c), der=True)
            cerrado = False
        tiene_d = t.upos in ("PRON", "DET") and sd and x.cat == "D"
        for c in izq:
            r, uno = rel(c), not [k for k in self.hijos_de[c.id] if k.upos != "PUNCT"]
            gen = [k for k in self.dep(c, "case") if k.id > c.id]
            if r == "nmod" and gen:              # genitivo sajón
                pos = self.frase(c, excluir={k.id for k in gen})
                if sd:
                    x = self.proy(self.nuc("D", gen), self.cerrar(x))
                    x = self.espec(x, pos, f"El poseedor «{pos.texto()}» ocupa el especificador de D «{gen[0].forma}».")
                else:
                    x = self.espec(x, Nodo("Det", 2, [pos, self.nuc("Det", gen)]))
                tiene_d = cerrado = True
            elif (r == "det" or (r == "nmod" and c.upos in ("PRON", "DET") and uno and c.id < t.id)) and uno:
                if not sd:
                    dn = self.nuc("Det", [c])
                    x = self.adjuntar(x, dn) if cerrado else self.espec(x, dn, f"El determinante «{c.forma}» ocupa el especificador del SN.")
                    cerrado = tiene_d = True
                elif not tiene_d and c.lema not in L.CUANT_TOTAL:
                    x = self.proy(self.nuc("D", [c]), self.cerrar(x))
                    tiene_d = True
                else:
                    x = self.proy(self.nuc("Q" if c.lema in L.CUANT_TOTAL else "Dem", [c]), self.cerrar(x))
                    tiene_d = True
            elif r == "nummod" and uno and x.cat in ("N", "n"):
                x = self.proy(self.nuc("Num", [c]), self.cerrar(x)) if sd else self.adjuntar(x, self.frase(c))
            else:
                x = self.adjuntar(x, self.frase(c))
        if sd and not tiene_d:
            x = self.proy(self.nuc("D", nulo="∅"), self.cerrar(x), f"D nulo selecciona «{x.texto()}»: todo argumento es un SD.")
        x = self.cerrar(x)
        x.rasgos = fi
        return x

    def _complemento_n(self, c):
        cs = [k.lema for k in self.dep(c, "case")]
        if self.idi == "ru":
            return not cs and c.feats.get("Case") == "Gen"
        return bool(cs) and cs[0] in ("de", "of")

    def _lexico(self, t, izq, der):
        cat = {"ADJ": "A", "ADV": "Adv", "VERB": "A", "AUX": "V", "ADP": "P", "NOUN": "N", "INTJ": "Intj",
               "PART": "Prt", "SCONJ": "C", "CCONJ": "&"}.get(t.upos, "X")
        rel = lambda c: c.rel.split(":")[0]
        junto = [t]
        for c in list(der):
            if rel(c) in ("fixed", "flat", "goeswith") and c.id == junto[-1].id + 1:
                junto.append(c)
                der.remove(c)
        x = self.proy(self.nuc(cat, junto))
        if der and rel(der[0]) in ("obl", "obj", "xcomp", "ccomp", "nmod", "iobj"):
            x = self.proy(x.hijos[0], self.frase(der.pop(0)))
        for c in der:
            x = self.adjuntar(x, self.frase(c), der=True)
        for c in izq:
            x = self.adjuntar(x, self.frase(c))
        return self.cerrar(x)

    # ================================================================ ORACIONES
    def _items(self, h, tipo):
        """Clasifica los dependientes de la oración encabezada por h."""
        idi, hs = self.idi, [c for c in self.hijos_de[h.id] if c.upos != "PUNCT"]
        rel = lambda c: c.rel.split(":")[0]
        cop = next((c for c in hs if rel(c) == "cop"), None)
        nov = cop is not None or h.upos not in ("VERB", "AUX")
        c = type("Oracion", (), {})()
        c.h, c.nov, c.cop, c.tipo = h, nov, cop, tipo
        c.V = cop if nov else h
        c.S = c.expl = None
        c.items, c.cl, c.auxs, c.neg, c.marcas, c.conj, c.frase = [], [], [], [], [], [], {h.id}
        c.incorp, c.to = [], None
        es_rel = tipo == "rel"
        subord = tipo != "matriz"
        for t in sorted(hs, key=lambda k: k.id):
            r = rel(t)
            sale = t.id in self.extr
            if r == "conj":
                if nov and not self.es_oracion(t):
                    c.frase |= self.sub(t)
                else:
                    c.conj.append(t)
                continue
            if r == "cc":
                if not (rel(h) == "conj" and t.id < h.id):
                    c.items.append(Item("disc", t, t.id))
                continue
            if r == "cop":
                continue
            if r == "aux":
                if t.lema in ("бы", "б") or t.upos == "PART":
                    c.items.append(Item("part", t, t.id))
                else:
                    c.auxs.append(t)
                continue
            if r == "mark":
                if idi == "en" and t.forma.lower() == "to":
                    c.to = t
                    c.auxs.append(t)
                else:
                    c.marcas.append(t)
                continue
            if t.lema in L.NEGACION[idi] and r == "advmod" or t.forma.lower() in L.NEGACION[idi] and r in ("advmod",):
                c.neg.append(t)
                continue
            if idi == "es" and t.upos == "PRON" and t.forma.lower() in L.CLITICOS_ES and r in (
                    "obj", "iobj", "obl", "expl", "nmod", "det") and not self.dep(t, "case"):
                rol = None if r == "expl" else "obj" if t.rel == "obj" else "meta"
                it = Item(rol or "expl", t, t.id, cl=True, sale=sale)
                c.cl.append(it)
                continue
            if r in ("nsubj", "csubj") and c.S is None and not (r == "csubj" and any(rel(k) == "expl" for k in hs) and idi == "en"):
                c.S = Item("S", t, self.ini(t), sale=sale)
                c.S.wh = self.tiene_wh(t, subord) if r == "nsubj" else False
                continue
            if r == "expl" and idi == "en":
                c.expl = Item("expl", t, t.id)
                continue
            if r in ("compound", "flat", "fixed", "goeswith") and not nov and abs(t.id - h.id) == 1:
                c.incorp.append(t)
                continue
            if nov and self._de_la_frase(h, t, cop):
                c.frase |= self.sub(t)
                continue
            if r == "det" and not nov:                       # «al salir»
                c.items.append(Item("detv", t, t.id))
                continue
            cs = [k for k in self.dep(t, "case")]
            rol = {"obj": "obj", "iobj": "meta", "ccomp": "comp", "xcomp": "xcomp", "csubj": "comp"}.get(r, "adj")
            if r == "obl" and (t.rel == "obl:arg" or (cs and cs[0].lema in L.P_META[idi] and h.lema in L.VERBOS_META[idi])):
                rol = "meta"
            if r in ("discourse", "vocative", "parataxis", "list", "dep", "orphan", "dislocated", "reparandum"):
                rol = "disc"
            if r in ("nsubj",):
                rol = "obj"
            it = Item(rol, t, self.ini(t), sale=sale)
            it.wh = rol != "disc" and r not in ("ccomp", "xcomp", "advcl", "csubj", "acl") and self.tiene_wh(t, subord)
            varada = [k for k in cs if k.id > t.id and k.id != t.id + 1 and idi == "en"] if (it.wh or es_rel) else []
            if varada:
                it.varada, it.ini, it.sale = varada[0], varada[0].id, False
                it.wh = False
                if not sale:
                    c.items.append(Item("extr", t, t.id, extr=True, wh=True))
            c.items.append(it)
        # lo que se extrae de una subordinada y aterriza aquí
        for d, camino in self.extr.items():
            if camino[-1] == h.id:
                t = self.toks[d]
                cl = idi == "es" and t.forma.lower() in L.CLITICOS_ES and t.upos == "PRON"
                it = Item("extr", t, t.id, extr=True, cl=cl)
                it.wh = self.tiene_wh(t, subord)
                (c.cl if cl else c.items).append(it)
        if nov:
            pr = Item("pred", h, min(k for k in c.frase if self.toks[k].upos != "PUNCT"), sale=h.id in self.extr)
            pr.wh = self.tiene_wh(h, subord)
            c.items.append(pr)
            c.pred = pr
        c.items.sort(key=lambda i: i.ini)
        c.paso_por = [d for d, cam in self.extr.items() if h.id in cam[1:]]
        return c

    def _de_la_frase(self, h, t, cop):
        r = t.rel.split(":")[0]
        if r in ("det", "amod", "case", "nmod", "nummod", "acl", "compound", "flat", "appos", "fixed", "goeswith"):
            return True
        if r in ("nsubj", "csubj", "cop", "aux", "mark", "expl", "advcl", "parataxis", "discourse", "vocative", "ccomp"):
            return r in ("ccomp", "advcl") and h.upos == "ADJ" and t.id == h.id + 1
        if h.upos in ("ADJ", "ADV"):
            if t.id < h.id:
                return r == "advmod" and all(k in self.sub(t) | {h.id} for k in range(t.id, h.id + 1))
            return r in ("obl", "xcomp", "obj") and self.ini(t) == h.id + 1
        return False

    def oracion(self, h, tipo="matriz", nivel="SC", suj=None, ctrl=None):
        c = self._items(h, tipo)
        idi, V = self.idi, c.V
        S = c.S
        pred = getattr(c, "pred", None)
        c.auxs = sorted((a for a in c.auxs if V is None or a.id < V.id or a.id < h.id), key=lambda a: a.id)
        if V is not None:
            vpos = V.id
        elif S and pred.ini < S.ini:
            vpos = (max(self.sub(S.tok)) + .5) if pred.wh else pred.ini - .5
        else:
            vpos = pred.ini - .5
        fin = c.auxs[0] if c.auxs else V
        fpos = fin.id if fin else vpos
        ff = fin.feats if fin else {}
        finita = fin is None or (fin is not c.to and (ff.get("VerbForm") == "Fin" or ff.get("Mood") in
                 ("Ind", "Sub", "Imp", "Cnd") or fin.lema in L.AUX_EN_T))
        imper = ff.get("Mood") == "Imp"
        pasiva = any(a.rel == "aux:pass" for a in self.dep(h, "aux")) or (S and S.tok.rel.endswith(":pass")) or \
            (idi == "ru" and h.feats.get("Voice") == "Pass") or \
            (h.rel.startswith("acl") and h.feats.get("VerbForm") == "Part" and h.feats.get("Tense") != "Pres" and not S and idi != "ru")

        # ---- relativas: operador nulo si no hay pronombre relativo con contenido
        comp_rel = None
        if tipo == "rel" and finita:
            cand = [i for i in ([S] if S else []) + c.items if i.wh]
            for i in cand:
                if i.tok and i.tok.forma.lower() in ("que", "that") and not self.hijos_de[i.tok.id]:
                    comp_rel, i.nulo = i.tok, "Op"
                    break
            if not cand and not any(i.varada or i.extr for i in c.items) and not c.paso_por:
                rol = "S" if not S and (idi == "en" or not any(i.rol == "obj" for i in c.items + c.cl) or True) else "obj"
                op = Item(rol, None, self.ini(h) - .5, clave=("op", h.id), wh=True, nulo="Op")
                if rol == "S":
                    S = op
                else:
                    c.items.insert(0, op)

        # ---- sujeto sin realización fonética
        nulo_s = False
        xc = next((i.tok for i in c.items if i.rol == "xcomp"), None)
        impers = h.lema in L.METEOROLOGICOS or (h.lema in L.ASCENSO[idi] and xc is not None and xc.lema in L.METEOROLOGICOS) \
            or (c.nov and not S and c.cop is None and not c.expl) \
            or (h.lema == "hacer" and any(i.rol == "obj" and i.tok.lema in L.CLIMA for i in c.items))
        if suj and suj[0] == "mec":
            S = suj[1]
            S.rol = "S"
        elif suj and suj[0] == "asc" and not S:
            S = Item("S", suj[2], -1, clave=suj[1])
            S.expl_asc = suj[3] == "pro_expl"
            S.nulo = suj[3]
            nulo_s = True
        elif not S and not c.expl:
            nulo_s = True
            tipo_n = "pro" if finita else "PRO"
            if finita and idi == "en" and not imper:
                tipo_n = "e"
            S = Item("S", None, -1, clave=("s", h.id), nulo="pro_expl" if impers and finita else tipo_n)
            if ctrl is not None and S.nulo != "pro_expl" and not (tipo == "rel" and finita):
                self._idx.setdefault(S.clave, self.indice(ctrl))
                if ctrl in self.reg:
                    self.reg[ctrl].idx = self.indice(ctrl)
        c.S = S
        if impers and h.lema == "haber":       # «hay dos libros»: impersonal con argumento interno
            for i in c.items:
                i.rol = "obj" if i.rol == "S" else i.rol
        interno = S is not None and not c.nov and S.nulo != "pro_expl" and (
            pasiva or (h.lema in L.INACUSATIVOS[idi] and not any(i.rol == "obj" for i in c.items + c.cl)))
        # «se venden casas»: con se y sujeto posverbal, el sujeto es el argumento interno
        if idi == "es" and S and not nulo_s and not c.nov and S.ini > vpos and any(i.tok.forma.lower() == "se" and i.rol == "expl" for i in c.cl):
            interno = True

        # ---- geometría superficial
        epp = c.expl or S
        inv = bool(epp and epp.ini > fpos and fin is not None and not nulo_s and epp.nulo is None and (
            (epp.ini < vpos) or
            (fin is V and epp.ini > vpos and (idi == "en" and V.lema == "be" and (c.expl is not None or not any(
                i.ini < fpos and not i.wh and i.rol != "disc" for i in c.items)) or
                idi == "es" and self.interrog and tipo == "matriz") and
             not any(vpos < i.ini < epp.ini for i in c.items))))
        s_post = bool(S and not nulo_s and S.nulo is None and S.ini > vpos and not (inv and epp is S))
        li = next((i for i in c.items if i.tok and i.tok.lema == "ли"), None) or \
            next((Item("li", t, t.id) for t in self.hijos_de[h.id] if t.lema == "ли"), None)
        if li:
            c.items = [i for i in c.items if i.tok is not li.tok]
            if S and li.ini == fpos + 1 and S.ini > li.ini:
                s_post = False
        v_alto = fin is V and V is not None and (
            idi == "es" or s_post or (li is not None and li.ini == fpos + 1) or
            (V.lema in ("be", "быть") and finita))
        v_asp = bool(c.auxs) and s_post and V is not None
        sube = v_alto or v_asp

        # ---- argumentos: concordancia de control, ascenso y MEC para las subordinadas
        for i in list(c.items):
            if i.rol == "xcomp":
                obj = next((k for k in c.items + c.cl if k.rol == "obj"), None)
                meta = next((k for k in c.items + c.cl if k.rol == "meta"), None)
                if obj and not obj.cl and vpos < obj.ini < i.ini and h.lema in L.MEC[idi] and not obj.sale:
                    c.items.remove(obj)
                    i.ini = min(i.ini, obj.ini)
                    i.suj = ("mec", obj)
                elif h.lema in L.ASCENSO[idi] and not obj and S and not (idi == "es" and h.lema == "dejar"):
                    i.suj = ("asc", S.clave, S.tok, S.nulo)
                    c.ascenso = True
                else:
                    k = obj or meta
                    i.ctrl = (k if k and h.lema not in L.CONTROL_SUJETO else S).clave if (k or S) else None
            elif i.rol == "adj" and S and S.nulo != "pro_expl" and i.tok.feats.get("VerbForm") in ("Inf", "Ger", "Part", "Conv") \
                    and not self.dep(i.tok, "nsubj", "aux"):
                obj = next((k for k in c.items if k.rol == "obj"), None)
                i.ctrl = (obj if obj and h.lema in L.MEC[idi] else S).clave
        asc = getattr(c, "ascenso", False)

        # ================= base léxica
        incorp = sorted([V] + c.incorp, key=lambda t: t.id) if V else []
        nV = self.nuc("V", incorp, nulo="∅")
        post = [i for i in c.items if i.ini > vpos and i.rol not in ("disc", "part")]
        cola = [i for i in c.items if i.ini > vpos and i.rol == "disc"]
        pre = [i for i in c.items if i.ini < vpos]
        partes = [i for i in post if i.rol == "part"] + [i for i in c.items if i.rol == "part" and i.ini > vpos]
        dobl = {i.rol for i in c.items if i.arg}
        mudos = [i for i in pre if i.arg and not i.extr]
        cl_arg = [i for i in c.cl if i.rol in ("obj", "meta") and i.rol not in dobl and not i.extr]
        s_ext = S is not None and not interno and not asc and not c.nov and S.nulo != "pro_expl"
        if s_post:
            pre_s = [i for i in post if i.ini < S.ini]
            resto = [i for i in post if i.ini > S.ini]
            if interno:
                resto = [S] + resto
        else:
            pre_s, resto = [], list(post)
            if interno and S is not None:
                mudos = mudos + [S]
        mudos = mudos + [i for i in pre_s if i.arg] + cl_arg
        sale_adj = [i for i in pre if not i.arg and i.wh and not i.extr and i.rol == "adj"]
        k = next((n for n, i in enumerate(resto) if i.arg), None)
        pre_a = resto[:k] if k else []
        if k:
            resto = resto[k:]
        extrapon = None
        if c.nov:
            x = self._base_copulativa(c, S, nV, mudos, resto, pre_a, nulo_s or not s_post)
            obj_n = None
            resto = [i for i in resto if i is not pred]
        else:
            vis = [i for i in resto[:2] if i.arg]
            if len(vis) == 2 and resto[1] is not vis[1]:
                vis = vis[:1]
            if vis and resto[0] is not vis[0]:
                vis = []
            resto = [i for i in resto if i not in vis]
            comp, esp, otros = self._repartir(vis, mudos)
            x = self.proy(nV, self.base(comp)) if comp else self.proy(nV)
            if esp and self.mp:
                x = self.espec(x, self.base(esp))
            elif esp:
                x = self.adjuntar(x, self.base(esp), der=True, op="Proyección",
                                  desc=f"Segundo argumento interno de V: «{self.reg[esp.clave].texto()}».")
            for i in otros:
                x = self.adjuntar(x, self.base(i), der=True)
            if pre_a:
                if self.mp or sube:
                    for i in reversed(pre_a):
                        x = self.adjuntar(self.cerrar(x) if self.mp else x, self.base(i))
                else:
                    extrapon = comp
                    for i in pre_a:
                        x = self.adjuntar(x, self.base(i), der=True)
        # ---- capa verbal superior
        vh = nV
        obj_n = next((i for i in ([] if c.nov else [i for i in c.items + c.cl if i.rol == "obj"]) if i.clave in self.reg), None)
        transitivo = s_ext and not c.nov
        if self.mp:
            lab = "v*" if transitivo else "v"
            v = self.nuc("v", nulo="∅")
            v.etiqueta = lab if transitivo else None
            x = self.proy(v, self.cerrar(x), f"v{'*' if transitivo else ''} selecciona SV." if self.o.get("etiquetas") == "es"
                          else f"{lab} selecciona VP{' e introduce el argumento externo' if transitivo else ' (defectivo: sin argumento externo ni acusativo)'}.")
            if nV.partes:
                self.mover_nucleo(nV, v, x, f"«{nV.texto()}» asciende de V a v.")
            vh = v
        if obj_n and self.reg[obj_n.clave].cat not in ("C", "T"):
            self.concordar("v*" if self.mp else "V", self.reg[obj_n.clave], obj_n, "AC", None, x)
        if not self.mp:
            for i in resto + sale_adj:
                x = self.adjuntar(x, self.base(i), der=True)
        if s_ext and (self.o["suj_interno"] or self.mp or s_post or not finita):
            ns = self.base(S)
            x = self.espec(x, ns, f"El argumento externo «{ns.texto()}» se ensambla en el especificador de {'v*P' if self.mp else 'V (hipótesis del sujeto interno al SV)'}.")
        x = self.cerrar(x)
        if extrapon:
            x = self.adjuntar(x, self.mover(extrapon.clave, "extraposición"), der=True, op="Muévase-α",
                              desc="El complemento se extrapone a la derecha del adjunto.")
        if self.mp:
            for i in resto + sale_adj:
                x = self.adjuntar(x, self.base(i), der=True)
        for i in reversed(pre_s):
            if i.arg:
                x = self.adjuntar(x, self.mover(i.clave, "scrambling"), op=self._opm(),
                                  desc="El argumento se antepone al sujeto posverbal (scrambling).")
            else:
                x = self.adjuntar(x, self.base(i))
        if self.mp and transitivo:
            borde = [i.clave for i in c.items if i.arg and not i.extr and not i.cl and i in mudos and i not in pre_s and
                     (i.wh or i.sale or i.ini < (S.ini if S and not nulo_s else fpos))]
            borde += [d for d in c.paso_por if d in self.reg and not self._es_cl(d)]
            borde += [i.clave for i in c.items if i.extr and i.clave in self.reg and i.clave not in borde
                      and i.clave not in c.paso_por and self._dentro_sv(i.clave, x)]
            for q in borde:
                x = self.espec(x, self.mover(q, "borde de fase"), op="Mueve (Ensamble interno)",
                               desc="El elemento pasa por el borde de v*P para escapar de la fase (Condición de Impenetrabilidad de la Fase).")
            self.fases.append({"fase": "v*P", "transferido": "complemento de v*"})
            self.paso("Transferencia", "v*P es una fase: su complemento se transfiere a FF y FL.", x)

        # ================= campo medio
        if v_asp:
            asp = self.nuc("Asp", nulo="∅")
            x = self.proy(asp, x)
            self.mover_nucleo(vh, asp, x, f"«{vh.texto()}» asciende a Asp y precede al sujeto.")
            x = self.cerrar(x)
            vh = asp
        s_pre = S is not None and not s_post and not nulo_s
        if c.auxs:
            medio = [i for i in pre if i.ini > fpos and not i.extr] + \
                [Item("neg", n, n.id) for n in c.neg if fpos < n.id < vpos] + \
                [Item("aux", a, a.id) for a in c.auxs[1:]] + \
                [Item("nexo", m, m.id) for m in c.marcas if m.id > fpos] + \
                [i for i in c.items if i.extr and i.ini > fpos and i.ini < vpos]
        else:
            ref = S.ini if s_pre else fpos
            medio = [] if v_alto else [i for i in pre if ref < i.ini and s_pre]
            medio += [Item("neg", n, n.id) for n in c.neg if n.id < vpos and not v_alto]
        medio.sort(key=lambda i: i.ini)
        en_medio = {id(i) for i in medio}
        alta = medio.pop(0) if medio and medio[0].rol == "neg" and c.auxs else None
        for i in reversed(medio):
            x = self._medio(x, i)

        # ================= T
        neg_pre = [n for n in c.neg if n.id < fpos and (c.auxs or v_alto)]
        tiempo = ("inf" if not finita else "imp" if imper else
                  {"Past": "pas", "Pres": "pres", "Fut": "fut", "Imp": "pas"}.get(ff.get("Tense"), "pres"))
        rT = [f"[{tiempo}]"]
        if c.auxs:
            en_t = fin.lema in L.AUX_EN_T or fin is c.to or (idi == "ru" and fin.rel == "aux" and fin.lema == "быть")
            if en_t:
                src = None
                nT = self.nuc("T", [fin], rasgos=rT)
            else:
                src = self.nuc(self._cat_aux(fin), [fin])
                x = self.cerrar(self.proy(src, x))
                nT = self.nuc("T", nulo="∅", rasgos=rT)
        else:
            src = vh if v_alto else None
            nT = self.nuc("T", nulo="∅", rasgos=rT)
        negs = ([alta.tok] if alta else []) + neg_pre
        if idi == "en" and neg_pre:
            negs = [alta.tok] if alta else []
        for n in negs:
            nn = self.nuc("Neg", [n])
            x = self.cerrar(self.proy(nn, x))
            incorpora = n in neg_pre or (inv and n.id < epp.ini)
            if incorpora:
                if src is not None:
                    self.mover_nucleo(src, nn, x, f"«{src.texto()}» asciende a Neg y forma un núcleo complejo.")
                src = nn
        x = self.proy(nT, x, f"T{'' if finita else ' no finito'} [{tiempo}] selecciona {self.nom(x)}.")
        if src is not None:
            self.mover_nucleo(src, nT, x, f"«{src.texto()}» asciende a T.")
        for i in partes:
            nT.partes = sorted(nT.partes + [(i.tok.id, i.tok.forma, "Prt")])
        for i in c.cl:
            if i.sale:
                continue
            nT.partes = sorted(nT.partes + [(i.tok.id, i.tok.forma, "Cl")])
            nT.amalgama = "Cl+" + (nT.amalgama or "T")
            if i.clave in self.reg:
                b = self.reg[i.clave]
                b.idx, b.mudo = self.indice(i.clave), True
                self.movs.append({"de": b.uid, "a": nT.uid, "tipo": "clítico", "idx": b.idx, "texto": i.tok.forma})
                self.paso("Movimiento de clítico", f"El clítico «{i.tok.forma}» se mueve desde su posición argumental y se adjunta a T.", self._ver(x))
            else:
                self.paso("Clítico", f"«{i.tok.forma}» se realiza como clítico en T" +
                          (" (doblado por el sintagma pleno)." if i.rol != "expl" else " (sin papel temático)."), self._ver(x))
        # concordancia T–sujeto
        if S and S.clave in self.reg and not (suj and suj[0] == "mec"):
            n = self.reg[S.clave]
            if finita and S.nulo not in ("pro_expl",):
                self.concordar("T", n, S, "NOM", fin, x)
        if finita is False and S and S.nulo == "PRO" and S.clave in self.reg:
            self.reg[S.clave].rasgos = ["Caso:nulo"]
        entre = [i for i in pre if id(i) not in en_medio and s_pre and S.ini < i.ini < fpos and not i.wh]
        entre += [Item("neg", n, n.id) for n in neg_pre if idi == "en" and s_pre and n.id > S.ini]
        for i in sorted(entre, key=lambda i: -i.ini):
            x = self.adjuntar(x, self.mover(i.clave, "scrambling") if i.arg or i.extr else self.base(i),
                              op=self._opm() if i.arg or i.extr else None)
        if c.expl:
            e = self.registrar(self.cerrar(self.proy(self.nuc("D", [c.expl.tok]))), c.expl.clave)
            x = self.espec(x, e, f"El expletivo «{c.expl.tok.forma}» satisface el PPA de T.")
        elif S and not s_post:
            if S.nulo == "pro_expl" and S.clave not in self.reg:
                x = self.espec(x, self.base(S), "Un pro expletivo satisface el PPA de T.")
            elif S.clave in self.reg:
                nv = self.mover(S.clave, "A")
                x = self.espec(x, nv, f"«{nv.texto()}» asciende al especificador de {self.nom(Nodo('T', 2))} " +
                               ("para satisfacer el rasgo PPA (EPP)." if self.mp else "para recibir caso."), op=self._opm())
            else:
                nv = self.base(S)
                x = self.espec(x, nv, f"El sujeto «{nv.texto()}» se genera en el especificador de {self.nom(Nodo('T', 2))}.")
                if finita and S.nulo != "pro_expl":
                    self.concordar("T", nv, S, "NOM", fin, x)
        x = self.cerrar(x)

        # ================= periferia izquierda
        izq = [i for i in pre if id(i) not in en_medio and i not in entre]
        izq += [Item("neg", n, n.id) for n in neg_pre if idi == "en" and not (s_pre and n.id > S.ini)]
        izq += [Item("marca", m, m.id) for m in c.marcas if m.id < fpos or not c.auxs]
        if comp_rel is not None:
            izq = [i for i in izq if i.tok is not comp_rel]
        if S and s_pre and (S.wh or S.sale):
            izq.append(S)
        izq = [i for i in izq if not i.sale]
        izq.sort(key=lambda i: i.ini)
        nC, hay_c = None, False
        tp_conj = c.conj if c.conj and not (inv or li or any(self._con_periferia(k) for k in c.conj)) and nivel != "ST" else []
        if tp_conj and not any(i.wh for i in izq):
            while izq and izq[-1].rol not in ("marca", "disc"):
                x = self._izquierda(x, izq.pop())
            x = self.coordinar(x, tp_conj, lambda k: self.oracion(k, "sub", nivel="ST", ctrl=S.clave if S else None))
            c.conj = []

        q = self.interrog and tipo == "matriz"
        rC = ["[Q]"] if q else ["[Rel]"] if tipo == "rel" else []

        def poner_c(x, toks=(), rasgos=()):
            nonlocal nC, hay_c
            nC, hay_c = self.nuc("C", toks, nulo="∅", rasgos=rasgos or rC), True
            return self.proy(nC, x, f"C «{nC.texto()}» {'(fuerza interrogativa) ' if q else ''}selecciona {self.nom(x)}.")

        if inv or (li and li.ini == fpos + 1):
            x = poner_c(x, [li.tok] if li else ())
            self.mover_nucleo(nT, nC, x, f"«{nT.texto()}» asciende de T a C (inversión).")
        elif li:
            x = poner_c(x, [li.tok])
        elif comp_rel is not None:
            x = poner_c(x, [comp_rel])
            op = S if S and S.nulo == "Op" else next((i for i in c.items if i.nulo == "Op"), None)
            if op and op.sale is False:
                x = self.espec(x, self.mover(op.clave, "A'"), op=self._opm(),
                               desc=f"El operador relativo nulo se mueve al especificador de C «{comp_rel.forma}».")
            izq = [i for i in izq if i is not op]
        while izq:
            i = izq.pop()
            if i.rol == "marca":
                fijo = [i.tok] + self.dep(i.tok, "fixed", "goeswith")
                while izq and izq[-1].rol == "marca" and izq[-1].ini == i.ini - 1 and self.idi != "es":
                    i = izq.pop()
                    fijo = [i.tok] + self.dep(i.tok, "fixed") + fijo
                if hay_c or (i.tok.upos == "ADP" and not (idi == "en" and i.tok.lema == "for" and s_pre)):
                    if not hay_c and not (suj and suj[0] == "asc"):
                        x = poner_c(x)
                    x = self.cerrar(self.proy(self.nuc("P", fijo), self.cerrar(x)))
                else:
                    x = poner_c(x, sorted(fijo, key=lambda t: t.id))
            elif i.rol == "detv":
                x, hay_c = self.cerrar(self.proy(self.nuc("D", [i.tok]), self.cerrar(x), f"«{i.tok.forma}» nominaliza el infinitivo.")), True
            elif i.wh:
                if not hay_c:
                    x = poner_c(x, rasgos=["[Rel]"] if tipo == "rel" else ["[Qu]"])
                nv = self.mover(i.clave, "A'")
                x = self.espec(x, nv, op=self._opm(), desc=f"«{nv.texto()}» se mueve al especificador de C" +
                               (" (rasgo Qu de C)." if tipo != "rel" else " (relativización)."))
            else:
                if hay_c:
                    x = self.cerrar(x)
                x = self._izquierda(x, i)
        necesita = nivel == "SC" and not (suj and suj[0] in ("asc", "mec"))
        if not hay_c and necesita:
            x = poner_c(x)
        for d in [i.clave for i in [S] + c.items if i and i.sale and not i.cl] + \
                [d for d in c.paso_por if self.extr[d][-1] != h.id and not self._es_cl(d)] + \
                [i.clave for i in c.items if i.varada and i.clave in self.extr]:
            if hay_c and d in self.reg:
                x = self.espec(x, self.mover(d, "A'"), op=self._opm(),
                               desc="Movimiento cíclico: el elemento extraído hace escala en el especificador de C.")
        x = self.cerrar(x)
        for i in cola:
            x = self.adjuntar(x, self.base(i), der=True)
        if hay_c and self.mp:
            self.fases.append({"fase": "CP", "transferido": "complemento de C"})
            self.paso("Transferencia", "CP es una fase: el complemento de C se transfiere a las interfaces.", x)
        if c.conj:
            x = self.coordinar(x, c.conj, lambda k: self.oracion(k, "sub" if self._con_periferia(k) else tipo,
                                                                ctrl=S.clave if S else None))
        return x

    # ---------------------------------------------------------------- auxiliares de oracion()
    def _opm(self):
        return "Mueve (Ensamble interno)" if self.mp else "Muévase-α"

    def _es_cl(self, d):
        t = self.toks[d]
        return self.idi == "es" and t.upos == "PRON" and t.forma.lower() in L.CLITICOS_ES

    def _dentro_sv(self, clave, x):
        return any(n is self.reg[clave] for n in x.recorrer())

    def _con_periferia(self, k):
        return any(t.upos == "SCONJ" or self.tiene_wh(t) for t in self.hijos_de[k.id] if t.id < k.id)

    def _cat_aux(self, a):
        if a.rel == "aux:pass":
            return "Pas"
        return {"haber": "Perf", "have": "Perf", "estar": "Prog", "be": "Prog", "быть": "Pas"}.get(a.lema, "Mod")

    def _medio(self, x, i):
        if i.rol == "neg":
            return self.cerrar(self.proy(self.nuc("Neg", [i.tok]), x))
        if i.rol == "aux":
            return self.cerrar(self.proy(self.nuc(self._cat_aux(i.tok), [i.tok]), x))
        if i.rol in ("nexo", "part"):
            return self.cerrar(self.proy(self.nuc("Asp" if i.rol == "nexo" else "Mod", [i.tok]), x))
        if i.arg or i.extr:
            return self.adjuntar(x, self.mover(i.clave, "scrambling"), op=self._opm(),
                                 desc=f"«{self.reg[i.clave].texto()}» se antepone al verbo (scrambling).")
        return self.adjuntar(x, self.base(i))

    def _izquierda(self, x, i):
        if i.rol == "part":           # «если бы…»
            return self.cerrar(self.proy(self.nuc("Mod", [i.tok]), self.cerrar(x)))
        if (i.arg or i.extr) and i.clave in self.reg:
            nv = self.mover(i.clave, "A'")
            t = self.proy(self.nuc("Top", nulo="∅"), self.cerrar(x))
            return self.cerrar(self.espec(t, nv, f"«{nv.texto()}» se antepone como tópico o foco.", op=self._opm()))
        return self.adjuntar(self.cerrar(x), self.base(i))

    def _repartir(self, vis, mudos):
        """Reparte los argumentos internos entre complemento, segundo argumento y resto."""
        mudos = list(mudos)
        if len(vis) == 2:
            return (vis[1], vis[0], mudos) if self.mp else (vis[0], vis[1], mudos)
        if vis:
            a = vis[0]
            if not mudos:
                return a, None, []
            z = next((m for m in mudos if m.rol in TEMA), mudos[0]) if a.rol == "meta" else mudos[0]
            otros = [m for m in mudos if m is not z]
            return (a, z, otros) if a.rol in TEMA or self.mp else (z, a, otros)
        if not mudos:
            return None, None, []
        t = next((m for m in mudos if m.rol in TEMA), mudos[0])
        r = [m for m in mudos if m is not t]
        return t, (r[0] if r else None), r[1:]

    def _base_copulativa(self, c, S, nV, mudos, resto, pre_a, libre):
        p = self.base(c.pred)
        if S is not None and S.nulo != "pro_expl" and (self.mp or self.o["suj_interno"] or not libre or not (S.nulo is None)):
            s = self.base(S)
            if self.mp:
                x = self.cerrar(self.espec(self.proy(self.nuc("Pred", nulo="∅"), p), s,
                                           f"«{s.texto()}» es el sujeto de la predicación."))
            else:
                x = Nodo("SC", 2, [s, p])
                self.paso("Proyección", f"Cláusula reducida: «{s.texto()}» se predica de «{p.texto()}».", x)
        else:
            x = p
        for i in reversed(pre_a):
            x = self.adjuntar(x, self.base(i))
        for i in mudos:       # experimentantes: «Мне холодно»
            if i.arg and i is not S and i is not c.pred and not i.extr:
                x = self.adjuntar(x, self.base(i), desc=f"El experimentante «{i.tok.forma}» se adjunta a la predicación.")
        return self.proy(nV, x, f"La cópula «{nV.texto()}» selecciona la predicación.")

    def base(self, i):
        """Construye el sintagma de un ítem en su posición de base."""
        if i.clave in self.reg and i.extr:
            return self.reg[i.clave]
        if i.rol == "S" and i.ini == -1 and i.clave in self.reg:
            return self.reg[i.clave]
        if i.nulo:
            x = Nodo("D" if self.o["sd"] or self.mp else "N", 2, [Nodo("D" if self.o["sd"] or self.mp else "N", 0, nulo=i.nulo)])
            self.numeracion.append({"forma": i.nulo, "cat": "D", "nodo": x.hijos[0]})
            return self.registrar(x, i.clave)
        t = i.tok
        if i.rol in ("neg", "disc") and not self.hijos_de[t.id]:
            return self._lexico(t, [], []) if t.upos not in NOMINAL else self.frase(t)
        if i.varada:
            otros = {k.id for k in self.hijos_de[t.id] if k is i.varada}
            d = self.registrar(self.frase(t, excluir=otros), t.id)
            x = self.cerrar(self.proy(self.nuc("P", [i.varada]), d))
            i.clave = t.id
            return x
        if i.rol == "pred":
            fuera = {k.id for k in self.hijos_de[t.id] if k.id not in self._frase_pred(t)} | {-1}
            return self.registrar(self.frase(t, excluir=fuera), i.clave)
        k = {}
        if self.es_oracion(t):
            suj, ctrl = getattr(i, "suj", None), getattr(i, "ctrl", None)
            k = {"suj": suj, "ctrl": ctrl}
            if suj:
                k["nivel"] = "ST"
        elif i.rol == "xcomp":
            return self.registrar(self._reducida(t, i), i.clave)
        return self.registrar(self.frase(t, **k), i.clave)

    def _frase_pred(self, t):
        cop = next(iter(self.dep(t, "cop")), None)
        r = set()
        for k in self.hijos_de[t.id]:
            b = k.rel.split(":")[0]
            if b == "conj":
                if not self.es_oracion(k):
                    r.add(k.id)
            elif self._de_la_frase(t, k, cop) and not (k.lema in L.NEGACION[self.idi]):
                r.add(k.id)
        return r

    def _reducida(self, t, i):
        """Cláusula reducida: «considera [a Juan inteligente]», «parece [cansado]»."""
        p = self.frase(t)
        suj = getattr(i, "suj", None)
        if suj and suj[0] == "mec":
            s = self.base(suj[1])
        else:
            clave = suj[1] if suj else ("s", t.id)
            s = self.base(Item("S", suj[2], 0, clave=suj[1], nulo=suj[3])) if suj else None
            if s is None:
                if getattr(i, "ctrl", None) is not None:
                    self._idx.setdefault(clave, self.indice(i.ctrl))
                s = self.base(Item("S", None, 0, clave=clave, nulo="PRO"))
        if self.mp:
            return self.cerrar(self.espec(self.proy(self.nuc("Pred", nulo="∅"), p), s))
        x = Nodo("SC", 2, [s, p])
        self.paso("Proyección", f"Cláusula reducida: «{s.texto()}» se predica de «{p.texto()}».", x)
        return x

    # ================================================================ API
    def construir(self):
        raiz = next(t for t in self.toks.values() if t.cabeza == 0)
        if self.es_oracion(raiz):
            x = self.oracion(raiz, "matriz")
        else:
            x = self.frase(raiz)
            if len(self.toks) > 3:
                self.avisos.append(f"Se ha analizado como un sintagma encabezado por «{raiz.forma}», no como una oración. "
                                   "Si debería tener verbo principal, corrige la tabla de dependencias.")
        orden = x.tokens()
        esperado = [t.id for t in self.toks.values() if t.upos != "PUNCT"]
        ok = orden == esperado
        if not ok:
            falta = [self.toks[i].forma for i in esperado if i not in orden]
            self.avisos.insert(0, "El árbol no reproduce el orden de la oración" + (
                f"; faltan: {', '.join(falta)}" if falta else "") + ". Se obtiene: «" +
                " ".join(self.toks[i].forma for i in orden if i in self.toks) + "».")
        self.paso("Resultado", "Árbol completo.", x)
        fin = self.pasos[-1]
        return {"arbol": fin["arbol"], "movs": fin["movs"], "latex": fin["latex"], "corchetes": corchetes(fin["arbol"]),
                "pasos": self.pasos, "concuerda": self.concuerda, "fases": self.fases, "avisos": self.avisos,
                "orden_ok": ok, "raiz": x,
                "numeracion": [{"forma": n["forma"], "cat": n["nodo"].etiqueta or n["cat"]} for n in self.numeracion]}
