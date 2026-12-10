import os
import platform
import subprocess
import tempfile
from supabase import create_client, Client
import config
import re
import mimetypes
from PIL import Image

# Inicializar cliente de Supabase
supabase: Client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)

def lanzar_notificacion(titulo: str, mensaje: str):
    """Muestra una alerta nativa en macOS o Windows sin librerías externas."""
    try:
        sistema = platform.system()
        if sistema == "Darwin":  # macOS
            comando = f'display notification "{mensaje}" with title "{titulo}" sound name "Glass"'
            subprocess.run(["osascript", "-e", comando])
        elif sistema == "Windows":  # Windows (Notificación nativa vía PowerShell)
            ps_script = f'''
            Add-Type -AssemblyName System.Windows.Forms
            $notify = New-Object System.Windows.Forms.NotifyIcon
            $notify.Icon = [System.Drawing.SystemIcons]::Information
            $notify.Visible = $true
            $notify.ShowBalloonTip(5000, "{titulo}", "{mensaje}", [System.Windows.Forms.ToolTipIcon]::Info)
            '''
            subprocess.run(
                ["powershell", "-WindowStyle", "Hidden", "-Command", ps_script],
                creationflags=subprocess.CREATE_NO_WINDOW # type: ignore
            )
    except Exception as e:
        print(f"Aviso de notificación: {e}")

def optimizar_archivo_para_nube(ruta_original: str) -> str:
    """
    Si el archivo es una imagen (JPG/PNG), la redimensiona a máximo 1600px de ancho
    y la comprime en JPEG al 75% de calidad antes de subirla a Supabase.
    """
    ext = os.path.splitext(ruta_original)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        return ruta_original  # Si ya es PDF generado por código, pesa menos de 100 KB

    try:
        img = Image.open(ruta_original)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        # Redimensionar si es muy grande (mantiene proporción perfecta para lectura)
        ancho_max = 1600
        if img.width > ancho_max:
            ratio = ancho_max / float(img.width)
            nuevo_alto = int(float(img.height) * ratio)
            img = img.resize((ancho_max, nuevo_alto), Image.Resampling.LANCZOS)

        ruta_temp = os.path.join(tempfile.gettempdir(), f"opt_{os.path.basename(ruta_original)}.jpg")
        img.save(ruta_temp, "JPEG", quality=75, optimize=True)
        return ruta_temp
    except Exception:
        return ruta_original

def subir_pdf_expediente(ruta_local: str, numero_empleado: str) -> str:
    """Optimiza (comprime si es imagen) y sube el archivo al bucket 'expedientes'."""
    # 1. Comprime si es foto/imagen antes de subir
    ruta_subida = optimizar_archivo_para_nube(ruta_local)
    
    # 2. Conserva el nombre limpio para la nube (cambiando extensión a .jpg si se optimizó)
    nombre_base = os.path.splitext(os.path.basename(ruta_local))[0]
    ext_final = os.path.splitext(ruta_subida)[1].lower()
    nombre_nube = f"{nombre_base}{ext_final}"

    carpeta_segura = re.sub(r'[^a-zA-Z0-9_-]', '_', numero_empleado.strip())
    ruta_nube = f"{carpeta_segura}/{nombre_nube}"
    
    tipo_mime, _ = mimetypes.guess_type(ruta_subida)
    if not tipo_mime:
        tipo_mime = "application/octet-stream"
    
    with open(ruta_subida, "rb") as f:
        supabase.storage.from_("expedientes").upload(
            path=ruta_nube,
            file=f,
            file_options={"content-type": tipo_mime, "upsert": "true"}
        )

    # 3. Borra el archivo temporal comprimido si se creó uno distinto al original
    if ruta_subida != ruta_local and os.path.exists(ruta_subida):
        try:
            os.remove(ruta_subida)
        except Exception:
            pass
    
    return supabase.storage.from_("expedientes").get_public_url(ruta_nube)

def registrar_horas_devolutivas(empleado_id: str, nombre_empleado: str, fecha: str, tipo: str, horas: float, motivo: str):
    """Guarda el movimiento en Supabase y verifica si superó el tope de horas."""
    try:
        # 1. Insertar registro
        data = {
            "empleado_id": empleado_id,
            "fecha": fecha,
            "tipo": tipo,
            "horas": horas,
            "motivo": motivo
        }
        supabase.table("banco_horas").insert(data).execute()

        # 2. Calcular saldo actual del empleado
        respuesta = supabase.table("banco_horas").select("tipo, horas").eq("empleado_id", empleado_id).execute()
        saldo = sum(
            r["horas"] if r["tipo"] == "A_FAVOR" else -r["horas"]  # type: ignore
            for r in respuesta.data
        ) # type: ignore

        # 3. Verificar topes y notificar a RH
        if tipo == "A_FAVOR" and horas > config.TOPE_HORAS_SEMANALES:
            lanzar_notificacion(
                "⚠️ Tope Semanal Superado",
                f"{nombre_empleado} registró {horas} hrs (límite: {config.TOPE_HORAS_SEMANALES} hrs)."
            )
        elif saldo >= config.TOPE_ACUMULADO_DEVOLUTIVO:
            lanzar_notificacion(
                "⏰ Acumulación Alta de Horas",
                f"{nombre_empleado} tiene {saldo} hrs a favor. Se recomienda programar descanso."
            )
            
        return True, saldo
    except Exception as e:
        print(f"Error en sincronización de horas: {e}")
        return False, 0

def actualizar_movimiento_horas(mov_id: str, fecha: str, tipo: str, horas: float, motivo: str) -> bool:
    """Actualiza un movimiento existente en el banco de horas."""
    try:
        datos = {
            "fecha": fecha,
            "tipo": tipo,
            "horas": horas,
            "motivo": motivo
        }
        supabase.table("banco_horas").update(datos).eq("id", mov_id).execute()
        return True
    except Exception as e:
        print(f"Error al actualizar movimiento: {e}")
        return False

def eliminar_movimiento_horas(mov_id: str) -> bool:
    """Elimina un movimiento erróneo del banco de horas."""
    try:
        supabase.table("banco_horas").delete().eq("id", mov_id).execute()
        return True
    except Exception as e:
        print(f"Error al eliminar movimiento: {e}")
        return False