import os
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont
from fpdf import FPDF
from core.supabase_sync import supabase, lanzar_notificacion
from core.sistema_os import abrir_ruta_nativa, imprimir_archivo_nativo
import config

CARPETA_ROLES = os.path.join(config.DATA_DIR, "roles_exportados")
os.makedirs(CARPETA_ROLES, exist_ok=True)

FESTIVOS_OFICIALES = [
    ("01-01", "Año Nuevo (Descanso Obligatorio LFT)"),
    ("02-05", "Día de la Constitución (1er Lunes de Febrero)"),
    ("03-21", "Natalicio de Benito Juárez (3er Lunes de Marzo)"),
    ("05-01", "Día del Trabajo (Descanso Obligatorio LFT)"),
    ("09-16", "Día de la Independencia (Descanso Obligatorio LFT)"),
    ("11-20", "Revolución Mexicana (3er Lunes de Noviembre)"),
    ("12-12", "Día de la Virgen de Guadalupe (Fecha operativa clave)"),
    ("12-25", "Navidad (Descanso Obligatorio LFT)"),
]

AREAS_TRABAJO = [
    "Clínica",
    "Estética",
    "Pensión",
    "Recepción",
    "Transporte",
    "Guardia"
]

AREAS_AUSENCIAS = [
    "Vacaciones",
    "Descanso"
]

AREAS_COBERTURA = AREAS_TRABAJO + AREAS_AUSENCIAS

def verificar_proximos_festivos(dias_anticipacion: int = 10):
    hoy = date.today()
    for mes_dia, nombre in FESTIVOS_OFICIALES:
        mes, dia = map(int, mes_dia.split("-"))
        fecha_festivo = date(hoy.year, mes, dia)
        if fecha_festivo < hoy:
            fecha_festivo = date(hoy.year + 1, mes, dia)
        dias_restantes = (fecha_festivo - hoy).days
        if 0 <= dias_restantes <= dias_anticipacion:
            cuando = "HOY" if dias_restantes == 0 else f"en {dias_restantes} días ({fecha_festivo.strftime('%d/%m')})"
            lanzar_notificacion("📅 Recordatorio de Día Festivo", f"{nombre} es {cuando}.")

def obtener_roles_semana(fecha_inicio: str, fecha_fin: str) -> list:
    try:
        res = (
            supabase.table("roles_y_festivos")
            .select("*, empleados(id, numero_empleado, nombre_completo, puesto)")
            .gte("fecha", fecha_inicio)
            .lte("fecha", fecha_fin)
            .order("turno", desc=False)
            .execute()
        )
        return res.data
    except Exception as e:
        print(f"Error al cargar roles semanales: {e}")
        return []

def guardar_asignacion_rol(empleado_id: str, fecha: str, puesto_area: str, horario: str, es_festivo: bool, rol_id: str | None = None) -> tuple[bool, str]:
    try:
        turno_formateado = f"{puesto_area.strip()} | {horario.strip()}"
        datos = {
            "empleado_id": empleado_id,
            "fecha": fecha.strip(),
            "turno": turno_formateado,
            "es_festivo": es_festivo
        }
        if rol_id:
            supabase.table("roles_y_festivos").update(datos).eq("id", rol_id).execute()
        else:
            supabase.table("roles_y_festivos").insert(datos).execute()
        return True, "Rol guardado y sincronizado."
    except Exception as e:
        return False, f"Error al guardar rol: {e}"

def eliminar_rol(rol_id: str) -> bool:
    try:
        supabase.table("roles_y_festivos").delete().eq("id", rol_id).execute()
        return True
    except Exception:
        return False

def _agrupar_roles_matriz(lunes: date, roles_semana: list) -> dict:
    mapa = {}
    for r in roles_semana:
        partes = r["turno"].split("|", 1)
        area = partes[0].strip()
        horario = partes[1].strip() if len(partes) > 1 else ""
        if area not in AREAS_COBERTURA:
            area = "Vacaciones" if "Vacaciones" in r["turno"] else "Clínica"
        emp = r.get("empleados") or {}
        nombre = emp.get("nombre_completo", "Colaborador").split()[0]
        fest = "🎉 " if r.get("es_festivo") else ""
        etiqueta = f"{fest}{nombre} ({horario})" if horario and area not in AREAS_AUSENCIAS else f"{fest}{nombre}"
        mapa.setdefault((area, r["fecha"]), []).append(etiqueta)
    return mapa

def exportar_rol_imagen(lunes: date, roles_semana: list) -> str:
    """Genera una imagen PNG limpia en alta resolución lista para enviar por WhatsApp."""
    domingo = lunes + timedelta(days=6)
    mapa = _agrupar_roles_matriz(lunes, roles_semana)
    dias_nom = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

    ancho_area = 150
    ancho_dia = 165
    ancho_total = ancho_area + (ancho_dia * 7) + 40
    alto_header = 85
    alto_fila = 68
    alto_separador = 45
    alto_total = alto_header + (len(AREAS_TRABAJO) * alto_fila) + alto_separador + (len(AREAS_AUSENCIAS) * alto_fila) + 30

    img = Image.new("RGB", (ancho_total, alto_total), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    try:
        f_titulo = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
        f_sub = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 13)
        f_celda = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 12)
    except Exception:
        f_titulo = f_sub = f_celda = ImageFont.load_default()

    # Título superior
    draw.rectangle([20, 15, ancho_total - 20, 52], fill="#1E293B")
    draw.text((35, 23), f"ROL DE TRABAJO SEMANAL  •  {lunes.strftime('%d/%m/%Y')} al {domingo.strftime('%d/%m/%Y')}", fill="#FFFFFF", font=f_titulo)

    # Encabezados de días
    y = 55
    draw.rectangle([20, y, 20 + ancho_area, y + 32], fill="#334155", outline="#CBD5E1")
    draw.text((30, y + 8), "ÁREA / PUESTO", fill="#FFFFFF", font=f_sub)
    for i in range(7):
        x0 = 20 + ancho_area + (i * ancho_dia)
        dia_f = lunes + timedelta(days=i)
        draw.rectangle([x0, y, x0 + ancho_dia, y + 32], fill="#334155", outline="#CBD5E1")
        draw.text((x0 + 12, y + 8), f"{dias_nom[i]} {dia_f.strftime('%d/%m')}", fill="#FFFFFF", font=f_sub)

    y += 32

    def dibujar_filas(lista_areas: list, color_area_bg: str):
        nonlocal y
        for idx, area in enumerate(lista_areas):
            bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
            draw.rectangle([20, y, 20 + ancho_area, y + alto_fila], fill=color_area_bg, outline="#CBD5E1")
            draw.text((30, y + 24), area, fill="#0F172A", font=f_sub)
            for d_i in range(7):
                x0 = 20 + ancho_area + (d_i * ancho_dia)
                f_str = (lunes + timedelta(days=d_i)).isoformat()
                items = mapa.get((area, f_str), [])
                draw.rectangle([x0, y, x0 + ancho_dia, y + alto_fila], fill=bg, outline="#CBD5E1")
                texto_celda = "\n".join(items) if items else "—"
                draw.multiline_text((x0 + 8, y + 10), texto_celda, fill="#1E293B" if items else "#94A3B8", font=f_celda, spacing=4)
            y += alto_fila

    dibujar_filas(AREAS_TRABAJO, "#EFF6FF")

    # Separador Ausencias / Descansos
    y += 8
    draw.rectangle([20, y, ancho_total - 20, y + 30], fill="#475569")
    draw.text((35, y + 7), "VACACIONES Y DESCANSOS PROGRAMADOS", fill="#FFFFFF", font=f_sub)
    y += 30

    dibujar_filas(AREAS_AUSENCIAS, "#F3E8FF")

    nombre_img = f"Rol_Semanal_{lunes.isoformat()}_al_{domingo.isoformat()}.jpg"
    ruta_img = os.path.join(CARPETA_ROLES, nombre_img)
    img.save(ruta_img, "JPEG", quality=90, optimize=True)
    return ruta_img

def imprimir_rol_pdf(lunes: date, roles_semana: list) -> tuple[bool, str]:
    """Genera un PDF apaisado con el rol semanal y abre el cuadro de impresión."""
    domingo = lunes + timedelta(days=6)
    mapa = _agrupar_roles_matriz(lunes, roles_semana)
    dias_nom = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]

    pdf = FPDF(orientation="L", unit="mm", format="Letter")
    pdf.add_page()
    pdf.set_font("Arial", "B", 13)
    pdf.cell(0, 8, f"ROL DE TRABAJO ({lunes.strftime('%d/%m/%Y')} al {domingo.strftime('%d/%m/%Y')})", 0, 1, "C") # type: ignore
    pdf.ln(3)

    w_area, w_dia = 34, 32
    pdf.set_font("Arial", "B", 9)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(w_area, 8, "Area / Puesto", 1, 0, "C", fill=True) # type: ignore
    for i in range(7):
        df = lunes + timedelta(days=i)
        pdf.cell(w_dia, 8, f"{dias_nom[i]} {df.strftime('%d/%m')}", 1, 0, "C", fill=True) # type: ignore
    pdf.ln()

    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Arial", "", 8)

    for bloque in [AREAS_TRABAJO, AREAS_AUSENCIAS]:
        if bloque == AREAS_AUSENCIAS:
            pdf.ln(4)
            pdf.set_font("Arial", "B", 9)
            pdf.cell(0, 7, "VACACIONES Y DESCANSOS", 0, 1, "L") # type: ignore
            pdf.set_font("Arial", "", 8)
        for area in bloque:
            y_ini = pdf.get_y()
            pdf.set_font("Arial", "B", 8)
            pdf.cell(w_area, 16, area.encode("latin-1", "replace").decode("latin-1"), 1, 0, "L") # type: ignore
            pdf.set_font("Arial", "", 7.5)
            for d_i in range(7):
                f_str = (lunes + timedelta(days=d_i)).isoformat()
                items = mapa.get((area, f_str), [])
                txt = " / ".join(items).replace("🎉 ", "[F] ") if items else "-"
                txt = txt.encode("latin-1", "replace").decode("latin-1")
                x_act = pdf.get_x()
                pdf.multi_cell(w_dia, 5, txt, border=0, align="L")
                pdf.rect(x_act, y_ini, w_dia, 16)
                pdf.set_xy(x_act + w_dia, y_ini)
            pdf.ln(16)

    ruta_pdf = os.path.join(CARPETA_ROLES, f"Rol_Semanal_{lunes.isoformat()}.pdf")
    pdf.output(ruta_pdf)
    return imprimir_archivo_nativo(ruta_pdf)