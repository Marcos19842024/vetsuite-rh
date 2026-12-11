import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime, date, timedelta
from modules.expedientes import obtener_empleados
from core.supabase_sync import (
    supabase, registrar_horas_devolutivas, 
    actualizar_movimiento_horas, eliminar_movimiento_horas
)
from ui.calendario_picker import SelectorFecha
from ui.estilos import boton_outline
import os
from PIL import Image, ImageDraw, ImageFont
from core.sistema_os import abrir_ruta_nativa
import config


DIAS_SEMANA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

def decimal_a_hm(horas_dec: float) -> tuple[int, int]:
    """Convierte horas decimales (ej. 2.5) a tupla (horas, minutos) -> (2, 30)."""
    minutos_totales = round(abs(horas_dec) * 60)
    return minutos_totales // 60, minutos_totales % 60

def formatear_hm(horas_dec: float, mostrar_signo: bool = True) -> str:
    """Formatea un valor decimal como '+2h 30m' o '-8h'."""
    signo = ("+" if horas_dec > 0 else ("-" if horas_dec < 0 else "")) if mostrar_signo else ""
    h, m = decimal_a_hm(horas_dec)
    if h == 0 and m == 0:
        return "0h"
    return f"{signo}{h}h {m:02d}m" if m > 0 else f"{signo}{h}h"

def exportar_banco_horas_jpg(lunes: date, empleados: list, todos_movs: list) -> str:
    """Genera una imagen JPG de la semana actual del banco de horas lista para WhatsApp."""
    carpeta_export = os.path.join(config.DATA_DIR, "banco_horas_exportados")
    os.makedirs(carpeta_export, exist_ok=True)

    domingo = lunes + timedelta(days=6)
    ini_str, fin_str = lunes.isoformat(), domingo.isoformat()

    mapa_celdas = {}
    saldos_historicos = {}
    for m in todos_movs:
        val = float(m["horas"]) if m["tipo"] == "A_FAVOR" else -float(m["horas"])
        saldos_historicos[m["empleado_id"]] = saldos_historicos.get(m["empleado_id"], 0.0) + val
        if ini_str <= m["fecha"] <= fin_str:
            mapa_celdas.setdefault((m["empleado_id"], m["fecha"]), []).append(m)

    ancho_nom, ancho_area, ancho_dia, ancho_tot = 210, 120, 88, 95
    ancho_total = ancho_nom + ancho_area + (ancho_dia * 7) + (ancho_tot * 2) + 40
    alto_header, alto_fila = 85, 48
    alto_total = alto_header + (max(len(empleados), 1) * alto_fila) + 30

    img = Image.new("RGB", (ancho_total, alto_total), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    try:
        f_titulo = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 18)
        f_sub = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 12)
        f_celda = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 11)
    except Exception:
        f_titulo = f_sub = f_celda = ImageFont.load_default()

    # Título
    draw.rectangle([20, 15, ancho_total - 20, 50], fill="#1E293B")
    draw.text((35, 22), f"BANCO DE HORAS DEVOLUTIVAS  •  {lunes.strftime('%d/%m/%Y')} al {domingo.strftime('%d/%m/%Y')}", fill="#FFFFFF", font=f_titulo)

    # Encabezados de columnas
    y = 53
    cols = [("Colaborador", ancho_nom), ("Área", ancho_area)]
    for i in range(7):
        df = lunes + timedelta(days=i)
        cols.append((f"{DIAS_SEMANA[i]} {df.strftime('%d/%m')}", ancho_dia))
    cols.extend([("Semana", ancho_tot), ("Acumulado", ancho_tot)])

    x = 20
    for titulo_c, w_c in cols:
        draw.rectangle([x, y, x + w_c, y + 32], fill="#334155", outline="#CBD5E1")
        draw.text((x + 8, y + 9), titulo_c, fill="#FFFFFF", font=f_sub)
        x += w_c

    y += 32

    # Filas por colaborador
    for idx, emp in enumerate(empleados):
        bg = "#FFFFFF" if idx % 2 == 0 else "#F8FAFC"
        balance_sem = 0.0
        x = 20

        # Nombre
        draw.rectangle([x, y, x + ancho_nom, y + alto_fila], fill=bg, outline="#CBD5E1")
        draw.text((x + 8, y + 16), f"[{emp['numero_empleado']}] {emp['nombre_completo'][:22]}", fill="#0F172A", font=f_celda)
        x += ancho_nom

        # Área
        draw.rectangle([x, y, x + ancho_area, y + alto_fila], fill=bg, outline="#CBD5E1")
        draw.text((x + 8, y + 16), emp["area"][:14], fill="#64748B", font=f_celda)
        x += ancho_area

        # Días Lunes a Domingo
        for d_i in range(7):
            f_dia = (lunes + timedelta(days=d_i)).isoformat()
            regs = mapa_celdas.get((emp["id"], f_dia), [])
            draw.rectangle([x, y, x + ancho_dia, y + alto_fila], fill=bg, outline="#CBD5E1")
            if not regs:
                draw.text((x + 35, y + 16), "—", fill="#94A3B8", font=f_celda)
            else:
                etiquetas = []
                for r in regs:
                    es_fav = r["tipo"] == "A_FAVOR"
                    v_sig = float(r["horas"]) if es_fav else -float(r["horas"])
                    balance_sem += v_sig
                    etiquetas.append(formatear_hm(v_sig, mostrar_signo=True))
                color_t = "#059669" if balance_sem >= 0 else "#D97706"
                draw.multiline_text((x + 8, y + 10), "\n".join(etiquetas), fill=color_t, font=f_celda, spacing=2)
            x += ancho_dia

        # Balance Semana
        draw.rectangle([x, y, x + ancho_tot, y + alto_fila], fill="#EFF6FF", outline="#CBD5E1")
        col_s = "#059669" if balance_sem > 0 else ("#DC2626" if balance_sem < 0 else "#64748B")
        draw.text((x + 10, y + 16), formatear_hm(balance_sem, mostrar_signo=True), fill=col_s, font=f_sub)
        x += ancho_tot

        # Saldo Acumulado
        saldo_tot = saldos_historicos.get(emp["id"], 0.0)
        draw.rectangle([x, y, x + ancho_tot, y + alto_fila], fill="#F1F5F9", outline="#CBD5E1")
        col_a = "#059669" if saldo_tot > 0 else ("#DC2626" if saldo_tot < 0 else "#64748B")
        draw.text((x + 10, y + 16), formatear_hm(saldo_tot, mostrar_signo=(saldo_tot < 0)), fill=col_a, font=f_sub)

        y += alto_fila

    ruta_jpg = os.path.join(carpeta_export, f"Banco_Horas_{ini_str}_al_{fin_str}.jpg")
    img.save(ruta_jpg, "JPEG", quality=90, optimize=True)
    return ruta_jpg

class VistaBancoHoras(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        
        self.empleados_lista = [e for e in obtener_empleados() if e.get("estatus", "ACTIVO") == "ACTIVO"]
        self.mapa_empleados = {f"{e['numero_empleado']} - {e['nombre_completo']}": e for e in self.empleados_lista}
        self.mapa_por_id = {e["id"]: f"{e['numero_empleado']} - {e['nombre_completo']}" for e in self.empleados_lista}
        self.todos_movs_cache = []  # Caché de movimientos para exportar JPG al instante

        hoy = date.today()
        self.lunes_actual = hoy - timedelta(days=hoy.weekday())

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # --- ENCABEZADO COMPACTO + BOTÓN IMAGEN WHATSAPP ---
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=20, pady=(15, 8), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header_frame, text="Banco de Horas Devolutivas",
            font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        boton_outline(
            header_frame, text="📲 Imagen WhatsApp", variante="verde", width=155, height=34,
            command=self.descargar_imagen_whatsapp
        ).grid(row=0, column=1, sticky="e")

        # --- NAVEGACIÓN SEMANAL ---
        nav_semana = ctk.CTkFrame(self, fg_color="transparent")
        nav_semana.grid(row=1, column=0, padx=20, pady=(2, 8), sticky="ew")
        nav_semana.grid_columnconfigure(1, weight=1)

        boton_outline(
            nav_semana, text="◀ Semana Anterior", variante="azul", width=140, height=28,
            command=lambda: self.cambiar_semana(-7)
        ).grid(row=0, column=0, sticky="w")

        self.lbl_rango_semana = ctk.CTkLabel(nav_semana, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.lbl_rango_semana.grid(row=0, column=1)

        boton_outline(
            nav_semana, text="Semana Siguiente ▶", variante="azul", width=140, height=28,
            command=lambda: self.cambiar_semana(7)
        ).grid(row=0, column=2, sticky="e")

        # --- TABLA MATRICIAL SEMANAL ---
        self.tabla_scroll = ctk.CTkScrollableFrame(
            self, fg_color=("#F8FAFC", "#0F172A"), border_width=1, border_color=("#CBD5E1", "#334155")
        )
        self.tabla_scroll.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="nsew")

        self.tabla_scroll.grid_columnconfigure(0, weight=3, minsize=185)
        self.tabla_scroll.grid_columnconfigure(1, weight=2, minsize=110)
        for col_dia in range(2, 9):
            self.tabla_scroll.grid_columnconfigure(col_dia, weight=1, minsize=72)
        self.tabla_scroll.grid_columnconfigure(9, weight=1, minsize=85)
        self.tabla_scroll.grid_columnconfigure(10, weight=1, minsize=95)

        self.cargar_tabla_semanal()

    def descargar_imagen_whatsapp(self):
        ruta_jpg = exportar_banco_horas_jpg(self.lunes_actual, self.empleados_lista, self.todos_movs_cache)
        abrir_ruta_nativa(ruta_jpg)

    def cambiar_semana(self, dias_delta: int):
        self.lunes_actual += timedelta(days=dias_delta)
        self.cargar_tabla_semanal()

    def abrir_modal_movimiento(self, mov: dict | None = None, emp_pre: dict | None = None, fecha_pre: str | None = None):
        if not self.empleados_lista:
            messagebox.showwarning("Sin personal", "Debes dar de alta al menos un empleado activo primero.")
            return

        es_edicion = mov is not None
        if es_edicion:
            empleado = next((e for e in self.empleados_lista if e["id"] == mov["empleado_id"]), self.empleados_lista[0]) # type: ignore
        else:
            empleado = emp_pre or self.empleados_lista[0]

        modal = ctk.CTkToplevel(self)
        modal.title("Editar Movimiento" if es_edicion else "Registrar Tiempo")
        modal.geometry("410x340")
        modal.resizable(False, False)
        modal.transient(self.winfo_toplevel())
        modal.grab_set()

        modal.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - 205
        y = self.winfo_rooty() + (self.winfo_height() // 2) - 170
        modal.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(modal, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=20, pady=16)
        frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            frame,
            text=f"👤 {empleado['nombre_completo']} ({empleado['numero_empleado']})",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#1E293B", "#F8FAFC")
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        var_tipo = ctk.StringVar(value=mov["tipo"] if es_edicion else "A_FAVOR")
        radio_frame = ctk.CTkFrame(frame, fg_color=("#F1F5F9", "#1E293B"), corner_radius=8)
        radio_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        radio_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkRadioButton(
            radio_frame, text="A favor (Extra)", variable=var_tipo, value="A_FAVOR",
            fg_color="#059669", hover_color="#047857", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=0, padx=12, pady=10, sticky="w")

        ctk.CTkRadioButton(
            radio_frame, text="Tiempo tomado", variable=var_tipo, value="TOMADA",
            fg_color="#D97706", hover_color="#B45309", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=1, padx=12, pady=10, sticky="w")

        ctk.CTkLabel(frame, text="Fecha:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=2, column=0, sticky="w", pady=(0, 4))
        ctk.CTkLabel(frame, text="Tiempo (LFT máx. 9h):", font=ctk.CTkFont(size=12, weight="bold")).grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(0, 4))

        cal_fecha = SelectorFecha(frame)
        cal_fecha.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        if es_edicion:
            cal_fecha.set_date(datetime.strptime(mov["fecha"], "%Y-%m-%d").date())
        elif fecha_pre:
            cal_fecha.set_date(datetime.strptime(fecha_pre, "%Y-%m-%d").date())

        tiempo_box = ctk.CTkFrame(frame, fg_color="transparent")
        tiempo_box.grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=(0, 12))
        tiempo_box.grid_columnconfigure((0, 1), weight=1)

        opciones_h = [f"{i} h" for i in range(0, 10)]
        opciones_m = [f"{i:02d} m" for i in range(0, 60)]

        combo_h = ctk.CTkOptionMenu(tiempo_box, values=opciones_h, width=82)
        combo_h.grid(row=0, column=0, padx=(0, 4), sticky="ew")

        combo_m = ctk.CTkOptionMenu(tiempo_box, values=opciones_m, width=82)
        combo_m.grid(row=0, column=1, sticky="ew")

        if es_edicion:
            h_ini, m_ini = decimal_a_hm(float(mov["horas"])) # type: ignore
            combo_h.set(f"{min(h_ini, 9)} h")
            combo_m.set(f"{m_ini:02d} m")
        else:
            combo_h.set("1 h")
            combo_m.set("00 m")

        entry_motivo = ctk.CTkEntry(frame, placeholder_text="Motivo / Guardia / Permiso")
        entry_motivo.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 16))
        if es_edicion:
            entry_motivo.insert(0, mov.get("motivo", ""))

        def guardar():
            tipo_bd = var_tipo.get()
            fecha_str = cal_fecha.get_date().strftime("%Y-%m-%d")
            motivo_str = entry_motivo.get().strip() or "Sin especificar"

            horas_int = int(combo_h.get().split()[0])
            mins_int = int(combo_m.get().split()[0])
            horas_val = round(horas_int + (mins_int / 60.0), 4)

            if horas_val <= 0:
                messagebox.showwarning("Tiempo inválido", "Selecciona al menos 1 minuto.", parent=modal)
                return

            if tipo_bd == "A_FAVOR" and horas_val > 3.0:
                if not messagebox.askyesno(
                    "Aviso LFT (Tope Diario)",
                    f"Estás registrando {horas_int}h {mins_int:02d}m, superando las 3 horas diarias permitidas por la LFT.\n\n¿Deseas guardarlo de todas formas?",
                    parent=modal
                ):
                    return

            if es_edicion:
                ok = actualizar_movimiento_horas(mov["id"], fecha_str, tipo_bd, horas_val, motivo_str) # type: ignore
            else:
                ok, _ = registrar_horas_devolutivas(empleado["id"], empleado["nombre_completo"], fecha_str, tipo_bd, horas_val, motivo_str)

            if ok:
                modal.destroy()
                self.cargar_tabla_semanal()
            else:
                messagebox.showerror("Error", "No se pudo guardar en Supabase.", parent=modal)

        def eliminar():
            if messagebox.askyesno("Confirmar", "¿Eliminar permanentemente este registro?", parent=modal):
                if eliminar_movimiento_horas(mov["id"]): # type: ignore
                    modal.destroy()
                    self.cargar_tabla_semanal()

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.grid(row=5, column=0, columnspan=2, sticky="ew")
        btns.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            btns, text="💾 Guardar Cambios" if es_edicion else "Guardar Registro",
            fg_color="#D97706" if es_edicion else "#2563EB",
            hover_color="#B45309" if es_edicion else "#1D4ED8",
            font=ctk.CTkFont(weight="bold"), command=guardar
        ).grid(row=0, column=0, sticky="ew")

        if es_edicion:
            boton_outline(btns, text="🗑️ Eliminar", variante="rojo", width=95, command=eliminar).grid(row=0, column=1, padx=(8, 0))

    def cargar_tabla_semanal(self):
        for w in self.tabla_scroll.winfo_children():
            w.destroy()

        domingo_actual = self.lunes_actual + timedelta(days=6)
        self.lbl_rango_semana.configure(
            text=f"Semana: {self.lunes_actual.strftime('%d/%m/%Y')} al {domingo_actual.strftime('%d/%m/%Y')}"
        )

        lbl_cargando = ctk.CTkLabel(self.tabla_scroll, text="⏳ Sincronizando banco de horas...", text_color="gray")
        lbl_cargando.grid(row=0, column=0, columnspan=11, pady=30)

        def consultar_datos():
            try:
                res = supabase.table("banco_horas").select("*").execute()
                return res.data
            except Exception:
                return []

        def pintar_tabla(todos_movs: list):
            if not self.winfo_exists():
                return
            lbl_cargando.destroy()
            self.todos_movs_cache = todos_movs  # Guarda caché para exportar JPG

            ini_str = self.lunes_actual.isoformat()
            fin_str = domingo_actual.isoformat()

            mapa_celdas = {}
            saldos_historicos = {}

            for m in todos_movs:
                val = float(m["horas"]) if m["tipo"] == "A_FAVOR" else -float(m["horas"])
                saldos_historicos[m["empleado_id"]] = saldos_historicos.get(m["empleado_id"], 0.0) + val
                if ini_str <= m["fecha"] <= fin_str:
                    mapa_celdas.setdefault((m["empleado_id"], m["fecha"]), []).append(m)

            encabezados = (
                ["Colaborador", "Área"]
                + [f"{DIAS_SEMANA[i]}\n{(self.lunes_actual + timedelta(days=i)).strftime('%d/%m')}" for i in range(7)]
                + ["Semana", "Acumulado"]
            )

            for col_idx, texto_col in enumerate(encabezados):
                celda_h = ctk.CTkFrame(self.tabla_scroll, fg_color="#1E293B", corner_radius=4, height=40)
                celda_h.grid(row=0, column=col_idx, padx=2, pady=(2, 6), sticky="nsew")
                ctk.CTkLabel(celda_h, text=texto_col, font=ctk.CTkFont(size=11, weight="bold"), text_color="#FFFFFF").pack(expand=True, pady=4)
            for row_idx, emp in enumerate(self.empleados_lista, start=1):
                bg_fila = ("#FFFFFF", "#1E293B") if row_idx % 2 == 1 else ("#F1F5F9", "#172033")
                balance_semanal = 0.0

                c_nom = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4)
                c_nom.grid(row=row_idx, column=0, padx=2, pady=2, sticky="nsew")
                ctk.CTkLabel(c_nom, text=f"[{emp['numero_empleado']}] {emp['nombre_completo']}", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x", padx=8, pady=8)

                c_area = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4)
                c_area.grid(row=row_idx, column=1, padx=2, pady=2, sticky="nsew")
                ctk.CTkLabel(c_area, text=emp["area"], font=ctk.CTkFont(size=12), text_color="gray").pack(expand=True, padx=6, pady=8)

                for d_idx in range(7):
                    fecha_dia = (self.lunes_actual + timedelta(days=d_idx)).isoformat()
                    registros_dia = mapa_celdas.get((emp["id"], fecha_dia), [])
                    c_dia = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4)
                    c_dia.grid(row=row_idx, column=d_idx + 2, padx=2, pady=2, sticky="nsew")

                    if not registros_dia:
                        ctk.CTkButton(
                            c_dia, text="+", height=26, fg_color="transparent",
                            text_color=("#CBD5E1", "#475569"), hover_color=("#E2E8F0", "#334155"),
                            command=lambda e=emp, f=fecha_dia: self.abrir_modal_movimiento(emp_pre=e, fecha_pre=f)
                        ).pack(fill="both", expand=True, padx=4, pady=4)
                    else:
                        for reg in registros_dia:
                            es_favor = reg["tipo"] == "A_FAVOR"
                            valor = float(reg["horas"])
                            valor_signo = valor if es_favor else -valor
                            balance_semanal += valor_signo

                            ctk.CTkButton(
                                c_dia,
                                text=formatear_hm(valor_signo, mostrar_signo=True),
                                height=26, corner_radius=6,
                                font=ctk.CTkFont(size=12, weight="bold"),
                                text_color=("#059669", "#34D399") if es_favor else ("#D97706", "#FBBF24"),
                                fg_color=("#ECFDF5", "#064E3B") if es_favor else ("#FFFBEB", "#78350F"),
                                hover_color=("#D1FAE5", "#065F46") if es_favor else ("#FEF3C7", "#92400E"),
                                command=lambda r=reg: self.abrir_modal_movimiento(mov=r)
                            ).pack(fill="x", padx=4, pady=3)

                c_sem = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4)
                c_sem.grid(row=row_idx, column=9, padx=2, pady=2, sticky="nsew")
                col_s = ("#059669", "#34D399") if balance_semanal > 0 else (("#DC2626", "#F87171") if balance_semanal < 0 else "gray")
                ctk.CTkLabel(c_sem, text=formatear_hm(balance_semanal, mostrar_signo=True), font=ctk.CTkFont(size=12, weight="bold"), text_color=col_s).pack(expand=True, pady=8)

                saldo_tot = saldos_historicos.get(emp["id"], 0.0)
                c_acum = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4)
                c_acum.grid(row=row_idx, column=10, padx=2, pady=2, sticky="nsew")
                col_a = ("#059669", "#34D399") if saldo_tot > 0 else (("#DC2626", "#F87171") if saldo_tot < 0 else "gray")
                ctk.CTkLabel(c_acum, text=formatear_hm(saldo_tot, mostrar_signo=(saldo_tot < 0)), font=ctk.CTkFont(size=12, weight="bold"), text_color=col_a).pack(expand=True, pady=8)

        from core.cache import ejecutar_en_hilo
        ejecutar_en_hilo(consultar_datos, lambda datos: self.after(0, lambda: pintar_tabla(datos)))