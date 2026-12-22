"""Pruebas del motor sobre análisis UD guardados (no cargan los modelos neuronales).
   python -m unittest pruebas.test_motor"""
import itertools
import unittest

from sintaxis.constructor import Constructor
from sintaxis.arbol import vista
from pruebas.ver import cargar

IDIOMAS = ("es", "en", "ru")
CORPUS = {l: list(cargar(l)) for l in IDIOMAS}


def analizar(l, inicio, modo, **o):
    s, ts = next((s, ts) for s, ts in CORPUS[l] if s.startswith(inicio))
    return Constructor(ts, l, modo, o).construir()


def c_manda(raiz, a, b):
    """a manda-c a b: algún hermano de a domina (o es) b."""
    for n in raiz.recorrer():
        if any(h.uid == a for h in n.hijos):
            return any(x.uid == b for h in n.hijos if h.uid != a for x in h.recorrer())
    return False


class Principios(unittest.TestCase):
    def todas(self):
        for l in IDIOMAS:
            for (s, ts), modo in itertools.product(CORPUS[l], ("xbarra", "minimista")):
                for o in ({},) if modo == "minimista" else ({}, {"sd": False}, {"suj_interno": False}, {"sd": False, "suj_interno": False}):
                    with self.subTest(oracion=s, modo=modo, **o):
                        yield s, ts, modo, Constructor(ts, l, modo, o).construir()

    def test_orden_binariedad_y_mando_c(self):
        for s, ts, modo, r in self.todas():
            x = r["raiz"]
            self.assertTrue(r["orden_ok"], r["avisos"])
            for n in x.recorrer():
                self.assertLessEqual(len(n.hijos), 2, "ramificación no binaria")
                if n.bar == 0:
                    self.assertTrue(n.partes or n.nulo or n.hijos)
                if n.bar and not n.mudo:           # endocentricidad
                    if n.cat not in ("SC", "Det"):
                        self.assertTrue(any(h.cat == n.cat for h in n.hijos), f"{n.cat} sin núcleo")
            for m in r["movs"]:
                self.assertTrue(c_manda(x, m["a"], m["de"]), f"{m['texto']} ({m['tipo']}) no manda-c su huella")

    def test_indices_sin_choques(self):
        """Un sintagma con sustantivo no comparte índice con otro distinto."""
        for s, ts, modo, r in self.todas():
            por = {}
            for n in r["raiz"].recorrer():
                if n.idx and n.bar == 2 and not n.mudo and n.clave is not None and n.tokens():
                    por.setdefault(n.idx, set()).add(n.clave)
            for claves in por.values():
                self.assertEqual(len(claves), 1)

    def test_flechas_visibles(self):
        """En X-barra cada huella visible tiene su flecha."""
        for s, ts, modo, r in self.todas():
            if modo == "xbarra":
                huellas = set()
                def ver(d):
                    if d.get("huella"): huellas.add(d["id"])
                    for h in d["hijos"]: ver(h)
                ver(r["arbol"])
                self.assertEqual(huellas, {m["de"] for m in r["movs"]})


class Estructuras(unittest.TestCase):
    def tiene(self, l, ini, modo, *frag, **o):
        c = analizar(l, ini, modo, rasgos=False, compacto=True, **o)["corchetes"]
        for f in frag:
            self.assertRegex(c, f)

    def test_es(self):
        self.tiene("es", "¿Qué quieres", "minimista", r"^\[CP \[DP_(\w) \[D Qué\]\].*\[CP \[DP_\1 <Qué>\] \[C' \[C que\]")
        self.tiene("es", "Lo quiero", "xbarra", r"\[T_\w Lo quiero\].*\[V_\w t\] \[DP_\w t\]")
        self.tiene("es", "Hay dos", "minimista", r"pro_expl", r"\[v_\w <Hay>\]")
        self.tiene("es", "Llegaron", "xbarra", r"\[T_\w Llegaron\] \[VP \[V_\w t\] \[DP")
        self.tiene("es", "Quiero comprarlo", "minimista", r"\[DP_(\w) \[D pro\]\].*\[DP_\1 \[D PRO\]\]")
        self.tiene("es", "María prometió", "minimista", r"\[DP_(\w) \[D ∅\] \[NP \[N María\]\]\].*\[DP_\1 \[D PRO\]\]")

        self.tiene("es", "Los libros que me", "minimista", r"\[CP \[DP_(\w) \[D Op\]\].*\[D pro\].*\[DP_\1 <Op>\]")
        self.tiene("es", "Vimos a", "minimista", r"\[KP_(\w) .*vecinos.*\[DP_\1 \[D PRO\]\]")
        self.tiene("es", "Al salir", "xbarra", r"\[PP \[P A\] \[DP \[D el\] \[TP")
        # el relativo y el sujeto de la relativa no comparten índice con el antecedente
        c = analizar("es", "Los libros que me", "minimista", rasgos=False)["corchetes"]
        import re
        self.assertNotEqual(re.search(r"DP_(\w) \[D Los", c)[1], re.search(r"DP_(\w) \[D pro\]", c)[1])

    def test_en(self):
        self.tiene("en", "What do you", "xbarra", r"^\[CP \[DP_(\w) \[D What\]\] \[C' \[C_\w do\].*\[CP \[DP_\1 t\] \[C' \[C that\]")
        self.tiene("en", "John seems", "xbarra", r"\[DP_(\w) .*John.*seems.*\[TP \[DP_\1 t\] \[T' \[T to\].*\[SC \[DP_\1 t\]")
        self.tiene("en", "She wants", "minimista", r"wants\].*\[TP \[DP_\w \[D him\]\] \[T' \[T to\]")
        self.tiene("en", "He gave", "minimista", r"\[VP \[DP \[D ∅\] \[NP \[N Mary\]\]\] \[V' \[V_\w <gave>\] \[DP \[D a\]")
        self.tiene("en", "Is she", "minimista", r"^\[CP \[C_\w Is\] \[TP \[DP_\w \[D she\]\]")
        self.tiene("en", "John's", "xbarra", r"\[NP_\w \[Det .*'s", sd=False)

    def test_ru(self):
        self.tiene("ru", "Читал ли", "minimista", r"^\[CP \[C_\w Читал ли\]")
        self.tiene("ru", "Книгу", "minimista", r"\[TopP \[DP_(\w) .*Книгу.*<Книгу>")
        self.tiene("ru", "Мой брат", "xbarra", r"\[V ∅\] \[SC \[DP_\w t\] \[DP")

        self.tiene("ru", "На скольких", "minimista", r"^\[CP \[PP_\w \[P На\]")
        self.tiene("ru", "Если бы", "minimista", r"\[C Если\] \[ModP \[Mod бы\]")
        self.tiene("ru", "Летом", "minimista", r"pro_expl")

    def test_complemento_frente_a_adjunto(self):
        """La vista compacta conserva la diferencia entre [V' V XP] y [V' [V' V] XP]."""
        self.tiene("es", "Mi hermano", "xbarra", r"\[V' \[V' \[V_\w t\]\] \[PP")
        self.tiene("es", "Hay dos", "xbarra", r"\[VP \[V' \[V_\w t\] \[DP .*\]\] \[PP \[P en\]")

    def test_caso_y_concordancia(self):
        r = analizar("ru", "Мама", "minimista")
        self.assertEqual([(a["meta"], a["caso"]) for a in r["concuerda"]], [("раму", "AC"), ("Мама", "NOM")])
        self.assertFalse(r["avisos"])

    def test_error_de_concordancia(self):
        from sintaxis.parser_ud import Token
        ts = [Token(1, "Los", "el", "DET", {"Number": "Plur"}, 2, "det"), Token(2, "niños", "niño", "NOUN", {"Number": "Plur", "Gender": "Masc"}, 3, "nsubj"),
              Token(3, "come", "comer", "VERB", {"Number": "Sing", "Person": "3", "VerbForm": "Fin", "Tense": "Pres"}, 0, "root")]
        self.assertIn("No concuerdan en número", Constructor(ts, "es", "minimista").construir()["avisos"][0])

    def test_sin_falsos_avisos_en_ingles(self):
        for s, ts in CORPUS["en"]:
            self.assertEqual(Constructor(ts, "en", "minimista").construir()["avisos"], [], s)

    def test_latex(self):
        for l in IDIOMAS:
            for s, ts in CORPUS[l]:
                for p in Constructor(ts, l, "minimista").construir()["pasos"]:
                    t = p["latex"].replace("\\\\", "").replace(r"\{", "").replace(r"\}", "")
                    self.assertEqual(t.count("{"), t.count("}"))
                    self.assertEqual(p["latex"].count("["), p["latex"].count("]"))


if __name__ == "__main__":
    unittest.main()
