import os
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk
import torch
from static_ffmpeg import add_paths

from core import discover_detector_models
from i18n import i18n, t
from ui.analysis_tab import AnalysisTab
from ui.batch_tab import BatchTab
from ui.player_view import PlayerView
from ui.theme import COLORS, font

add_paths()


def _detect_hardware_label() -> str:
    if torch.cuda.is_available():
        name = torch.cuda.get_device_name(0).replace("NVIDIA GeForce ", "")
        return t("app.hw_gpu", name=name)
    return t("app.hw_cpu")


class VideoPlayerApp:
    VIDEO_EXTENSIONS = (".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm")

    def __init__(self, root: ctk.CTk):
        self.root = root
        self.root.title(t("app.title"))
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
        i18n.subscribe(self.update_texts)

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
        self.lbl_brand_title = ctk.CTkLabel(
            brand, text=t("app.title"), font=font(17, "bold"),
            text_color=COLORS["text"], anchor="w",
        )
        self.lbl_brand_title.pack(anchor="w")
        self.lbl_brand_sub = ctk.CTkLabel(
            brand, text=t("app.brand_subtitle"), font=font(11),
            text_color=COLORS["accent"], anchor="w",
        )
        self.lbl_brand_sub.pack(anchor="w", pady=(2, 0))

        ctk.CTkFrame(sidebar, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=16, pady=(0, 14))

        self._nav_keys = (
            ("batch", "app.nav.batch"),
            ("analysis", "app.nav.analysis"),
            ("player", "app.nav.player"),
        )
        for key, tkey in self._nav_keys:
            row = ctk.CTkFrame(sidebar, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=3)

            indicator = ctk.CTkFrame(row, width=4, height=34, corner_radius=2, fg_color="transparent")
            indicator.pack(side="left", padx=(0, 6))

            btn = ctk.CTkButton(
                row,
                text=t(tkey),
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
        footer.pack(side="bottom", fill="x", padx=14, pady=(8, 16))

        self.lbl_accel = ctk.CTkLabel(footer, text=t("app.acceleration"), font=font(10), text_color=COLORS["text_dim"], anchor="w")
        self.lbl_accel.pack(anchor="w", padx=12, pady=(8, 0))
        self.lbl_hw = ctk.CTkLabel(
            footer, text=_detect_hardware_label(), font=font(11, "bold"),
            text_color=COLORS["accent"] if torch.cuda.is_available() else COLORS["text_soft"],
            anchor="w",
        )
        self.lbl_hw.pack(anchor="w", padx=12, pady=(2, 8))

        # Language switcher card above hardware pill
        lang_card = ctk.CTkFrame(sidebar, fg_color=COLORS["card"], corner_radius=10, border_width=1, border_color=COLORS["border"])
        lang_card.pack(side="bottom", fill="x", padx=14, pady=(0, 6))

        self.lbl_language = ctk.CTkLabel(lang_card, text=t("app.language"), font=font(10), text_color=COLORS["text_dim"], anchor="w")
        self.lbl_language.pack(anchor="w", padx=12, pady=(8, 4))

        self._lang_code_by_name = {name: code for code, name in i18n.get_available_languages()}
        lang_names = list(self._lang_code_by_name.keys()) or [i18n.get_language_name()]
        self.lang_var = tk.StringVar(value=i18n.get_language_name())
        self.lang_menu = ctk.CTkOptionMenu(
            lang_card,
            variable=self.lang_var,
            values=lang_names,
            command=self._on_language_change,
            fg_color=COLORS["input"],
            button_color=COLORS["neutral"],
            button_hover_color=COLORS["neutral_hover"],
            dropdown_fg_color=COLORS["card"],
            dropdown_hover_color=COLORS["neutral"],
            text_color=COLORS["text"],
            font=font(11),
            height=28,
        )
        self.lang_menu.pack(fill="x", padx=10, pady=(0, 10))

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

    def _on_language_change(self, selected_name: str) -> None:
        code = self._lang_code_by_name.get(selected_name)
        if code:
            i18n.set_language(code)

    def update_texts(self) -> None:
        self.root.title(t("app.title"))
        self.lbl_brand_title.configure(text=t("app.title"))
        self.lbl_brand_sub.configure(text=t("app.brand_subtitle"))
        for key, tkey in self._nav_keys:
            self.nav_buttons[key].configure(text=t(tkey))
        self.lbl_language.configure(text=t("app.language"))
        self.lbl_accel.configure(text=t("app.acceleration"))
        self.lbl_hw.configure(text=_detect_hardware_label())

    def get_available_models(self):
        return discover_detector_models()

    def open_and_play_video(self, path: str) -> None:
        if not path or not os.path.exists(path):
            messagebox.showwarning(t("common.warning"), t("app.video_not_found", path=path))
            return
        self.show_section("player")
        self.player_module.load_video(path)
        if self.player_module.video and self.player_module.video.paused:
            self.player_module.toggle_play()

    def on_closing(self) -> None:
        i18n.unsubscribe(self.update_texts)
        i18n.unsubscribe(self.batch_module.update_texts)
        i18n.unsubscribe(self.analysis_module.update_texts)
        i18n.unsubscribe(self.player_module.update_texts)
        self.player_module.shutdown()
        self.root.destroy()
