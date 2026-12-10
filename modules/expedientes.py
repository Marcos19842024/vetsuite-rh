import os
import re
from core.supabase_sync import supabase
import config

def obtener_empleados() -> list:
    """Obtiene la lista de empleados ordenados de forma ascendente por su ID."""
    try:
        res = supabase.table("empleados").select("*").order("numero_empleado", desc=False).execute()
        return res.data
    except Exception as e:
        print(f"Error al obtener empleados: {e}")
        return []

def generar_ruta_carpeta(numero_empleado: str, nombre_completo: str) -> str:
    """Calcula la ruta exacta de la carpeta del expediente según ID y nombre."""
    nombre_limpio = re.sub(r'[^a-zA-Z0-9_]', '_', nombre_completo.strip())
    nombre_carpeta = f"{numero_empleado.strip().upper()}_{nombre_limpio}"
    return os.path.join(config.CARPETA_EXPEDIENTES, nombre_carpeta)

def crear_carpeta_local(numero_empleado: str, nombre_completo: str) -> str:
    """Asegura que exista la carpeta del expediente."""
    ruta = generar_ruta_carpeta(numero_empleado, nombre_completo)
    os.makedirs(ruta, exist_ok=True)
    return ruta

def verificar_duplicado(numero: str, nombre: str, excluir_id: str | None = None) -> tuple[bool, str]:
    """
    Verifica si ya existe un empleado con el mismo ID o el mismo Nombre Completo.
    Si excluir_id se proporciona (modo edición), ignora al propio registro.
    """
    num_norm = numero.strip().upper()
    nom_norm = " ".join(nombre.strip().lower().split())  # Normaliza espacios y minúsculas

    empleados = obtener_empleados()
    for emp in empleados:
        if excluir_id and emp["id"] == excluir_id:
            continue

        if emp["numero_empleado"].strip().upper() == num_norm:
            return True, f"Ya existe un colaborador registrado con el ID '{num_norm}' ({emp['nombre_completo']})."

        nom_existente = " ".join(emp["nombre_completo"].strip().lower().split())
        if nom_existente == nom_norm:
            return True, f"Ya existe un colaborador registrado con el nombre '{emp['nombre_completo']}' (ID: {emp['numero_empleado']})."

    return False, ""

def registrar_empleado(numero: str, nombre: str, puesto: str, area: str, fecha_ingreso: str) -> tuple[bool, str]:
    existe, mensaje_error = verificar_duplicado(numero, nombre)
    if existe:
        return False, mensaje_error

    try:
        datos = {
            "numero_empleado": numero.strip().upper(),
            "nombre_completo": nombre.strip(),
            "puesto": puesto.strip(),
            "area": area.strip(),
            "fecha_ingreso": fecha_ingreso.strip(),
            "estatus": "ACTIVO"
        }
        supabase.table("empleados").insert(datos).execute()
        crear_carpeta_local(datos["numero_empleado"], datos["nombre_completo"])
        return True, "Empleado registrado y carpeta de expediente creada."
    except Exception as e:
        return False, f"Error al registrar (verifica que el ID no esté duplicado): {e}"

def actualizar_empleado(
    emp_id: str, numero: str, nombre: str, puesto: str, area: str, fecha_ingreso: str,
    numero_anterior: str = "", nombre_anterior: str = ""
) -> tuple[bool, str]:
    """Actualiza en Supabase y renombra la carpeta local existente sin perder documentos."""
    existe, mensaje_error = verificar_duplicado(numero, nombre, excluir_id=emp_id)
    if existe:
        return False, mensaje_error

    try:
        num_nuevo = numero.strip().upper()
        nom_nuevo = nombre.strip()
        datos = {
            "numero_empleado": num_nuevo,
            "nombre_completo": nom_nuevo,
            "puesto": puesto.strip(),
            "area": area.strip(),
            "fecha_ingreso": fecha_ingreso.strip()
        }
        supabase.table("empleados").update(datos).eq("id", emp_id).execute()

        # Gestionar carpeta local sin duplicar ni borrar archivos
        ruta_nueva = generar_ruta_carpeta(num_nuevo, nom_nuevo)
        ruta_vieja = generar_ruta_carpeta(numero_anterior, nombre_anterior) if (numero_anterior and nombre_anterior) else ""

        if ruta_vieja and ruta_vieja != ruta_nueva and os.path.exists(ruta_vieja):
            # Si la carpeta vieja existe y cambió el nombre o ID, la renombramos conservando todo
            if not os.path.exists(ruta_nueva):
                os.rename(ruta_vieja, ruta_nueva)
            else:
                # Si por alguna razón ya existía la nueva, movemos los archivos adentro
                for archivo in os.listdir(ruta_vieja):
                    origen = os.path.join(ruta_vieja, archivo)
                    destino = os.path.join(ruta_nueva, archivo)
                    if not os.path.exists(destino):
                        os.rename(origen, destino)
                if not os.listdir(ruta_vieja):
                    os.rmdir(ruta_vieja)
        else:
            os.makedirs(ruta_nueva, exist_ok=True)

        return True, "Datos actualizados y expediente conservado."
    except Exception as e:
        return False, f"Error al actualizar: {e}"

def cambiar_estatus_empleado(emp_id: str, nuevo_estatus: str) -> bool:
    try:
        supabase.table("empleados").update({"estatus": nuevo_estatus}).eq("id", emp_id).execute()
        return True
    except Exception as e:
        print(f"Error al cambiar estatus: {e}")
        return False