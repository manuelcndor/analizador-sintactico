"""Reúne las licencias de todo lo que lleva la aplicación:  python licencias.py PYZ.toc SALIDA.txt

Falla si alguna biblioteca incluida es GPL/AGPL o si no se encuentra el texto de su licencia.
"""
import ast, pathlib, re, sys
from importlib import metadata

AQUI = pathlib.Path(__file__).parent / "licencias"
toc, salida = map(pathlib.Path, sys.argv[1:3])
mods = {m.split(".")[0] for m in re.findall(r"\('([\w.]+)',\s*'[^']*',\s*'PYMODULE", toc.read_text())}
assert "stanza" in mods and "torch" in mods, "no se pudo leer la lista de módulos"
dists = metadata.packages_distributions()
nombres = sorted({d for m in mods if m != "udtools" for d in dists.get(m, [])}, key=str.lower)
prohibidas = [n for n in nombres if n.lower() in ("udtools", "udapi")]
apache = (AQUI / "Apache-2.0.txt").read_text()
partes, indice, faltan = [], [], []
for n in nombres:
    m = metadata.metadata(n)
    lic = m.get("License-Expression") or ""
    if not lic:
        lic = ", ".join(c.split("::")[-1].strip() for c in m.get_all("Classifier") or [] if c.startswith("License ::"))
    lic = lic or (m.get("License") or "").strip().split("\n")[0][:80]
    textos = [f for f in metadata.files(n) or [] if re.match(r"(licen[cs]e|copying|notice|authors)", f.name, re.I) and f.suffix not in (".py", ".pyc")]
    cuerpo = "\n\n".join(f"[{f.name}]\n" + f.locate().read_text("utf-8", "replace") for f in textos if f.locate().is_file())
    if not cuerpo and len(m.get("License") or "") > 300:
        cuerpo = m["License"]
    if not cuerpo and "apache" in lic.lower():
        cuerpo = apache
    if re.search(r"\bA?GPL|GNU (Affero )?General Public", lic):
        prohibidas.append(n)
    if not cuerpo:
        extra = AQUI / f"{n.lower()}.txt"
        cuerpo = extra.read_text() if extra.exists() else ""
        if not cuerpo:
            faltan.append(f"{n} {m['Version']} ({lic})")
    web = m.get("Home-page") or next((u.split(",", 1)[1].strip() for u in m.get_all("Project-URL") or []), f"https://pypi.org/project/{n}")
    indice.append(f"  {n} {m['Version']}: {lic}")
    partes.append(f"{'=' * 100}\n{n} {m['Version']}\nLicencia: {lic}\n{web}\n{'=' * 100}\n{cuerpo.strip()}\n")
if prohibidas or faltan:
    sys.exit(f"GPL dentro de la aplicación: {prohibidas}\nSin texto de licencia: {faltan}")
py = (pathlib.Path(sys.base_prefix) / f"lib/python{sys.version_info[0]}.{sys.version_info[1]}/LICENSE.txt").read_text()
otras = f"""{'=' * 100}
Python {sys.version.split()[0]} (incluye OpenSSL, licencia Apache 2.0, y ncurses, licencia X11)\nhttps://www.python.org\n{'=' * 100}\n{py}
{'=' * 100}
PyInstaller: el cargador de la aplicación es GPLv2 con una excepción que permite distribuirlo con cualquier licencia.
https://pyinstaller.org/en/stable/license.html
"""
def anexo(titulo, f): return f"{'=' * 100}\n{titulo}\n{'=' * 100}\n{(AQUI / f).read_text().strip()}\n"
salida.write_text("\n\n".join([
    (AQUI / "MODELOS.txt").read_text().strip(),
    "BIBLIOTECAS INCLUIDAS\n=====================\n" + "\n".join(indice) + "\n  Python, OpenSSL, ncurses",
    "ANALIZADOR SINTÁCTICO\n=====================\n" + (AQUI.parent.parent / "LICENSE").read_text().strip(),
    *partes, otras,
    anexo("Apache License 2.0 (Stanza y sus modelos, OpenSSL)", "Apache-2.0.txt"),
    anexo("LGPL-LR (diccionario de FreeLing)", "LGPL-LR.txt"),
    anexo("Creative Commons BY-NC-SA 4.0", "CC-BY-NC-SA-4.0.txt")]), encoding="utf-8")
print(f"Licencias: {len(nombres)} bibliotecas, {salida.stat().st_size // 1024} KB")
