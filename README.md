# Analizador sintáctico generativo

Analiza oraciones en **español, inglés y ruso** con dos teorías y muestra el árbol junto a su código LaTeX:

- **X-barra** (Rección y Ligamiento): SX → Espec X′, X′ → X Compl, adjunción, huellas, caso.
- **Programa Minimista**: numeración, Ensamble, Concuerda, Mueve, v*P y CP como fases, copias.


## Aplicación para Mac

Descarga `Analizador-sintactico.dmg` de la sección **Releases** de este repositorio, ábrelo y arrastra la aplicación a **Aplicaciones**. Incluye los tres idiomas y funciona sin conexión. Es solo para uso no comercial (ver [Licencia](#licencia)).
Requiere un Mac con Apple Silicon (M1 o posterior) y macOS 14 o posterior.

Si al abrirla en otro Mac sale un aviso de seguridad (no está certificada por Apple): Ajustes del Sistema → Privacidad y seguridad → «Abrir igualmente».

Para volver a crear el `.dmg` tras cambiar el código, con Python 3.13 de python.org y `pip install -r empaquetar/requirements.txt` (los modelos de Stanza se descargan al analizar por primera vez con `python -m sintaxis`):

```bash
empaquetar/crear_dmg.sh RUTA/AL/python CARPETA_TEMPORAL
```

## Usarlo

Doble clic en `iniciar.command`, o en la terminal:

```bash
.venv/bin/python -m sintaxis
```

La primera vez que se usa un idioma se descarga su modelo (unos 300 MB). Después funciona sin conexión y las oraciones no salen del ordenador.

También sin interfaz (`--formato corchetes | latex | pasos | json`):

```bash
.venv/bin/python -m sintaxis "¿Qué compró Juan ayer?" --teoria xbarra --formato latex > arbol.tex
```

El LaTeX usa el paquete `forest` y compila con XeLaTeX o pdfLaTeX.

## Cómo funciona

1. **Stanza** (redes neuronales de Stanford) da categorías, rasgos y dependencias universales.
2. `parser_ud.corregir` arregla errores sistemáticos; la interfaz enseña qué ha cambiado.
3. `constructor.py` construye el árbol de abajo arriba con operaciones explícitas. Cada una guarda un paso con su árbol y su LaTeX.
4. Al final se compara el orden de palabras del árbol con el de la oración. Si no coincide, se avisa: el árbol nunca se fuerza.

| Archivo | Contenido |
|---|---|
| `sintaxis/lexico.py` | Clases de verbos (inacusativos, de ascenso, MEC, de control). Ampliarlo es la forma más fácil de afinar. |
| `sintaxis/constructor.py` | Motor de las dos teorías |
| `sintaxis/arbol.py` | Árboles, corchetes y LaTeX |
| `sintaxis/servidor.py`, `web/` | Interfaz local |
| `pruebas/` | Pruebas automáticas |

## Decisiones teóricas

Donde la bibliografía no es unánime, se ha elegido una opción:

- Español: V asciende a T; sujeto posverbal in situ; «casa blanca» con ascenso de N a n (minimismo) o adjunto a la derecha (X-barra); «a» de objeto directo como K.
- Inglés: V se queda en v; `do`, modales y `to` en T; `have/be` ascienden a T.
- Ruso: V se queda en v salvo con sujeto posverbal; cópula nula en presente; caso morfológico no estructural como inherente.
- Las etiquetas SX/X′ se mantienen en minimismo por legibilidad, aunque la estructura es la de la frase escueta.
- Proyecciones como Asp, Mod, Perf, Prog, Pas y Pred se usan de forma descriptiva.

## Límites

- Cada oración recibe **un** análisis. En las ambiguas, corrige la tabla de dependencias y vuelve a analizar.
- Si el modelo estadístico se equivoca, el árbol también. Es más frecuente en oraciones largas, coloquiales o de «vía muerta».
- Sin cobertura específica: elipsis, huecos paralelos, ligamiento, islas y la mayoría de las diferencias de alcance.
- No es un juez de gramaticalidad: solo avisa de discordancias visibles entre sujeto y verbo.

## Pruebas

```bash
.venv/bin/python -m unittest pruebas.test_motor
```

168 oraciones en las dos teorías: orden de palabras, ramificación binaria, endocentricidad, mando-c entre antecedente y huella, y estructuras concretas. `python -m pruebas.compilar_latex DIR` compila todos los árboles.

## Proyectos relacionados

- [Stanza](https://github.com/stanfordnlp/stanza): el analizador de dependencias que se usa aquí.
- [mgsmt](https://github.com/indurks/mgsmt): gramáticas minimistas formales con el demostrador Z3; exacto, pero requiere un léxico escrito a mano.
- [dep2con](https://github.com/wenkokke/dep2con): conversión de dependencias a constituyentes por proyección de núcleos, la idea de partida.
- [Syntax Builder](https://github.com/Ziang-Wang58/Syntax-Builder): dibujo manual de árboles con comprobación de principios de RL.

De estos proyectos solo se usa Stanza como dependencia; no se ha copiado código.

## Licencia

- **Código de este proyecto:** [MIT](LICENSE).
- **Aplicación descargable: solo para uso no comercial.** Incluye modelos de idioma de [Stanza](https://stanfordnlp.github.io/stanza/) entrenados en parte con datos CC BY-NC-SA 4.0 (vectores de CoNLL 2017 y los corpus GUM y SynTagRus).

Los créditos de los modelos están en [empaquetar/licencias/MODELOS.txt](empaquetar/licencias/MODELOS.txt). El archivo «Licencias y créditos.txt», dentro del `.dmg`, reúne además las licencias de todas las bibliotecas incluidas.
