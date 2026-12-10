import threading
import customtkinter as ctk
from core.supabase_sync import supabase
from modules.gestor_documentos import limpiar_borradores_temporales
from modules.roles_festivos import verificar_proximos_festivos
from ui.view_expedientes import VistaExpedientes
from ui.view_banco_horas import VistaBancoHoras
from ui.view_roles import VistaRoles
from ui.view_documentos import VistaDocumentos

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

PALETA = {
    "fondo_app": ("#F1F5F9", "#0F172A"),
    "sidebar": ("#1E293B", "#1E293B"),
    "tarjeta": ("#FFFFFF", "#1E293B"),
    "borde": ("#E2E8F0", "#334155"),
}

class AppRH(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VetSuite RH")
        self.geometry("1320x740")
        self.configure(fg_color=PALETA["fondo_app"])

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- MENÚ LATERAL ---
        self.sidebar = ctk.CTkFrame(self, width=235, corner_radius=0, fg_color=PALETA["sidebar"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(7, weight=1)
        
        ctk.CTkLabel(
            self.sidebar, text="VetSuite RH",
            font=ctk.CTkFont(size=24, weight="bold"), text_color="#FFFFFF"
        ).grid(row=0, column=0, pady=(25, 4), padx=20, sticky="w")

        self.estado_conexion = ctk.CTkLabel(
            self.sidebar, text="Conectando...",
            font=ctk.CTkFont(size=11), text_color="#94A3B8"
        )
        self.estado_conexion.grid(row=1, column=0, pady=(0, 22), padx=20, sticky="w")

        # Botones de navegación Outline
        self.botones_nav = {}
        opciones_menu = [
            ("👥  Expedientes", "Expedientes"),
            ("⏱️  Banco de Horas", "Banco de Horas"),
            ("📅  Roles y Festivos", "Roles y Festivos"),
            ("📄  Generar Formatos", "Generar Formatos"),
        ]

        for idx, (etiqueta, clave) in enumerate(opciones_menu, start=2):
            btn = ctk.CTkButton(
                self.sidebar,
                text=etiqueta,
                height=40,
                corner_radius=8,
                anchor="w",
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color="transparent",
                border_width=1,
                border_color="#334155",
                text_color="#CBD5E1",
                hover_color="#0F172A",
                command=lambda k=clave: self.cambiar_vista(k)
            )
            btn.grid(row=idx, column=0, pady=5, padx=16, sticky="ew")
            self.botones_nav[clave] = btn

        # --- SELECTOR DE TEMA ---
        tema_frame = ctk.CTkFrame(self.sidebar, fg_color="#0F172A", corner_radius=10)
        tema_frame.grid(row=8, column=0, padx=16, pady=20, sticky="ew")

        ctk.CTkLabel(
            tema_frame, text="Tema de interfaz",
            font=ctk.CTkFont(size=11), text_color="#94A3B8"
        ).pack(anchor="w", padx=12, pady=(8, 4))
        
        self.selector_tema = ctk.CTkSegmentedButton(
            tema_frame,
            values=["☀️ Claro", "🌙 Oscuro"],
            selected_color="#2563EB",
            selected_hover_color="#1D4ED8",
            unselected_color="#1E293B",
            text_color="#FFFFFF",
            command=self.cambiar_apariencia
        )
        self.selector_tema.set("☀️ Claro")
        self.selector_tema.pack(fill="x", padx=10, pady=(0, 10))

        # --- CONTENEDOR PRINCIPAL ---
        self.contenedor = ctk.CTkFrame(
            self,
            corner_radius=14,
            fg_color=PALETA["tarjeta"],
            border_width=1,
            border_color=PALETA["borde"]
        )
        self.contenedor.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.contenedor.grid_columnconfigure(0, weight=1)
        self.contenedor.grid_rowconfigure(0, weight=1)

        self.verificar_supabase()
        limpiar_borradores_temporales()
        verificar_proximos_festivos(dias_anticipacion=10)
        threading.Thread(target=self._tareas_inicio_segundo_plano, daemon=True).start()
        self.cambiar_vista("Expedientes")

    def _tareas_inicio_segundo_plano(self):
        self.verificar_supabase()
        verificar_proximos_festivos(dias_anticipacion=10)
        limpiar_borradores_temporales()

    def cambiar_apariencia(self, seleccion: str):
        ctk.set_appearance_mode("Light" if "Claro" in seleccion else "Dark")

    def verificar_supabase(self):
        try:
            supabase.table("empleados").select("id").limit(1).execute()
            self.estado_conexion.configure(text="🟢 VetSuite Cloud Activo", text_color="#34D399")
        except Exception:
            self.estado_conexion.configure(text="🔴 Sin conexión a Supabase", text_color="#F87171")

    def cambiar_vista(self, nombre_vista):
        for clave, btn in self.botones_nav.items():
            if clave == nombre_vista:
                btn.configure(border_width=2, border_color="#3B82F6", text_color="#60A5FA")
            else:
                btn.configure(border_width=1, border_color="#334155", text_color="#CBD5E1")

        for widget in self.contenedor.winfo_children():
            widget.destroy()

        vistas = {
            "Expedientes": VistaExpedientes,
            "Banco de Horas": VistaBancoHoras,
            "Roles y Festivos": VistaRoles,
            "Generar Formatos": VistaDocumentos,
        }
        clase_vista = vistas.get(nombre_vista)
        if clase_vista:
            vista = clase_vista(self.contenedor, fg_color="transparent")
            vista.grid(row=0, column=0, sticky="nsew")

if __name__ == "__main__":
    app = AppRH()
    app.mainloop()