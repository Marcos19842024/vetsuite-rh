import calendar
import customtkinter as ctk
from datetime import datetime, date

MESES_ES = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
]

class SelectorFecha(ctk.CTkFrame):
    """Selector de fecha 100% CustomTkinter: sin tkcalendar, sin pantallazos en macOS."""
    def __init__(self, master, fecha_inicial: date | None = None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.fecha_actual = fecha_inicial or datetime.now().date()
        self.grid_columnconfigure(0, weight=1)

        self.btn_fecha = ctk.CTkButton(
            self,
            text=f"📅  {self.fecha_actual.strftime('%Y-%m-%d')}",
            fg_color="transparent",
            border_width=1.5, # type: ignore
            border_color="#2563EB",
            text_color=("#1E293B", "#F8FAFC"),
            hover_color=("#EFF6FF", "#1E3A8A"),
            height=32,
            command=self.abrir_calendario
        )
        self.btn_fecha.grid(row=0, column=0, sticky="ew")

    def abrir_calendario(self):
        ventana = ctk.CTkToplevel(self)
        ventana.title("Fecha")
        ventana.geometry("290x310")
        ventana.resizable(False, False)
        ventana.transient(self.winfo_toplevel())
        ventana.grab_set()

        # Posicionar justo debajo del botón sin parpadeos
        x = self.winfo_rootx()
        y = self.winfo_rooty() + 36
        ventana.geometry(f"+{x}+{y}")

        self.anio_vista = self.fecha_actual.year
        self.mes_vista = self.fecha_actual.month

        # Cabecera Mes / Año y flechas
        header = ctk.CTkFrame(ventana, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkButton(
            header, text="◀", width=32, height=28,
            fg_color="transparent", border_width=1, border_color="#64748B",
            text_color=("#1E293B", "#F8FAFC"),
            command=lambda: cambiar_mes(-1)
        ).pack(side="left")

        lbl_mes = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=14, weight="bold"))
        lbl_mes.pack(side="left", expand=True)

        ctk.CTkButton(
            header, text="▶", width=32, height=28,
            fg_color="transparent", border_width=1, border_color="#64748B",
            text_color=("#1E293B", "#F8FAFC"),
            command=lambda: cambiar_mes(1)
        ).pack(side="right")

        # Cuadrícula de días
        grid_dias = ctk.CTkFrame(ventana, fg_color="transparent")
        grid_dias.pack(fill="both", expand=True, padx=12, pady=4)
        for c in range(7):
            grid_dias.grid_columnconfigure(c, weight=1)

        def seleccionar_dia(dia: int):
            self.fecha_actual = date(self.anio_vista, self.mes_vista, dia)
            self.btn_fecha.configure(text=f"📅  {self.fecha_actual.strftime('%Y-%m-%d')}")
            ventana.destroy()

        def cambiar_mes(delta: int):
            self.mes_vista += delta
            if self.mes_vista > 12:
                self.mes_vista = 1
                self.anio_vista += 1
            elif self.mes_vista < 1:
                self.mes_vista = 12
                self.anio_vista -= 1
            dibujar_mes()

        def dibujar_mes():
            for w in grid_dias.winfo_children():
                w.destroy()

            lbl_mes.configure(text=f"{MESES_ES[self.mes_vista]} {self.anio_vista}")

            # Encabezados de días de la semana
            for idx, d_nom in enumerate(["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"]):
                ctk.CTkLabel(
                    grid_dias, text=d_nom, font=ctk.CTkFont(size=11, weight="bold"), text_color="gray"
                ).grid(row=0, column=idx, pady=(0, 4))

            matriz = calendar.monthcalendar(self.anio_vista, self.mes_vista)
            for r, semana in enumerate(matriz, start=1):
                for c, dia in enumerate(semana):
                    if dia == 0:
                        continue
                    es_seleccionado = (
                        dia == self.fecha_actual.day
                        and self.mes_vista == self.fecha_actual.month
                        and self.anio_vista == self.fecha_actual.year
                    )
                    btn = ctk.CTkButton(
                        grid_dias,
                        text=str(dia),
                        width=32,
                        height=30,
                        corner_radius=6,
                        font=ctk.CTkFont(size=12, weight="bold" if es_seleccionado else "normal"),
                        fg_color="#2563EB" if es_seleccionado else "transparent",
                        text_color="#FFFFFF" if es_seleccionado else ("#1E293B", "#E2E8F0"),
                        hover_color="#1D4ED8" if es_seleccionado else ("#E2E8F0", "#334155"),
                        command=lambda d=dia: seleccionar_dia(d)
                    )
                    btn.grid(row=r, column=c, padx=2, pady=2)

        dibujar_mes()

    def get_date(self) -> date:
        return self.fecha_actual

    def set_date(self, nueva_fecha: date):
        self.fecha_actual = nueva_fecha
        self.btn_fecha.configure(text=f"📅  {nueva_fecha.strftime('%Y-%m-%d')}")