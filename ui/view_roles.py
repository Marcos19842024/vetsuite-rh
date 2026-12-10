import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime, date, timedelta
from modules.expedientes import obtener_empleados
from modules.roles_festivos import (
    AREAS_COBERTURA, AREAS_TRABAJO, AREAS_AUSENCIAS, FESTIVOS_OFICIALES,
    obtener_roles_semana, guardar_asignacion_rol, eliminar_rol,
    exportar_rol_imagen, imprimir_rol_pdf
)
from core.sistema_os import abrir_ruta_nativa
from ui.calendario_picker import SelectorFecha
from ui.estilos import boton_outline

DIAS_SEMANA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

class VistaRoles(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        
        self.empleados_lista = [e for e in obtener_empleados() if e.get("estatus", "ACTIVO") == "ACTIVO"]
        self.mapa_empleados = {f"{e['numero_empleado']} - {e['nombre_completo']}": e for e in self.empleados_lista}
        self.mapa_por_id = {e["id"]: f"{e['numero_empleado']} - {e['nombre_completo']}" for e in self.empleados_lista}
        self.roles_semana_cache = []

        hoy = date.today()
        self.lunes_actual = hoy - timedelta(days=hoy.weekday())

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # --- ENCABEZADO + BOTONES WHATSAPP / IMPRIMIR / ASIGNAR ---
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=20, pady=(15, 8), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header_frame, text="Rol Semanal y Guardias",
            font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        acciones_top = ctk.CTkFrame(header_frame, fg_color="transparent")
        acciones_top.grid(row=0, column=1, sticky="e")

        boton_outline(
            acciones_top, text="📲 Imagen WhatsApp", variante="verde", width=145, height=34,
            command=self.descargar_imagen_whatsapp
        ).pack(side="left", padx=(0, 8))

        boton_outline(
            acciones_top, text="🖨️ Imprimir Rol", variante="azul", width=120, height=34,
            command=self.mandar_imprimir_rol
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            acciones_top, text="+ Asignar Turno", height=34,
            font=ctk.CTkFont(weight="bold"),
            command=lambda: self.abrir_modal_rol()
        ).pack(side="left")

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

        # --- CONTENEDOR CON SCROLL PARA AMBAS TABLAS ---
        self.scroll_principal = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_principal.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="nsew")
        self.scroll_principal.grid_columnconfigure(0, weight=1)

        self.cargar_tabla_roles()

    def descargar_imagen_whatsapp(self):
        ruta_img = exportar_rol_imagen(self.lunes_actual, self.roles_semana_cache)
        abrir_ruta_nativa(ruta_img)

    def mandar_imprimir_rol(self):
        exito, msg = imprimir_rol_pdf(self.lunes_actual, self.roles_semana_cache)
        if not exito:
            messagebox.showerror("Error de Impresión", msg)

    def cambiar_semana(self, dias_delta: int):
        self.lunes_actual += timedelta(days=dias_delta)
        self.cargar_tabla_roles()

    def abrir_modal_rol(self, rol: dict | None = None, area_pre: str | None = None, fecha_pre: str | None = None):
        if not self.mapa_empleados:
            messagebox.showwarning("Sin personal", "Debes dar de alta al menos un empleado activo primero.")
            return

        es_edicion = rol is not None
        modal = ctk.CTkToplevel(self)
        modal.title("Editar Asignación" if es_edicion else "Asignar Cobertura / Ausencia")
        modal.geometry("450x390")
        modal.resizable(False, False)
        modal.transient(self.winfo_toplevel())
        modal.grab_set()

        modal.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - 225
        y = self.winfo_rooty() + (self.winfo_height() // 2) - 195
        modal.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(modal, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=22, pady=18)
        frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            frame, text="Editar Asignación" if es_edicion else "Asignar Colaborador",
            font=ctk.CTkFont(size=18, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        ctk.CTkLabel(frame, text="Colaborador:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 4))
        combo_emp = ctk.CTkOptionMenu(frame, values=list(self.mapa_empleados.keys()))
        combo_emp.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        ctk.CTkLabel(frame, text="Área / Estatus:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=3, column=0, sticky="w", pady=(0, 4))
        ctk.CTkLabel(frame, text="Fecha:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(0, 4))

        combo_area = ctk.CTkOptionMenu(frame, values=AREAS_COBERTURA)
        combo_area.grid(row=4, column=0, sticky="ew", pady=(0, 10))

        cal_fecha = SelectorFecha(frame)
        cal_fecha.grid(row=4, column=1, sticky="ew", padx=(8, 0), pady=(0, 10))

        ctk.CTkLabel(frame, text="Horario libre (Opcional en Vacaciones / Descanso):", font=ctk.CTkFont(size=12, weight="bold")).grid(row=5, column=0, columnspan=2, sticky="w", pady=(0, 4))
        entry_horario = ctk.CTkEntry(frame, placeholder_text="Ej. 12:00 - 16:00")
        entry_horario.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        check_festivo = ctk.CTkCheckBox(frame, text="🎉 Marcar como Guardia en Día Festivo")
        check_festivo.grid(row=7, column=0, columnspan=2, sticky="w", pady=(0, 14))

        if es_edicion:
            if rol["empleado_id"] in self.mapa_por_id:
                combo_emp.set(self.mapa_por_id[rol["empleado_id"]])
            partes = rol["turno"].split("|", 1)
            area_guardada = partes[0].strip()
            horario_guardado = partes[1].strip() if len(partes) > 1 else ""
            if area_guardada in AREAS_COBERTURA:
                combo_area.set(area_guardada)
            entry_horario.insert(0, horario_guardado)
            cal_fecha.set_date(datetime.strptime(rol["fecha"], "%Y-%m-%d").date())
            if rol.get("es_festivo"):
                check_festivo.select()
        else:
            if area_pre and area_pre in AREAS_COBERTURA:
                combo_area.set(area_pre)
            if fecha_pre:
                cal_fecha.set_date(datetime.strptime(fecha_pre, "%Y-%m-%d").date())

        def guardar():
            empleado = self.mapa_empleados[combo_emp.get()]
            area_sel = combo_area.get()
            fecha_str = cal_fecha.get_date().strftime("%Y-%m-%d")
            horario_str = entry_horario.get().strip() or ("" if area_sel in AREAS_AUSENCIAS else "Turno completo")
            es_fest = bool(check_festivo.get())

            ok, msg = guardar_asignacion_rol(
                empleado_id=empleado["id"], fecha=fecha_str, puesto_area=area_sel,
                horario=horario_str, es_festivo=es_fest, rol_id=rol["id"] if es_edicion else None # type: ignore
            )
            if ok:
                modal.destroy()
                self.cargar_tabla_roles()
            else:
                messagebox.showerror("Error", msg, parent=modal)

        def borrar():
            if messagebox.askyesno("Confirmar", "¿Quitar esta asignación del rol?", parent=modal):
                if eliminar_rol(rol["id"]): # type: ignore
                    modal.destroy()
                    self.cargar_tabla_roles()

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.grid(row=8, column=0, columnspan=2, sticky="ew")
        btns.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            btns, text="💾 Guardar Cambios" if es_edicion else "Guardar",
            fg_color="#D97706" if es_edicion else "#2563EB",
            hover_color="#B45309" if es_edicion else "#1D4ED8",
            font=ctk.CTkFont(weight="bold"), command=guardar
        ).grid(row=0, column=0, sticky="ew")

        if es_edicion:
            boton_outline(btns, text="🗑️ Quitar", variante="rojo", width=90, command=borrar).grid(row=0, column=1, padx=(8, 0))

    def _construir_bloque_tabla(self, parent, titulo_seccion: str, lista_areas: list, mapa_roles: dict, mapa_festivos: dict, es_ausencia: bool = False):
        if titulo_seccion:
            ctk.CTkLabel(
                parent, text=titulo_seccion, font=ctk.CTkFont(size=14, weight="bold"),
                text_color=("#7E22CE", "#C084FC") if es_ausencia else ("#1E293B", "#F8FAFC")
            ).pack(anchor="w", pady=(14, 4))

        tabla = ctk.CTkFrame(parent, fg_color=("#F8FAFC", "#0F172A"), border_width=1, border_color=("#CBD5E1", "#334155"))
        tabla.pack(fill="x", pady=(0, 6))

        tabla.grid_columnconfigure(0, weight=2, minsize=140)
        for col_dia in range(1, 8):
            tabla.grid_columnconfigure(col_dia, weight=1, minsize=110)

        # Cabecera de la tabla
        bg_cabecera = "#4C1D95" if es_ausencia else "#1E293B"
        celda_h0 = ctk.CTkFrame(tabla, fg_color=bg_cabecera, corner_radius=4, height=38)
        celda_h0.grid(row=0, column=0, padx=2, pady=(4, 4), sticky="nsew")
        ctk.CTkLabel(
            celda_h0, text="Estatus" if es_ausencia else "Área / Puesto",
            font=ctk.CTkFont(size=11, weight="bold"), text_color="#FFFFFF"
        ).pack(expand=True)

        for i in range(7):
            dia_f = self.lunes_actual + timedelta(days=i)
            es_fest_dia = (not es_ausencia) and (dia_f.strftime("%m-%d") in mapa_festivos)
            bg_hd = "#B45309" if es_fest_dia else bg_cabecera
            titulo_dia = f"{DIAS_SEMANA[i]} {dia_f.strftime('%d/%m')}" + ("\n🎉 FESTIVO" if es_fest_dia else "")

            celda_hd = ctk.CTkFrame(tabla, fg_color=bg_hd, corner_radius=4, height=38)
            celda_hd.grid(row=0, column=i + 1, padx=2, pady=(4, 4), sticky="nsew")
            ctk.CTkLabel(celda_hd, text=titulo_dia, font=ctk.CTkFont(size=11, weight="bold"), text_color="#FFFFFF").pack(expand=True, pady=2)

        # Filas
        for row_idx, area in enumerate(lista_areas, start=1):
            bg_fila = ("#FFFFFF", "#1E293B") if row_idx % 2 == 1 else ("#F1F5F9", "#172033")

            c_area = ctk.CTkFrame(tabla, fg_color=bg_fila, corner_radius=4)
            c_area.grid(row=row_idx, column=0, padx=2, pady=2, sticky="nsew")
            ctk.CTkLabel(
                c_area, text=area, font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#1E293B", "#F8FAFC"), anchor="w"
            ).pack(fill="both", expand=True, padx=10, pady=8)

            for d_idx in range(7):
                fecha_dia = (self.lunes_actual + timedelta(days=d_idx)).isoformat()
                asignaciones = mapa_roles.get((area, fecha_dia), [])

                c_dia = ctk.CTkFrame(tabla, fg_color=bg_fila, corner_radius=4)
                c_dia.grid(row=row_idx, column=d_idx + 1, padx=2, pady=2, sticky="nsew")

                for asig in asignaciones:
                    emp_info = asig.get("empleados") or {}
                    nombre_corto = emp_info.get("nombre_completo", "Colaborador").split()[0]
                    es_fest = asig.get("es_festivo", False)
                    horario_limpio = asig.get("_horario_limpio", "")

                    texto_badge = f"{'🎉 ' if es_fest else ''}{nombre_corto}"
                    if horario_limpio:
                        texto_badge += f"\n{horario_limpio}"

                    if es_fest:
                        fg_b, hv_b, tx_b = ("#FEF3C7", "#78350F"), ("#FDE68A", "#92400E"), ("#B45309", "#FBBF24")
                    elif es_ausencia:
                        fg_b, hv_b, tx_b = ("#F3E8FF", "#4C1D95"), ("#E9D5FF", "#5B21B6"), ("#7E22CE", "#C084FC")
                    else:
                        fg_b, hv_b, tx_b = ("#EFF6FF", "#1E3A8A"), ("#DBEAFE", "#1D4ED8"), ("#1D4ED8", "#93C5FD")

                    ctk.CTkButton(
                        c_dia, text=texto_badge, height=34 if horario_limpio else 26, corner_radius=6,
                        font=ctk.CTkFont(size=11, weight="bold"),
                        fg_color=fg_b, hover_color=hv_b, text_color=tx_b,
                        command=lambda r=asig: self.abrir_modal_rol(rol=r)
                    ).pack(fill="x", padx=4, pady=2)

                ctk.CTkButton(
                    c_dia, text="+", height=18, fg_color="transparent",
                    text_color=("#94A3B8", "#475569"), hover_color=("#E2E8F0", "#334155"),
                    command=lambda a=area, f=fecha_dia: self.abrir_modal_rol(area_pre=a, fecha_pre=f)
                ).pack(fill="x", padx=4, pady=(0, 2))

    def cargar_tabla_roles(self):
        for w in self.scroll_principal.winfo_children():
            w.destroy()

        domingo_actual = self.lunes_actual + timedelta(days=6)
        self.lbl_rango_semana.configure(
            text=f"Rol Semanal: {self.lunes_actual.strftime('%d/%m/%Y')} al {domingo_actual.strftime('%d/%m/%Y')}"
        )

        lbl_cargando = ctk.CTkLabel(self.scroll_principal, text="⏳ Cargando rol semanal...", text_color="gray")
        lbl_cargando.pack(pady=40)

        def consultar():
            return obtener_roles_semana(self.lunes_actual.isoformat(), domingo_actual.isoformat())

        def pintar(roles_data: list):
            if not self.winfo_exists():
                return
            lbl_cargando.destroy()
            self.roles_semana_cache = roles_data
            mapa_festivos = dict(FESTIVOS_OFICIALES)

            mapa_roles = {}
            for r in self.roles_semana_cache:
                partes = r["turno"].split("|", 1)
                area_nombre = partes[0].strip()
                horario_texto = partes[1].strip() if len(partes) > 1 else ""
                if area_nombre not in AREAS_COBERTURA:
                    area_nombre = "Vacaciones" if "Vacaciones" in r["turno"] else "Clínica"
                r["_horario_limpio"] = horario_texto
                mapa_roles.setdefault((area_nombre, r["fecha"]), []).append(r)

            self._construir_bloque_tabla(
                self.scroll_principal, "", AREAS_TRABAJO, mapa_roles, mapa_festivos, es_ausencia=False
            )
            self._construir_bloque_tabla(
                self.scroll_principal, "🌴 Vacaciones y Descansos de la Semana", AREAS_AUSENCIAS, mapa_roles, mapa_festivos, es_ausencia=True
            )

        from core.cache import ejecutar_en_hilo
        ejecutar_en_hilo(consultar, lambda datos: self.after(0, lambda: pintar(datos)))