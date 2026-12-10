import os
import sys
import json
import tkinter as tk
from tkinter import simpledialog, messagebox

# Detecta la raíz del proyecto (funciona en Python normal y compilado con PyInstaller)
if getattr(sys, 'frozen', False):
    PROJECT_ROOT = sys._MEIPASS # type: ignore
else:
    PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# --- RUTAS DE DATOS DEL USUARIO (Documents/vetsuite_rh) ---
HOME_DIR = os.path.expanduser("~")
DATA_DIR = os.path.join(HOME_DIR, "Documents", "vetsuite_rh")
CARPETA_EXPEDIENTES = os.path.join(DATA_DIR, "expedientes_locales")
DB_LOCAL_PATH = os.path.join(DATA_DIR, "database", "rh_local.db")
ARCHIVO_CREDENCIALES = os.path.join(DATA_DIR, "credenciales.json")

os.makedirs(CARPETA_EXPEDIENTES, exist_ok=True)
os.makedirs(os.path.dirname(DB_LOCAL_PATH), exist_ok=True)

def cargar_o_pedir_credenciales() -> tuple[str, str]:
    """Lee credenciales.json desde Documents/vetsuite_rh. Si no existe, las pide y guarda el JSON."""
    if os.path.exists(ARCHIVO_CREDENCIALES):
        try:
            with open(ARCHIVO_CREDENCIALES, "r", encoding="utf-8") as f:
                datos = json.load(f)
                url = datos.get("SUPABASE_URL", "").strip()
                key = datos.get("SUPABASE_KEY", "").strip()
                if url and key:
                    return url, key
        except Exception:
            pass

    # Si es la primera vez en esta PC, pedir datos mediante ventana gráfica
    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo(
        "Configuración Inicial - vetsuite_rh",
        f"No se encontró el archivo de conexión.\nSe creará automáticamente en:\n{ARCHIVO_CREDENCIALES}"
    )
    url = simpledialog.askstring("Conexión Supabase (1/2)", "Pega tu SUPABASE_URL:", parent=root)
    key = simpledialog.askstring("Conexión Supabase (2/2)", "Pega tu SUPABASE_KEY:", parent=root)
    root.destroy()

    if not url or not key:
        raise RuntimeError("Se requieren las credenciales de Supabase para iniciar vetsuite_rh.")

    datos_guardar = {
        "SUPABASE_URL": url.strip(),
        "SUPABASE_KEY": key.strip()
    }
    with open(ARCHIVO_CREDENCIALES, "w", encoding="utf-8") as f:
        json.dump(datos_guardar, f, indent=4)

    return datos_guardar["SUPABASE_URL"], datos_guardar["SUPABASE_KEY"]

# Cargar credenciales dinámicamente desde el JSON local
SUPABASE_URL, SUPABASE_KEY = cargar_o_pedir_credenciales()

# --- REGLAS DE NEGOCIO ---
TOPE_HORAS_SEMANALES = 9.0
TOPE_ACUMULADO_DEVOLUTIVO = 24.0

# --- MEMBRETE OFICIAL DE LA EMPRESA ---
EMPRESA_NOMBRE = "CLÍNICA VETERINARIA BAALAK"
EMPRESA_RAZON_SOCIAL = "Francisco Julián Gómez Cancino"
EMPRESA_DIRECCION = "Av. Central #33, Santa Ana, San Francisco de Campeche, Campeche, México"

ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
EMPRESA_LOGO_PATH = ""
if os.path.exists(ASSETS_DIR):
    for archivo in os.listdir(ASSETS_DIR):
        if archivo.lower().endswith((".png", ".jpg", ".jpeg")):
            EMPRESA_LOGO_PATH = os.path.join(ASSETS_DIR, archivo)
            break