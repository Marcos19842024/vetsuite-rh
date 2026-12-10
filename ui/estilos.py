import customtkinter as ctk

# Diccionario de colores para botones Outline: (Borde, Texto Claro/Oscuro, Hover Claro/Oscuro)
COLORES_OUTLINE = {
    "azul": ("#2563EB", ("#2563EB", "#60A5FA"), ("#EFF6FF", "#1E3A8A")),
    "verde": ("#059669", ("#059669", "#34D399"), ("#ECFDF5", "#064E3B")),
    "ambar": ("#D97706", ("#D97706", "#FBBF24"), ("#FFFBEB", "#78350F")),
    "rojo": ("#DC2626", ("#DC2626", "#F87171"), ("#FEF2F2", "#7F1D1D")),
    "gris": ("#64748B", ("#475569", "#CBD5E1"), ("#F1F5F9", "#334155")),
}

def boton_outline(master, text: str, command, variante: str = "azul", **kwargs) -> ctk.CTkButton:
    """Devuelve un CTkButton con estilo outline adaptado a modo Claro y Oscuro."""
    borde, texto, hover = COLORES_OUTLINE.get(variante, COLORES_OUTLINE["azul"])
    return ctk.CTkButton(
        master,
        text=text,
        command=command,
        fg_color="transparent",
        border_width=1.5, # type: ignore
        border_color=borde,
        text_color=texto,
        hover_color=hover,
        **kwargs
    )