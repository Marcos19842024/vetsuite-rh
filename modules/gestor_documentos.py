import os
import re
import shutil
import tempfile
import unicodedata
from datetime import datetime
from fpdf import FPDF
from core.supabase_sync import supabase, subir_pdf_expediente, lanzar_notificacion
from modules.expedientes import crear_carpeta_local, obtener_empleados
import config

def limpiar_nombre_archivo(texto: str) -> str:
    texto_sin_acentos = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-zA-Z0-9_-]', '_', texto_sin_acentos)

def texto_pdf(texto: str) -> str:
    return str(texto).encode("latin-1", "replace").decode("latin-1")

class PDFMembretadoRH(FPDF):
    def header(self):
        if config.EMPRESA_LOGO_PATH and os.path.exists(config.EMPRESA_LOGO_PATH):
            try:
                self.image(config.EMPRESA_LOGO_PATH, x=15, y=10, w=24)
            except Exception as e:
                print(f"No se pudo cargar el logo: {e}")

        self.set_xy(42, 11)
        self.set_font("Arial", "B", 13)
        self.set_text_color(30, 41, 59)
        self.cell(0, 6, texto_pdf(config.EMPRESA_NOMBRE), 0, 1, "L") # type: ignore

        self.set_x(42)
        self.set_font("Arial", "", 8.5)
        self.set_text_color(100, 116, 139)
        self.cell(0, 4.5, texto_pdf(f"{config.EMPRESA_RAZON_SOCIAL}  |  Departamento de Recursos Humanos"), 0, 1, "L") # type: ignore

        self.set_x(42)
        self.cell(0, 4.5, texto_pdf(config.EMPRESA_DIRECCION), 0, 1, "L") # type: ignore

        self.ln(5)
        y_linea = max(self.get_y(), 36)
        self.set_draw_color(37, 99, 235)
        self.set_line_width(0.6)
        self.line(15, y_linea, 195, y_linea)
        self.set_y(y_linea + 6)

    def footer(self):
        self.set_y(-18)
        self.set_draw_color(203, 213, 225)
        self.set_line_width(0.3)
        self.line(15, self.get_y(), 195, self.get_y())
        self.set_font("Arial", "I", 7.5)
        self.set_text_color(100, 116, 139)
        fecha_imp = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.cell(0, 5, texto_pdf(f"Documento Oficial Confidencial - {config.EMPRESA_NOMBRE} | Emitido: {fecha_imp}"), 0, 1, "C") # type: ignore
        self.cell(0, 4, f"Pagina {self.page_no()}", 0, 0, "C") # type: ignore

CARPETA_COMUNICADOS = os.path.join(config.DATA_DIR, "comunicados_generales")
os.makedirs(CARPETA_COMUNICADOS, exist_ok=True)

def generar_borrador_para_firma(
    empleado: dict | None, tipo_documento: str, titulo_formato: str, cuerpo_texto: str
) -> tuple[bool, str]:
    try:
        es_comunicado = (tipo_documento == "Comunicado General")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nombre_archivo = f"BORRADOR_{limpiar_nombre_archivo(tipo_documento)}_{timestamp}.pdf"
        ruta_temporal = os.path.join(tempfile.gettempdir(), nombre_archivo)

        pdf = PDFMembretadoRH(orientation="P", unit="mm", format="Letter")
        pdf.set_margins(left=18, top=15, right=18)
        pdf.set_auto_page_break(auto=True, margin=22)
        pdf.add_page()

        pdf.set_font("Arial", "B", 12)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 8, texto_pdf(titulo_formato.upper()), 0, 1, "C") # type: ignore
        pdf.ln(2)

        fecha_actual = datetime.now().strftime("%d/%m/%Y")

        if es_comunicado:
            pdf.set_font("Arial", "B", 9.5)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(0, 6, texto_pdf(f"San Francisco de Campeche, Campeche a {fecha_actual}"), 0, 1, "R") # type: ignore
            pdf.cell(0, 6, texto_pdf("DIRIGIDO A: TODO EL PERSONAL COLABORADOR"), 0, 1, "L") # type: ignore
            pdf.ln(4)
        else:
            pdf.set_fill_color(248, 250, 252)
            pdf.set_draw_color(203, 213, 225)
            pdf.set_font("Arial", "", 9.5)
            pdf.cell(115, 6.5, texto_pdf(f" Colaborador: {empleado['nombre_completo']}"), 1, 0, "L", fill=True) # type: ignore
            pdf.cell(64, 6.5, texto_pdf(f" Fecha: {fecha_actual}"), 1, 1, "L", fill=True) # type: ignore
            pdf.cell(115, 6.5, texto_pdf(f" Puesto: {empleado['puesto']}  |  Area: {empleado['area']}"), 1, 0, "L", fill=True) # type: ignore
            pdf.cell(64, 6.5, texto_pdf(f" ID Empleado: {empleado['numero_empleado']}"), 1, 1, "L", fill=True) # type: ignore
            pdf.ln(6)

        pdf.set_font("Arial", "", 10)
        pdf.set_text_color(30, 41, 59)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w=pdf.epw, h=5.5, txt=texto_pdf(cuerpo_texto), align="J") # type: ignore
        pdf.ln(12)

        if es_comunicado:
            pdf.set_font("Arial", "B", 9)
            pdf.cell(0, 5, "_________________________________________", 0, 1, "C") # type: ignore
            pdf.cell(0, 4.5, "Departamento de Recursos Humanos / Administracion", 0, 1, "C") # type: ignore
            pdf.ln(8)

            activos = [e for e in obtener_empleados() if e.get("estatus", "ACTIVO") == "ACTIVO"]
            if pdf.get_y() > 210:
                pdf.add_page()

            pdf.set_font("Arial", "B", 10)
            pdf.set_text_color(15, 23, 42)
            pdf.cell(0, 7, texto_pdf("LISTA DE COLABORADORES ENTERADOS (FIRMA DE CONFORMIDAD)"), 0, 1, "L") # type: ignore
            pdf.ln(1)

            pdf.set_fill_color(30, 41, 59)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Arial", "B", 8.5)
            pdf.cell(22, 7, "ID", 1, 0, "C", fill=True) # type: ignore
            pdf.cell(72, 7, "Nombre Completo", 1, 0, "L", fill=True) # type: ignore
            pdf.cell(35, 7, "Area", 1, 0, "C", fill=True) # type: ignore
            pdf.cell(50, 7, "Firma de Enterado", 1, 1, "C", fill=True) # type: ignore

            pdf.set_text_color(30, 41, 59)
            pdf.set_font("Arial", "", 8.5)
            for idx, emp_item in enumerate(activos):
                fill = (idx % 2 == 1)
                pdf.set_fill_color(248, 250, 252)
                pdf.cell(22, 8.5, texto_pdf(emp_item["numero_empleado"]), 1, 0, "C", fill=fill) # type: ignore
                pdf.cell(72, 8.5, texto_pdf(f" {emp_item['nombre_completo']}"), 1, 0, "L", fill=fill) # type: ignore
                pdf.cell(35, 8.5, texto_pdf(emp_item["area"]), 1, 0, "C", fill=fill) # type: ignore
                pdf.cell(50, 8.5, "", 1, 1, "C", fill=fill) # type: ignore
        else:
            if pdf.get_y() > 225:
                pdf.add_page()
            pdf.ln(6)
            pdf.set_font("Arial", "B", 9)
            pdf.cell(89, 5, "___________________________________", 0, 0, "C") # type: ignore
            pdf.cell(90, 5, "___________________________________", 0, 1, "C") # type: ignore
            pdf.cell(89, 4.5, texto_pdf(empleado["nombre_completo"]), 0, 0, "C") # type: ignore
            pdf.cell(90, 4.5, "Departamento de Recursos Humanos", 0, 1, "C") # type: ignore
            pdf.set_font("Arial", "", 8)
            pdf.cell(89, 4, "Firma de Enterado del Colaborador", 0, 0, "C") # type: ignore
            pdf.cell(90, 4, "Representante Patronal / Administracion", 0, 1, "C") # type: ignore

            if "Acta" in tipo_documento:
                pdf.ln(14)
                pdf.set_font("Arial", "B", 9)
                pdf.cell(89, 5, "___________________________________", 0, 0, "C") # type: ignore
                pdf.cell(90, 5, "___________________________________", 0, 1, "C") # type: ignore
                pdf.cell(89, 4.5, "Testigo de Asistencia 1", 0, 0, "C") # type: ignore
                pdf.cell(90, 4.5, "Testigo de Asistencia 2", 0, 1, "C") # type: ignore

        pdf.output(ruta_temporal)

        # Si es Comunicado General, empleado_id se guarda como None (NULL en Supabase)
        supabase.table("historial_documentos").insert({
            "empleado_id": None if es_comunicado else empleado["id"], # type: ignore
            "tipo_documento": tipo_documento,
            "motivo_resumen": cuerpo_texto[:120] + ("..." if len(cuerpo_texto) > 120 else ""),
            "ruta_local": None,
            "url_supabase_storage": None
        }).execute()

        return True, ruta_temporal
    except Exception as e:
        return False, f"Error al generar formato: {e}"

def archivar_documento_firmado(doc_id: str, empleado: dict | None, tipo_documento: str, ruta_escaneada: str) -> tuple[bool, str]:
    try:
        ext = os.path.splitext(ruta_escaneada)[1].lower()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nombre_final = f"{limpiar_nombre_archivo(tipo_documento)}_FIRMADO_{timestamp}{ext}"

        if empleado is None or tipo_documento == "Comunicado General":
            # Guardar en carpeta independiente de Comunicados Generales
            ruta_destino = os.path.join(CARPETA_COMUNICADOS, nombre_final)
            shutil.copy2(ruta_escaneada, ruta_destino)
            url_nube = subir_pdf_expediente(ruta_destino, "comunicados_generales")
        else:
            # Guardar en el expediente individual del colaborador
            carpeta_emp = crear_carpeta_local(empleado["numero_empleado"], empleado["nombre_completo"])
            ruta_destino = os.path.join(carpeta_emp, nombre_final)
            shutil.copy2(ruta_escaneada, ruta_destino)
            url_nube = subir_pdf_expediente(ruta_destino, empleado["numero_empleado"])

        supabase.table("historial_documentos").update({
            "ruta_local": ruta_destino,
            "url_supabase_storage": url_nube
        }).eq("id", doc_id).execute()

        lanzar_notificacion("Documento Archivado", f"{tipo_documento} firmado y sincronizado con Supabase.")
        return True, "Documento firmado archivado y sincronizado con vetsuite-web."
    except Exception as e:
        return False, f"Error al archivar documento firmado: {e}"

def limpiar_borradores_temporales():
    carpeta_temp = tempfile.gettempdir()
    try:
        for archivo in os.listdir(carpeta_temp):
            if archivo.startswith("BORRADOR_") and archivo.endswith(".pdf"):
                os.remove(os.path.join(carpeta_temp, archivo))
    except Exception:
        pass