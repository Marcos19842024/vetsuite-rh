import os
import customtkinter as ctk
from tkinter import filedialog, messagebox
from modules.expedientes import obtener_empleados
from modules.gestor_documentos import generar_borrador_para_firma, archivar_documento_firmado
from core.supabase_sync import supabase
from core.sistema_os import abrir_ruta_nativa, imprimir_archivo_nativo
from ui.estilos import boton_outline

PLANTILLAS_TEXTO = {
    "Llamada de Atención": (
        "ASUNTO: AMONESTACIÓN ESCRITA Y LLAMADA DE ATENCIÓN FORMAL.\n\n"
        "Con fundamento en lo dispuesto por los artículos 134 fracciones I, II y III, y 135 de la Ley Federal del Trabajo, "
        "así como en las disposiciones vigentes del Reglamento Interior de Trabajo y las Políticas Operativas de esta "
        "institución, se emite la presente LLAMADA DE ATENCIÓN derivada de los siguientes hechos:\n\n"
        "[DESCRIBIR AQUÍ LA FALTA, RETARDO, OMISIÓN OPERATIVA O INCUMPLIMIENTO DETECTADO]\n\n"
        "Lo anterior constituye una contravención a sus obligaciones laborales de desempeñar el servicio bajo la dirección "
        "del patrón con la intensidad, cuidado y esmero apropiados. Se le exhorta formalmente a corregir de inmediato su "
        "conducta y apegarse estrictamente a los protocolos internos.\n\n"
        "Se hace de su conocimiento que la presente constancia se integrará a su expediente laboral y que la reincidencia "
        "en estas conductas dará lugar al levantamiento de un Acta Administrativa y a la aplicación de las medidas "
        "disciplinarias correspondientes conforme a la Ley Federal del Trabajo."
    ),
    "Acta Administrativa": (
        "En la ciudad de San Francisco de Campeche, Campeche, siendo las ___:___ horas del día de su fecha, reunidos en las "
        "instalaciones que ocupa el Departamento de Recursos Humanos, comparecen el representante de la Administración, el "
        "colaborador señalado al rubro y dos testigos de asistencia, con el objeto de instrumentar la presente ACTA "
        "ADMINISTRATIVA en términos de los artículos 47, 134, 135 y 422 de la Ley Federal del Trabajo y el Reglamento "
        "Interior de Trabajo vigente.\n\n"
        "HECHOS QUE MOTIVAN LA PRESENTE ACTA:\n"
        "[DETALLAR CON PRECISIÓN FECHA, HORA, LUGAR, CIRCUNSTANCIAS DE MODO Y PRUEBAS DE LA FALTA COMETIDA]\n\n"
        "USO DE LA PALABRA AL COLABORADOR (GARANTÍA DE AUDIENCIA):\n"
        "Acto seguido, se concede el uso de la voz al colaborador para que manifieste lo que a su derecho convenga respecto "
        "a los hechos imputados, quien declara: '[ESCRIBIR AQUÍ LA DECLARACIÓN DEL COLABORADOR]'.\n\n"
        "DECLARACIÓN DE LOS TESTIGOS:\n"
        "Los testigos presentes ratifican haber presenciado los hechos asentados en el cuerpo de la presente actuación.\n\n"
        "No habiendo más hechos que hacer constar, se cierra la presente Acta Administrativa previa lectura de su contenido, "
        "firmando al margen y al calce los que en ella intervinieron para los efectos legales y administrativos a que haya lugar."
    ),
    "Cambio de Horario": (
        "ASUNTO: NOTIFICACIÓN DE MODIFICACIÓN DE JORNADA Y HORARIO DE LABORES.\n\n"
        "Con fundamento en los artículos 25 fracción V, 59 y 60 de la Ley Federal del Trabajo, y de conformidad con las "
        "cláusulas establecidas en su Contrato Individual de Trabajo y el Reglamento Interior vigente, por medio de la "
        "presente se le notifica formalmente la actualización de su horario laboral, el cual entrará en vigor a partir "
        "del día [DD/MM/AAAA], quedando establecido bajo las siguientes condiciones:\n\n"
        "- Jornada y Horario Asignado: [EJ. LUNES A VIERNES DE 09:00 A 17:00 HRS / SÁBADO DE 09:00 A 14:00 HRS]\n"
        "- Tiempo de descanso / alimentos: [EJ. 30 MINUTOS INTERMEDIOS]\n"
        "- Día de descanso semanal: [EJ. DOMINGO]\n"
        "- Motivo operativo: [REORGANIZACIÓN DE ÁREAS / NECESIDADES DEL SERVICIO / ACUERDO ENTRE PARTES]\n\n"
        "El presente ajuste respeta íntegramente los límites máximos de la jornada legal establecidos en la Ley Federal del "
        "Trabajo. Agradecemos su puntualidad y compromiso en el cumplimiento de esta nueva programación."
    ),
    "Comunicado General": (
        "COMUNICADO OFICIAL DE RECURSOS HUMANOS Y ADMINISTRACIÓN.\n\n"
        "A todo el personal colaborador de la institución:\n\n"
        "Con fundamento en las facultades de organización y dirección previstas en la Ley Federal del Trabajo y el "
        "Reglamento Interior de Trabajo vigente, se hace de su conocimiento la siguiente disposición interna de observancia "
        "obligatoria para todas las áreas operativas y administrativas:\n\n"
        "[REDACTAR AQUÍ EL AVISO, POLÍTICA INTERNA, PROTOCOLO O DISPOSICIÓN OFICIAL]\n\n"
        "El cumplimiento puntual de estas medidas garantiza la seguridad, el orden operativo y la calidad en nuestro "
        "servicio. Cualquier duda respecto a la aplicación del presente comunicado deberá canalizarse directamente con el "
        "Departamento de Recursos Humanos."
    )
}

class VistaDocumentos(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        
        self.empleados_lista = [e for e in obtener_empleados() if e.get("estatus", "ACTIVO") == "ACTIVO"]
        self.mapa_empleados = {f"{e['numero_empleado']} - {e['nombre_completo']}": e for e in self.empleados_lista}

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self, text="Generador de Formatos Oficiales",
            font=ctk.CTkFont(size=20, weight="bold")
        ).grid(row=0, column=0, columnspan=2, padx=20, pady=(15, 10), sticky="w")

        # --- PANEL IZQUIERDO ---
        panel_izq = ctk.CTkFrame(self)
        panel_izq.grid(row=1, column=0, padx=(20, 10), pady=(0, 20), sticky="nsew")
        panel_izq.grid_columnconfigure(0, weight=1)
        panel_izq.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(panel_izq, text="1. Selecciona Colaborador:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=15, pady=(15, 5), sticky="w"
        )
        opciones_emp = list(self.mapa_empleados.keys()) if self.mapa_empleados else ["Sin empleados activos"]
        self.combo_empleado = ctk.CTkOptionMenu(panel_izq, values=opciones_emp, command=lambda _: self.cargar_historial())
        self.combo_empleado.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(panel_izq, text="2. Tipo de Formato:", font=ctk.CTkFont(weight="bold")).grid(
            row=2, column=0, padx=15, pady=(5, 5), sticky="w"
        )
        self.combo_tipo = ctk.CTkOptionMenu(
            panel_izq, values=list(PLANTILLAS_TEXTO.keys()), command=self.cargar_plantilla
        )
        self.combo_tipo.grid(row=3, column=0, padx=15, pady=(0, 10), sticky="ew")

        self.textbox_cuerpo = ctk.CTkTextbox(panel_izq, wrap="word", font=ctk.CTkFont(size=13))
        self.textbox_cuerpo.grid(row=4, column=0, padx=15, pady=10, sticky="nsew")

        self.btn_emitir = ctk.CTkButton(
            panel_izq, text="🖨️ Generar Formato para Firma", height=40,
            fg_color="#2563EB", hover_color="#1D4ED8", font=ctk.CTkFont(weight="bold"),
            command=self.procesar_documento
        )
        self.btn_emitir.grid(row=5, column=0, padx=15, pady=15, sticky="ew")

        # --- PANEL DERECHO ---
        panel_der = ctk.CTkFrame(self)
        panel_der.grid(row=1, column=1, padx=(10, 20), pady=(0, 20), sticky="nsew")
        panel_der.grid_columnconfigure(0, weight=1)
        panel_der.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(panel_der, text="Control de Documentos y Firmas", font=ctk.CTkFont(size=16, weight="bold")).grid(
            row=0, column=0, padx=15, pady=(15, 10), sticky="w"
        )

        self.lista_historial = ctk.CTkScrollableFrame(panel_der)
        self.lista_historial.grid(row=1, column=0, padx=10, pady=(0, 15), sticky="nsew")

        self.lbl_titulo_historial = ctk.CTkLabel(
            panel_der, text="Control de Documentos y Firmas", font=ctk.CTkFont(size=16, weight="bold")
        )
        self.lbl_titulo_historial.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="w")

        self.cargar_plantilla(self.combo_tipo.get())
        if self.mapa_empleados:
            self.cargar_historial()

    def cargar_plantilla(self, tipo_seleccionado: str):
        self.textbox_cuerpo.delete("1.0", "end")
        self.textbox_cuerpo.insert("1.0", PLANTILLAS_TEXTO.get(tipo_seleccionado, ""))
        if tipo_seleccionado == "Comunicado General":
            self.combo_empleado.configure(state="disabled")
        else:
            self.combo_empleado.configure(state="normal")
        self.cargar_historial()

    def procesar_documento(self):
        tipo = self.combo_tipo.get()
        es_comunicado = (tipo == "Comunicado General")
        empleado = None

        if not es_comunicado:
            seleccion = self.combo_empleado.get()
            if seleccion not in self.mapa_empleados:
                messagebox.showwarning("Atención", "Debes registrar al menos un empleado activo primero.")
                return
            empleado = self.mapa_empleados[seleccion]

        cuerpo = self.textbox_cuerpo.get("1.0", "end").strip()
        if not cuerpo:
            messagebox.showwarning("Texto vacío", "El contenido del documento no puede estar vacío.")
            return

        self.btn_emitir.configure(state="disabled", text="Preparando documento...")
        self.update()

        exito, ruta_temporal = generar_borrador_para_firma(
            empleado=empleado, tipo_documento=tipo, titulo_formato=tipo, cuerpo_texto=cuerpo
        )

        self.btn_emitir.configure(state="normal", text="🖨️ Generar Formato para Firma")

        if exito:
            self.cargar_historial()
            imprimir_archivo_nativo(ruta_temporal)
            messagebox.showinfo(
                "Importante - Archivo del Documento",
                "El formato se ha generado para impresión.\n\n"
                "⚠️ RECUERDA: Una vez firmado, debes escanearlo y subirlo usando el botón "
                "'📤 Subir Firmado' en el panel derecho para archivarlo oficialmente."
            )
        else:
            messagebox.showerror("Error", ruta_temporal)

    def cargar_historial(self):
        for widget in self.lista_historial.winfo_children():
            widget.destroy()

        tipo_actual = self.combo_tipo.get()
        es_comunicado = (tipo_actual == "Comunicado General")
        empleado = None

        if es_comunicado:
            self.lbl_titulo_historial.configure(text="Comunicados Generales (Toda la Clínica)")
        else:
            self.lbl_titulo_historial.configure(text="Control de Documentos del Colaborador")
            seleccion = self.combo_empleado.get()
            if seleccion not in self.mapa_empleados:
                return
            empleado = self.mapa_empleados[seleccion]

        lbl_cargando = ctk.CTkLabel(self.lista_historial, text="⏳ Cargando historial...", text_color="gray")
        lbl_cargando.pack(pady=20)

        def consultar():
            try:
                if es_comunicado:
                    res = supabase.table("historial_documentos").select("*").is_("empleado_id", "null").order("fecha_emision", desc=True).execute()
                else:
                    res = supabase.table("historial_documentos").select("*").eq("empleado_id", empleado["id"]).order("fecha_emision", desc=True).execute() # type: ignore
                return res.data
            except Exception:
                return []

        def pintar(docs: list):
            if not self.winfo_exists():
                return
            lbl_cargando.destroy()

            if not docs:
                ctk.CTkLabel(self.lista_historial, text="Sin documentos emitidos.", text_color="gray").pack(pady=20)
                return

            for doc in docs:
                card = ctk.CTkFrame(self.lista_historial, border_width=1, border_color=("#E2E8F0", "#334155"))
                card.pack(fill="x", padx=5, pady=5)
                
                fecha_corta = doc["fecha_emision"][:10]
                ruta_local = doc.get("ruta_local")
                esta_firmado = bool(ruta_local and os.path.exists(ruta_local))

                estado_tag = "✅ Archivado" if esta_firmado else "⏳ Pendiente de firma"
                color_tag = ("#059669", "#34D399") if esta_firmado else ("#D97706", "#FBBF24")

                header_card = ctk.CTkFrame(card, fg_color="transparent")
                header_card.pack(fill="x", padx=10, pady=(6, 0))
                ctk.CTkLabel(header_card, text=f"{doc['tipo_documento']} ({fecha_corta})", font=ctk.CTkFont(weight="bold")).pack(side="left")
                ctk.CTkLabel(header_card, text=estado_tag, font=ctk.CTkFont(size=11, weight="bold"), text_color=color_tag).pack(side="right")

                ctk.CTkLabel(card, text=doc["motivo_resumen"], font=ctk.CTkFont(size=11), text_color="gray", wraplength=260, justify="left").pack(anchor="w", padx=10, pady=(2, 6))
                
                botones_card = ctk.CTkFrame(card, fg_color="transparent")
                botones_card.pack(anchor="e", padx=10, pady=(0, 8))

                if esta_firmado:
                    boton_outline(
                        botones_card, text="Ver Archivo", variante="azul", height=26, width=85,
                        command=lambda r=ruta_local: abrir_ruta_nativa(r)
                    ).pack(side="left", padx=(0, 5))

                    if ruta_local.lower().endswith(".pdf"):
                        boton_outline(
                            botones_card, text="🖨️ Imprimir", variante="verde", height=26, width=85,
                            command=lambda r=ruta_local: self.imprimir_documento_historial(r)
                        ).pack(side="left")
                else:
                    boton_outline(
                        botones_card, text="📤 Subir Firmado", variante="ambar", height=26, width=120,
                        command=lambda d=doc, e=empleado: self.subir_firmado(d, e) # type: ignore
                    ).pack(side="left")

        from core.cache import ejecutar_en_hilo
        ejecutar_en_hilo(consultar, lambda datos: self.after(0, lambda: pintar(datos)))

    def subir_firmado(self, doc: dict, empleado: dict):
        ruta_archivo = filedialog.askopenfilename(
            title=f"Seleccionar {doc['tipo_documento']} firmado y escaneado",
            filetypes=[("PDF e Imágenes", "*.pdf *.png *.jpg *.jpeg"), ("Todos los archivos", "*.*")]
        )
        if not ruta_archivo:
            return

        ok, msg = archivar_documento_firmado(doc["id"], empleado, doc["tipo_documento"], ruta_archivo)
        if ok:
            messagebox.showinfo("Archivado", msg)
            self.cargar_historial()
        else:
            messagebox.showerror("Error", msg)

    def imprimir_documento_historial(self, ruta_local: str):
        exito, msg = imprimir_archivo_nativo(ruta_local)
        if not exito:
            messagebox.showwarning("Impresión", msg)