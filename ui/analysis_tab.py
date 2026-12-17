import os
from tkinter import filedialog, messagebox

import customtkinter as ctk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from ui.analysis_views import (
    build_clips_view,
    build_daily_view,
    build_files_view,
    build_heatmap_view,
    build_monthly_view,
    build_ranking_view,
)
from ui.theme import COLORS, font, make_secondary_button


class AnalysisTab(ctk.CTkFrame):
    VIEWS = (
        ("ranking", "Ranking", build_ranking_view, True),
        ("daily", "Dzienna", build_daily_view, True),
        ("monthly", "Miesięczna", build_monthly_view, True),
        ("heatmap", "Heatmapa", build_heatmap_view, True),
        ("clips", "Klipy i zdjęcia", build_clips_view, False),
        ("files", "Pliki JSON", build_files_view, False),
    )

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLORS["bg"])
        self.app = app
        self.results_dir = "batch_results"
        self.current_view = "ranking"
        self.current_figure = None

        self._label_to_key = {label: key for key, label, _, _ in self.VIEWS}
        self._key_to_label = {key: label for key, label, _, _ in self.VIEWS}
        self._builders = {key: fn for key, _, fn, _ in self.VIEWS}
        self._chart_views = {key for key, _, _, is_chart in self.VIEWS if is_chart}

        self._build_ui()
        self.switch_view("ranking")

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 12))

        left_h = ctk.CTkFrame(header, fg_color="transparent")
        left_h.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(left_h, text="Statystyki i klipy", font=font(20, "bold"), text_color=COLORS["text"]).pack(anchor="w")
        self.lbl_folder = ctk.CTkLabel(
            left_h, text=f"Folder wyników: {os.path.abspath(self.results_dir)}",
            font=font(11), text_color=COLORS["text_muted"], anchor="w",
        )
        self.lbl_folder.pack(anchor="w", pady=(2, 0))

        self.btn_save_png = make_secondary_button(header, "Zapisz wykres PNG", self.save_current_chart, width=136, height=34)
        self.btn_save_png.pack(side="right", padx=(8, 0))

        make_secondary_button(header, "Odśwież", self.refresh_current_view, width=90, height=34).pack(side="right", padx=(8, 0))
        make_secondary_button(header, "Zmień folder", self.choose_results_dir, width=110, height=34).pack(side="right")

        # Segmented navigation bar
        seg_wrap = ctk.CTkFrame(self, fg_color="transparent")
        seg_wrap.pack(fill="x", padx=24, pady=(0, 14))

        self.segmented = ctk.CTkSegmentedButton(
            seg_wrap,
            values=[label for _, label, _, _ in self.VIEWS],
            command=self._on_segment_click,
            fg_color=COLORS["card"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["card"],
            unselected_hover_color=COLORS["card_alt"],
            text_color=COLORS["text"],
            font=font(12, "bold"),
            height=36,
            corner_radius=10,
        )
        self.segmented.pack(anchor="w")
        self.segmented.set(self._key_to_label["ranking"])

        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=24, pady=(0, 20))

    def _on_segment_click(self, label: str) -> None:
        key = self._label_to_key.get(label)
        if key:
            self.switch_view(key)

    def switch_view(self, view_key: str) -> None:
        if view_key not in self._builders:
            return
        self.current_view = view_key
        self.segmented.set(self._key_to_label[view_key])
        self.btn_save_png.configure(state="normal" if view_key in self._chart_views else "disabled")
        self._clear_content()
        self._builders[view_key](self, self.content_frame)

    def refresh_current_view(self) -> None:
        self.lbl_folder.configure(text=f"Folder wyników: {os.path.abspath(self.results_dir)}")
        self.switch_view(self.current_view)

    def choose_results_dir(self) -> None:
        directory = filedialog.askdirectory(
            initialdir=self.results_dir if os.path.isdir(self.results_dir) else ".",
            title="Wybierz folder z wynikami JSON",
        )
        if directory:
            self.results_dir = directory
            self.refresh_current_view()

    def _clear_content(self) -> None:
        if self.current_figure is not None:
            try:
                plt.close(self.current_figure)
            except Exception:
                pass
            self.current_figure = None
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def embed_figure(self, container, fig) -> None:
        for w in container.winfo_children():
            w.destroy()
        if self.current_figure is not None and self.current_figure is not fig:
            try:
                plt.close(self.current_figure)
            except Exception:
                pass
        self.current_figure = fig
        canvas = FigureCanvasTkAgg(fig, master=container)
        canvas.draw()
        widget = canvas.get_tk_widget()
        widget.configure(bg=COLORS["card"], highlightthickness=0)
        widget.pack(fill="both", expand=True, padx=10, pady=10)

    def save_current_chart(self) -> None:
        if self.current_figure is None:
            messagebox.showinfo("Informacja", "Brak wykresu do zapisania.")
            return
        save_path = filedialog.asksaveasfilename(
            title="Zapisz wykres jako PNG",
            defaultextension=".png",
            filetypes=[("Obraz PNG", "*.png"), ("PDF", "*.pdf")],
            initialfile=f"wykres_{self.current_view}.png",
        )
        if save_path:
            try:
                self.current_figure.savefig(save_path, dpi=160, facecolor=self.current_figure.get_facecolor())
                messagebox.showinfo("Sukces", f"Zapisano wykres:\n{os.path.basename(save_path)}")
            except Exception as exc:
                messagebox.showerror("Błąd", f"Nie udało się zapisać wykresu: {exc}")
