"""Aplicación de escritorio: el servidor local dentro de una ventana propia."""
import os
import pathlib
import subprocess
import sys
import threading

if getattr(sys, "frozen", False):
    modelos = pathlib.Path(sys._MEIPASS).parent / "Resources" / "modelos"
    if modelos.is_dir():
        os.environ["STANZA_RESOURCES_DIR"] = str(modelos)      # modelos incluidos: funciona sin conexión


def probar():
    """Autocomprobación sin ventana:  .../AnalizadorSintactico --probar"""
    from sintaxis.analisis import analizar_texto
    from sintaxis.servidor import WEB
    ok = (WEB / "index.html").is_file()
    for s in ("¿Qué compró Juan ayer?", "John seems to be tired.", "Читал ли ты эту книгу?"):
        r = analizar_texto(s)
        o = r["oraciones"][0]
        bien = all(o[m].get("orden_ok") for m in ("xbarra", "minimista"))
        ok &= bien
        print(r["idioma"], "bien" if bien else "MAL", o["minimista"].get("corchetes"), flush=True)
    return 0 if ok else 1


TEXTOS = {
    "global.quitConfirmation": "¿Quieres salir?", "global.ok": "Aceptar", "global.quit": "Salir", "global.cancel": "Cancelar",
    "global.saveFile": "Guardar archivo", "cocoa.menu.about": "Acerca de", "cocoa.menu.services": "Servicios",
    "cocoa.menu.view": "Visualización", "cocoa.menu.edit": "Edición", "cocoa.menu.hide": "Ocultar",
    "cocoa.menu.hideOthers": "Ocultar otros", "cocoa.menu.showAll": "Mostrar todo", "cocoa.menu.quit": "Salir de",
    "cocoa.menu.fullscreen": "Pantalla completa", "cocoa.menu.cut": "Cortar", "cocoa.menu.copy": "Copiar",
    "cocoa.menu.paste": "Pegar", "cocoa.menu.selectAll": "Seleccionar todo",
}


class Puente:
    """Lo que la página pide a macOS: guardar archivos y copiar texto."""
    _carpeta = None      # carpeta inicial del cuadro (la usan las pruebas)

    def guardar(self, nombre, texto):
        import AppKit
        import Foundation
        from PyObjCTools import AppHelper
        ruta, listo = [], threading.Event()

        def pedir():
            try:
                p = AppKit.NSSavePanel.savePanel()
                p.setTitle_("Guardar archivo")
                p.setNameFieldStringValue_(nombre)
                p.setAllowedFileTypes_([nombre.rsplit(".", 1)[1]])      # macOS pone siempre la extensión
                p.setExtensionHidden_(False)
                if self._carpeta:
                    p.setDirectoryURL_(Foundation.NSURL.fileURLWithPath_(self._carpeta))
                if p.runModal() == AppKit.NSModalResponseOK:
                    ruta.append(str(p.URL().path()))
            finally:
                listo.set()

        AppHelper.callAfter(pedir)
        listo.wait()
        if ruta:
            pathlib.Path(ruta[0]).write_text(texto, encoding="utf-8")
        return bool(ruta)

    def copiar(self, texto):
        subprocess.run(["/usr/bin/pbcopy"], input=texto.encode(), check=True, env={**os.environ, "LANG": "es_ES.UTF-8"})
        return True


def main():
    from http.server import ThreadingHTTPServer
    import webview
    from sintaxis.servidor import Manejador
    s = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)      # puerto libre cualquiera
    threading.Thread(target=s.serve_forever, daemon=True).start()
    webview.create_window("Analizador sintáctico", f"http://localhost:{s.server_port}", js_api=Puente(),
                          width=1320, height=880, min_size=(700, 560), text_select=True)
    webview.start(localization=TEXTOS)


if __name__ == "__main__":
    sys.exit(probar() if "--probar" in sys.argv else main())
