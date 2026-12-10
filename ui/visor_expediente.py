import os
import shutil
import customtkinter as ctk
from tkinter import filedialog, messagebox
from datetime import datetime
from core.sistema_os import abrir_ruta_nativa, imprimir_archivo_nativo
from modules.expedientes import crear_carpeta_local
from modules.gestor_documentos import limpiar_nombre_archivo
from core.supabase_sync import supabase, subir_pdf_expediente, lanzar_notificacion
from ui.estilos import boton_outline

class VisorExpedienteModal(ctk.CTkToplevel):
    def __init__(self, master, empleado: dict):
        super().__init__(master)
        self.empleado = empleado
        self.carpeta_local = crear_carpeta_local(empleado["numero_empleado"], empleado["nombre_completo"])

        self.title(f"Expediente Digital - {empleado['nombre_completo']}")
        self.geometry("760x500")
        self.resizable(True, True)
        self.transient(master.winfo_toplevel())
        self.grab_set()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # --- ENCABEZADO ---
        header = ctk.CTkFrame(self, fg_color=("#F1F5F9", "#1E293B"), corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        info_box = ctk.CTkFrame(header, fg_color="transparent")
        info_box.grid(row=0, column=0, padx=20, pady=14, sticky="w")

        ctk.CTkLabel(
            info_box,
            text=f"📁 [{empleado['numero_empleado']}] {empleado['nombre_completo']}",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(anchor="w")

        ctk.CTkLabel(
            info_box,
            text=f"{empleado['puesto']}  •  Área: {empleado['area']}  •  Ingreso: {empleado['fecha_ingreso']}",
            font=ctk.CTkFont(size=12), text_color="gray"
        ).pack(anchor="w")

        # Botones de acción superior (Adjuntar archivo y Abrir en Finder)
        acciones_top = ctk.CTkFrame(header, fg_color="transparent")
        acciones_top.grid(row=0, column=1, padx=20, pady=14, sticky="e")

        boton_outline(
            acciones_top, text="Abrir en Finder", variante="gris", width=115, height=32,
            command=lambda: abrir_ruta_nativa(self.carpeta_local)
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            acciones_top, text="+ Adjuntar Archivo", height=32,
            fg_color="#2563EB", hover_color="#1D4ED8", font=ctk.CTkFont(weight="bold"),
            command=self.adjuntar_archivo_externo
        ).pack(side="left")

        # --- LISTA DE ARCHIVOS DEL EXPEDIENTE ---
        self.lista_docs = ctk.CTkScrollableFrame(
            self, label_text="Documentos Archivados (Sincronizados con vetsuite-web)"
        )
        self.lista_docs.grid(row=1, column=0, padx=20, pady=15, sticky="nsew")

        self.cargar_documentos()

    def adjuntar_archivo_externo(self):
        """Permite seleccionar un PDF o imagen de la Mac, guardarlo en el expediente y subirlo a Supabase."""
        ruta_origen = filedialog.askopenfilename(
            title="Seleccionar documento para el expediente",
            filetypes=[("Documentos PDF e Imágenes", "*.pdf *.png *.jpg *.jpeg"), ("Todos los archivos", "*.*")]
        )
        if not ruta_origen:
            return

        # Pedir etiqueta o tipo de documento (ej. Contrato, INE, Certificado Médico)
        dialogo_tipo = ctk.CTkInputDialog(
            text="¿Qué tipo de documento es? (Ej. Contrato Firmado, INE, Certificado Médico):",
            title="Clasificar Documento"
        )
        tipo_doc = dialogo_tipo.get_input()
        if not tipo_doc or not tipo_doc.strip():
            return

        try:
            ext = os.path.splitext(ruta_origen)[1].lower()
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nombre_limpio = f"{limpiar_nombre_archivo(tipo_doc)}_{timestamp}{ext}"
            ruta_destino = os.path.join(self.carpeta_local, nombre_limpio)

            # 1. Copiar a la carpeta del expediente local
            shutil.copy2(ruta_origen, ruta_destino)

            # 2. Subir a Supabase Storage
            url_nube = subir_pdf_expediente(ruta_destino, self.empleado["numero_empleado"])

            # 3. Registrar en historial_documentos para que vetsuite-web lo vea
            supabase.table("historial_documentos").insert({
                "empleado_id": self.empleado["id"],
                "tipo_documento": tipo_doc.strip(),
                "motivo_resumen": f"Archivo adjuntado manualmente ({os.path.basename(ruta_origen)})",
                "ruta_local": ruta_destino,
                "url_supabase_storage": url_nube
            }).execute()

            lanzar_notificacion("Archivo Adjuntado", f"{tipo_doc} guardado en el expediente.")
            self.cargar_documentos()
        except Exception as e:
            messagebox.showerror("Error al adjuntar", f"No se pudo guardar el archivo:\n{e}", parent=self)

    def eliminar_documento(self, doc: dict):
        if not messagebox.askyesno(
            "Eliminar documento",
            f"¿Eliminar '{doc['tipo_documento']}' del expediente local y de Supabase?",
            parent=self
        ):
            return

        try:
            # 1. Borrar registro de la tabla en Supabase
            supabase.table("historial_documentos").delete().eq("id", doc["id"]).execute()

            # 2. Borrar archivo físico local si existe
            ruta_local = doc.get("ruta_local")
            if ruta_local and os.path.exists(ruta_local):
                os.remove(ruta_local)

            # 3. Borrar archivo del bucket de Supabase Storage
            if ruta_local:
                nombre_arch = os.path.basename(ruta_local)
                carpeta_nube = limpiar_nombre_archivo(self.empleado["numero_empleado"])
                supabase.storage.from_("expedientes").remove([f"{carpeta_nube}/{nombre_arch}"])

            self.cargar_documentos()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo eliminar completamente: {e}", parent=self)

    def cargar_documentos(self):
        for w in self.lista_docs.winfo_children():
            w.destroy()

        try:
            res = (
                supabase.table("historial_documentos")
                .select("*")
                .eq("empleado_id", self.empleado["id"])
                .order("fecha_emision", desc=True)
                .execute()
            )
            docs = res.data
        except Exception:
            docs = []

        if not docs:
            ctk.CTkLabel(
                self.lista_docs,
                text="Este colaborador aún no tiene documentos en su expediente.\nUsa '+ Adjuntar Archivo' o emite un formato desde 'Generar Formatos'.",
                text_color="gray"
            ).pack(pady=40)
            return

        for doc in docs:
            card = ctk.CTkFrame(self.lista_docs, border_width=1, border_color=("#E2E8F0", "#334155"))
            card.pack(fill="x", padx=6, pady=5)
            card.grid_columnconfigure(0, weight=1)

            # Columna izquierda: Título, fecha y descripción
            info = ctk.CTkFrame(card, fg_color="transparent")
            info.grid(row=0, column=0, padx=12, pady=8, sticky="w")

            fecha_str = doc["fecha_emision"][:10] # type: ignore
            ctk.CTkLabel(
                info, text=f"📄 {doc['tipo_documento']}  •  {fecha_str}", # type: ignore
                font=ctk.CTkFont(size=13, weight="bold")
            ).pack(anchor="w")

            ctk.CTkLabel(
                info, text=doc.get("motivo_resumen", ""), # type: ignore
                font=ctk.CTkFont(size=11), text_color="gray", wraplength=380, justify="left"
            ).pack(anchor="w", pady=(2, 0))

            # Columna derecha: Botones Outline (Ver, Imprimir, Eliminar)
            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.grid(row=0, column=1, padx=12, pady=8, sticky="e")

            ruta_local = doc.get("ruta_local", "") # type: ignore
            existe_local = ruta_local and os.path.exists(ruta_local) # type: ignore

            if existe_local:
                boton_outline(
                    btns, text="Abrir", variante="azul", width=65, height=28,
                    command=lambda r=ruta_local: abrir_ruta_nativa(r)
                ).pack(side="left", padx=3)

                if ruta_local.lower().endswith(".pdf"):
                    boton_outline(
                        btns, text="🖨️ Imprimir", variante="verde", width=85, height=28,
                        command=lambda r=ruta_local: imprimir_archivo_nativo(r)
                    ).pack(side="left", padx=3)

            boton_outline(
                btns, text="🗑️", variante="rojo", width=36, height=28,
                command=lambda d=doc: self.eliminar_documento(d) # type: ignore
            ).pack(side="left", padx=(3, 0))