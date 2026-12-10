import threading
from core.supabase_sync import supabase

_cache_empleados = None

def obtener_empleados_rapido(forzar_recarga: bool = False) -> list:
    """Devuelve la lista de empleados desde memoria al instante; solo consulta Supabase si se pide."""
    global _cache_empleados
    if _cache_empleados is None or forzar_recarga:
        try:
            res = supabase.table("empleados").select("*").order("numero_empleado", desc=False).execute()
            _cache_empleados = res.data
        except Exception as e:
            print(f"Error al cargar empleados: {e}")
            return _cache_empleados or []
    return _cache_empleados

def ejecutar_en_hilo(tarea_fn, callback_ui=None):
    """Ejecuta una consulta a Supabase en segundo plano sin congelar la ventana."""
    def worker():
        resultado = tarea_fn()
        if callback_ui:
            callback_ui(resultado)
    threading.Thread(target=worker, daemon=True).start()