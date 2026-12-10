import os
import platform
import subprocess

def abrir_ruta_nativa(ruta: str):
    """Abre un archivo (PDF/Imagen) o carpeta en Finder (macOS) o Explorador (Windows)."""
    if not ruta or not os.path.exists(ruta):
        return
    sistema = platform.system()
    if sistema == "Darwin":
        subprocess.run(["open", ruta])
    elif sistema == "Windows":
        os.startfile(ruta) # type: ignore
    else:
        subprocess.run(["xdg-open", ruta])

def imprimir_archivo_nativo(ruta_pdf: str) -> tuple[bool, str]:
    """Despliega el diálogo de impresión en macOS o abre el PDF en Windows para imprimir."""
    if not ruta_pdf or not os.path.exists(ruta_pdf):
        return False, f"No se encontró el archivo local:\n{ruta_pdf}"
    
    sistema = platform.system()
    try:
        if sistema == "Darwin":
            subprocess.run(["open", "-a", "Preview", ruta_pdf], check=True)
            script = '''
            tell application "Preview" to activate
            delay 0.6
            tell application "System Events"
                keystroke "p" using command down
            end tell
            '''
            subprocess.run(["osascript", "-e", script], check=True)
            return True, "Cuadro de impresión abierto."
        elif sistema == "Windows":
            os.startfile(ruta_pdf) # type: ignore
            return True, "PDF abierto. Presiona Ctrl + P para elegir impresora."
        return False, "Sistema operativo no soportado."
    except Exception as e:
        return False, f"No se pudo abrir el diálogo de impresión: {e}"