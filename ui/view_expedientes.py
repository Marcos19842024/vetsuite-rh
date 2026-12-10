import subprocess
import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from modules.expedientes import (
    obtener_empleados, registrar_empleado, actualizar_empleado, 
    cambiar_estatus_empleado, crear_carpeta_local
)
from core.supabase_sync import lanzar_notificacion
from ui.calendario_picker import SelectorFecha
from ui.estilos import boton_outline
from ui.visor_expediente import VisorExpedienteModal

class VistaExpedientes(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # --- ENCABEZADO COMPACTO + BOTÓN NUEVO ---
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=20, pady=(15, 10), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header_frame, text="Directorio y Expedientes de Personal",
            font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            header_frame, text="+ Nuevo Colaborador", height=36,
            font=ctk.CTkFont(weight="bold"),
            command=lambda: self.abrir_modal_empleado()
        ).grid(row=0, column=1, sticky="e")

        # --- TABLA DE PERSONAL ---
        self.tabla_scroll = ctk.CTkScrollableFrame(
            self, fg_color=("#F8FAFC", "#0F172A"), border_width=1, border_color=("#CBD5E1", "#334155")
        )
        self.tabla_scroll.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="nsew")

        # Configurar 7 columnas: Estatus(0), ID(1), Nombre(2), Puesto(3), Área(4), Ingreso(5), Carpeta(6)
        self.tabla_scroll.grid_columnconfigure(0, weight=0, minsize=85)
        self.tabla_scroll.grid_columnconfigure(1, weight=0, minsize=95)
        self.tabla_scroll.grid_columnconfigure(2, weight=3, minsize=210)
        self.tabla_scroll.grid_columnconfigure(3, weight=2, minsize=160)
        self.tabla_scroll.grid_columnconfigure(4, weight=2, minsize=130)
        self.tabla_scroll.grid_columnconfigure(5, weight=0, minsize=110)
        self.tabla_scroll.grid_columnconfigure(6, weight=0, minsize=125)

        self.cargar_tabla()

    def abrir_carpeta(self, num: str, nombre: str):
        ruta = crear_carpeta_local(num, nombre)
        subprocess.run(["open", ruta])

    def cargar_tabla(self):
        for w in self.tabla_scroll.winfo_children():
            w.destroy()

        lbl_cargando = ctk.CTkLabel(self.tabla_scroll, text="⏳ Cargando directorio...", text_color="gray")
        lbl_cargando.grid(row=0, column=0, columnspan=7, pady=30)

        def pintar_tabla(empleados: list):
            if not self.winfo_exists():
                return
            lbl_cargando.destroy()

            encabezados = ["Estatus", "ID", "Nombre Completo", "Puesto", "Área", "Ingreso", "Expediente"]
            for col_idx, texto_col in enumerate(encabezados):
                celda_h = ctk.CTkFrame(self.tabla_scroll, fg_color="#1E293B", corner_radius=4, height=38)
                celda_h.grid(row=0, column=col_idx, padx=2, pady=(2, 6), sticky="nsew")
                ctk.CTkLabel(
                    celda_h, text=texto_col, font=ctk.CTkFont(size=12, weight="bold"), text_color="#FFFFFF"
                ).pack(expand=True, pady=6)

            if not empleados:
                ctk.CTkLabel(
                    self.tabla_scroll, text="No hay empleados registrados. Haz clic en '+ Nuevo Colaborador'.",
                    text_color="gray"
                ).grid(row=1, column=0, columnspan=7, pady=30)
                return

            for row_idx, emp in enumerate(empleados, start=1):
                es_activo = emp.get("estatus", "ACTIVO") == "ACTIVO"
                bg_fila = ("#FFFFFF", "#1E293B") if row_idx % 2 == 1 else ("#F1F5F9", "#172033")
                color_txt = ("#0F172A", "#F8FAFC") if es_activo else "gray"

                valores = [
                    ("🟢 Activo" if es_activo else "🔴 Baja", "center"),
                    (emp["numero_empleado"], "center"),
                    (emp["nombre_completo"], "w"),
                    (emp["puesto"], "w"),
                    (emp["area"], "center"),
                    (emp["fecha_ingreso"], "center")
                ]

                for col_idx, (texto, alineacion) in enumerate(valores):
                    celda = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4, cursor="hand2")
                    celda.grid(row=row_idx, column=col_idx, padx=2, pady=2, sticky="nsew")

                    lbl = ctk.CTkLabel(
                        celda, text=texto,
                        font=ctk.CTkFont(size=12, weight="bold" if col_idx in (1, 2) else "normal"),
                        text_color=color_txt, anchor=alineacion
                    )
                    lbl.pack(fill="both", expand=True, padx=10, pady=8)

                    celda.bind("<Double-Button-1>", lambda event, data=emp: self.abrir_modal_empleado(data))
                    lbl.bind("<Double-Button-1>", lambda event, data=emp: self.abrir_modal_empleado(data))

                celda_btn = ctk.CTkFrame(self.tabla_scroll, fg_color=bg_fila, corner_radius=4)
                celda_btn.grid(row=row_idx, column=6, padx=2, pady=2, sticky="nsew")
                boton_outline(
                    celda_btn, text="📂 Expediente", variante="azul", width=105, height=26,
                    command=lambda data=emp: VisorExpedienteModal(self, data)
                ).pack(expand=True, pady=5)

        from core.cache import ejecutar_en_hilo
        ejecutar_en_hilo(obtener_empleados, lambda datos: self.after(0, lambda: pintar_tabla(datos)))

    def abrir_modal_empleado(self, emp: dict | None = None):
        """Abre ventana modal para crear nuevo empleado o editar/dar de baja uno existente."""
        es_edicion = emp is not None
        modal = ctk.CTkToplevel(self)
        modal.title("Editar Expediente" if es_edicion else "Nuevo Colaborador")
        modal.geometry("460x410")
        modal.resizable(False, False)
        modal.transient(self.winfo_toplevel())
        modal.grab_set()

        modal.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - 230
        y = self.winfo_rooty() + (self.winfo_height() // 2) - 205
        modal.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(modal, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=24, pady=20)
        frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            frame, text="Editar Datos del Colaborador" if es_edicion else "Alta de Nuevo Colaborador",
            font=ctk.CTkFont(size=18, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        # Fila 1: ID Empleado y Fecha Ingreso
        ctk.CTkLabel(frame, text="ID Empleado:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=1, column=0, sticky="w", pady=(0, 4))
        ctk.CTkLabel(frame, text="Fecha de Ingreso:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=1, column=1, sticky="w", padx=(8, 0), pady=(0, 4))

        entry_num = ctk.CTkEntry(frame, placeholder_text="Ej. 01")
        entry_num.grid(row=2, column=0, sticky="ew", pady=(0, 12))

        cal_fecha = SelectorFecha(frame)
        cal_fecha.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=(0, 12))

        # Fila 2: Nombre Completo
        ctk.CTkLabel(frame, text="Nombre Completo:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=3, column=0, columnspan=2, sticky="w", pady=(0, 4))
        entry_nombre = ctk.CTkEntry(frame, placeholder_text="Nombre y apellidos")
        entry_nombre.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        # Fila 3: Puesto y Área
        ctk.CTkLabel(frame, text="Puesto:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=5, column=0, sticky="w", pady=(0, 4))
        ctk.CTkLabel(frame, text="Área:", font=ctk.CTkFont(size=12, weight="bold")).grid(row=5, column=1, sticky="w", padx=(8, 0), pady=(0, 4))

        entry_puesto = ctk.CTkEntry(frame, placeholder_text="Ej. Médico Veterinario")
        entry_puesto.grid(row=6, column=0, sticky="ew", pady=(0, 18))

        entry_area = ctk.CTkEntry(frame, placeholder_text="Ej. Clínica / Estética")
        entry_area.grid(row=6, column=1, sticky="ew", padx=(8, 0), pady=(0, 18))

        if es_edicion:
            entry_num.insert(0, emp["numero_empleado"])
            entry_nombre.insert(0, emp["nombre_completo"])
            entry_puesto.insert(0, emp["puesto"])
            entry_area.insert(0, emp["area"])
            cal_fecha.set_date(datetime.strptime(emp["fecha_ingreso"], "%Y-%m-%d").date())

        def guardar():
            num = entry_num.get().strip()
            nom = entry_nombre.get().strip()
            puesto = entry_puesto.get().strip()
            area = entry_area.get().strip()
            fecha = cal_fecha.get_date().strftime("%Y-%m-%d")

            if not all([num, nom, puesto, area]):
                messagebox.showwarning("Campos incompletos", "Por favor llena todos los datos.", parent=modal)
                return

            if es_edicion:
                ok, msg = actualizar_empleado(
                    emp["id"], num, nom, puesto, area, fecha, # type: ignore
                    numero_anterior=emp["numero_empleado"], # type: ignore
                    nombre_anterior=emp["nombre_completo"] # type: ignore
                )
            else:
                ok, msg = registrar_empleado(num, nom, puesto, area, fecha)

            if ok:
                lanzar_notificacion("vetsuite_rh", msg)
                modal.destroy()
                self.cargar_tabla()
            else:
                messagebox.showerror("Error", msg, parent=modal)

        def alternar_baja():
            es_activo = emp.get("estatus", "ACTIVO") == "ACTIVO" # type: ignore
            nuevo_est = "BAJA" if es_activo else "ACTIVO"
            if messagebox.askyesno("Confirmar", f"¿Cambiar estatus de {emp['nombre_completo']} a {nuevo_est}?", parent=modal): # type: ignore
                if cambiar_estatus_empleado(emp["id"], nuevo_est): # type: ignore
                    modal.destroy()
                    self.cargar_tabla()

        # Botones inferiores
        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.grid(row=7, column=0, columnspan=2, sticky="ew")
        btns.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            btns,
            text="💾 Guardar Cambios" if es_edicion else "+ Registrar Colaborador",
            fg_color="#D97706" if es_edicion else "#2563EB",
            hover_color="#B45309" if es_edicion else "#1D4ED8",
            font=ctk.CTkFont(weight="bold"),
            command=guardar
        ).grid(row=0, column=0, sticky="ew")

        if es_edicion:
            es_activo = emp.get("estatus", "ACTIVO") == "ACTIVO"
            boton_outline(
                btns,
                text="Dar de Baja" if es_activo else "Reactivar",
                variante="rojo" if es_activo else "verde",
                width=110,
                command=alternar_baja
            ).grid(row=0, column=1, padx=(8, 0))