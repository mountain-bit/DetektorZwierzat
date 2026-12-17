import os
from tkinter import messagebox

import customtkinter as ctk
import torch
from static_ffmpeg import add_paths

from core import discover_detector_models
from ui.analysis_tab import AnalysisTab
from ui.batch_tab import BatchTab
from ui.player_view import PlayerView
from ui.theme import COLORS, font

add_paths()


def _detect_hardware_label() -> str:
    if torch.cuda.is_available():
        name = torch.cuda.get_device_name(0).replace("NVIDIA GeForce ", "")
        return f"GPU: {name}"
    return "Tryb: CPU"


class VideoPlayerApp:
    VIDEO_EXTENSIONS = (".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm")

    def __init__(self, root: ctk.CTk):
        self.root = root
        self.root.title("Detektor Zwierząt")
        self.root.geometry("1280x820")
        self.root.minsize(1060, 700)
        self.root.configure(fg_color=COLORS["bg"])

        self.video_extensions = self.VIDEO_EXTENSIONS
        self.active_section = "batch"
        self.nav_buttons = {}
        self.nav_indicators = {}
        self.views = {}

        self._build_layout()
        self.show_section("batch")

    def _build_layout(self) -> None:
        self.root.grid_columnconfigure(0, weight=0, minsize=215)
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        # Persistent left sidebar
        sidebar = ctk.CTkFrame(self.root, fg_color=COLORS["sidebar"], corner_radius=0, width=215)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 24))
        ctk.CTkLabel(
            brand, text="Detektor Zwierząt", font=font(17, "bold"),
            text_color=COLORS["text"], anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand, text="Monitoring karmnika", font=font(11),
            text_color=COLORS["accent"], anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkFrame(sidebar, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=16, pady=(0, 14))

        nav_items = (
            ("batch", "Analiza wsadowa"),
            ("analysis", "Statystyki i klipy"),
            ("player", "Odtwarzacz"),
        )
        for key, label in nav_items:
            row = ctk.CTkFrame(sidebar, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=3)

            indicator = ctk.CTkFrame(row, width=4, height=34, corner_radius=2, fg_color="transparent")
            indicator.pack(side="left", padx=(0, 6))

            btn = ctk.CTkButton(
                row,
                text=label,
                anchor="w",
                height=38,
                corner_radius=8,
                font=font(13),
                fg_color="transparent",
                hover_color=COLORS["card_alt"],
                text_color=COLORS["text_soft"],
                command=lambda k=key: self.show_section(k),
            )
            btn.pack(side="left", fill="x", expand=True)
            self.nav_buttons[key] = btn
            self.nav_indicators[key] = indicator

        # Bottom hardware info pill
        footer = ctk.CTkFrame(sidebar, fg_color=COLORS["card"], corner_radius=10, border_width=1, border_color=COLORS["border"])
        footer.pack(side="bottom", fill="x", padx=14, pady=16)

        ctk.CTkLabel(footer, text="Akceleracja", font=font(10), text_color=COLORS["text_dim"], anchor="w").pack(
            anchor="w", padx=12, pady=(8, 0)
        )
        ctk.CTkLabel(
            footer, text=_detect_hardware_label(), font=font(11, "bold"),
            text_color=COLORS["accent"] if torch.cuda.is_available() else COLORS["text_soft"],
            anchor="w",
        ).pack(anchor="w", padx=12, pady=(2, 8))

        # Main workspace container
        self.workspace = ctk.CTkFrame(self.root, fg_color=COLORS["bg"], corner_radius=0)
        self.workspace.grid(row=0, column=1, sticky="nsew")
        self.workspace.grid_rowconfigure(0, weight=1)
        self.workspace.grid_columnconfigure(0, weight=1)

        self.player_module = PlayerView(self.workspace, self)
        self.batch_module = BatchTab(self.workspace, self)
        self.analysis_module = AnalysisTab(self.workspace, self)

        self.views = {
            "player": self.player_module,
            "batch": self.batch_module,
            "analysis": self.analysis_module,
        }
        for view in self.views.values():
            view.grid(row=0, column=0, sticky="nsew")

    def show_section(self, key: str) -> None:
        if key not in self.views:
            return
        self.active_section = key
        self.views[key].tkraise()

        for k, btn in self.nav_buttons.items():
            active = k == key
            btn.configure(
                fg_color=COLORS["card"] if active else "transparent",
                text_color="#ffffff" if active else COLORS["text_muted"],
                font=font(13, "bold" if active else "normal"),
            )
            self.nav_indicators[k].configure(fg_color=COLORS["accent"] if active else "transparent")

        if key == "analysis":
            self.analysis_module.refresh_current_view()

    def get_available_models(self):
        return discover_detector_models()

    def open_and_play_video(self, path: str) -> None:
        if not path or not os.path.exists(path):
            messagebox.showwarning("Uwaga", f"Plik wideo nie istnieje:\n{path}")
            return
        self.show_section("player")
        self.player_module.load_video(path)
        if self.player_module.video and self.player_module.video.paused:
            self.player_module.toggle_play()

    def on_closing(self) -> None:
        self.player_module.shutdown()
        self.root.destroy()
