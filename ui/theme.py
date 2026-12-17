from tkinter import ttk
import customtkinter as ctk
import matplotlib as mpl

COLORS = {
    "bg": "#0f1419",
    "sidebar": "#141b22",
    "card": "#1a232c",
    "card_alt": "#1f2a35",
    "input": "#11181f",
    "border": "#26323f",
    "accent": "#2da46e",
    "accent_hover": "#248b5c",
    "blue": "#3b82f6",
    "blue_hover": "#2563eb",
    "amber": "#d97706",
    "amber_hover": "#b45309",
    "danger": "#c94141",
    "danger_hover": "#a83232",
    "neutral": "#25313e",
    "neutral_hover": "#314050",
    "purple": "#8b5cf6",
    "text": "#edf2f7",
    "text_soft": "#cbd5e1",
    "text_muted": "#8fa1b3",
    "text_dim": "#64748b",
}

CHART_PALETTE = [
    "#2da46e",
    "#3b82f6",
    "#f59e0b",
    "#8b5cf6",
    "#ec4899",
    "#14b8a6",
    "#f97316",
    "#06b6d4",
    "#a855f7",
    "#84cc16",
]

FONT_FAMILY = "Segoe UI"


def font(size: int = 12, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)


def configure_appearance() -> None:
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("green")

    mpl.rcParams["font.family"] = "sans-serif"
    mpl.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
    mpl.rcParams["axes.edgecolor"] = COLORS["border"]
    mpl.rcParams["axes.labelcolor"] = COLORS["text_soft"]
    mpl.rcParams["xtick.color"] = COLORS["text_muted"]
    mpl.rcParams["ytick.color"] = COLORS["text_muted"]


def configure_ttk_styles(root) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        "App.Treeview",
        background=COLORS["input"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["input"],
        borderwidth=0,
        rowheight=30,
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "App.Treeview.Heading",
        background=COLORS["card_alt"],
        foreground=COLORS["text_soft"],
        borderwidth=0,
        relief="flat",
        padding=(8, 6),
        font=(FONT_FAMILY, 10, "bold"),
    )
    style.map(
        "App.Treeview",
        background=[("selected", COLORS["accent"])],
        foreground=[("selected", "#ffffff")],
    )
    style.map(
        "App.Treeview.Heading",
        background=[("active", COLORS["neutral"])],
    )
    style.layout("App.Treeview", [("App.Treeview.treearea", {"sticky": "nswe"})])


def make_card(parent, **kwargs) -> ctk.CTkFrame:
    defaults = {
        "fg_color": COLORS["card"],
        "corner_radius": 12,
        "border_width": 1,
        "border_color": COLORS["border"],
    }
    defaults.update(kwargs)
    return ctk.CTkFrame(parent, **defaults)


def make_primary_button(parent, text: str, command, **kwargs) -> ctk.CTkButton:
    defaults = {
        "fg_color": COLORS["accent"],
        "hover_color": COLORS["accent_hover"],
        "text_color": "#ffffff",
        "corner_radius": 8,
        "height": 36,
        "font": font(12, "bold"),
    }
    defaults.update(kwargs)
    return ctk.CTkButton(parent, text=text, command=command, **defaults)


def make_secondary_button(parent, text: str, command, **kwargs) -> ctk.CTkButton:
    defaults = {
        "fg_color": COLORS["neutral"],
        "hover_color": COLORS["neutral_hover"],
        "text_color": COLORS["text"],
        "corner_radius": 8,
        "height": 34,
        "font": font(12),
    }
    defaults.update(kwargs)
    return ctk.CTkButton(parent, text=text, command=command, **defaults)


def make_danger_button(parent, text: str, command, **kwargs) -> ctk.CTkButton:
    defaults = {
        "fg_color": COLORS["danger"],
        "hover_color": COLORS["danger_hover"],
        "text_color": "#ffffff",
        "corner_radius": 8,
        "height": 36,
        "font": font(12, "bold"),
    }
    defaults.update(kwargs)
    return ctk.CTkButton(parent, text=text, command=command, **defaults)


def make_switch(parent, text: str, variable) -> ctk.CTkSwitch:
    return ctk.CTkSwitch(
        parent,
        text=text,
        variable=variable,
        font=font(12),
        text_color=COLORS["text_soft"],
        progress_color=COLORS["accent"],
        button_color="#edf2f7",
        button_hover_color="#ffffff",
        fg_color=COLORS["neutral"],
    )


def style_chart_axes(ax, grid_axis: str = "y") -> None:
    ax.set_facecolor(COLORS["card"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(COLORS["border"])
    ax.spines["bottom"].set_color(COLORS["border"])
    ax.tick_params(colors=COLORS["text_muted"], labelsize=9, length=0)
    if grid_axis:
        ax.grid(axis=grid_axis, linestyle="--", alpha=0.28, color=COLORS["text_dim"])
        ax.set_axisbelow(True)
