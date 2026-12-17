import os
from tkinter import filedialog, messagebox

import customtkinter as ctk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from i18n import i18n, t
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
        ("ranking", "analysis.view.ranking", build_ranking_view, True),
        ("daily", "analysis.view.daily", build_daily_view, True),
        ("monthly", "analysis.view.monthly", build_monthly_view, True),
        ("heatmap", "analysis.view.heatmap", build_heatmap_view, True),
        ("clips", "analysis.view.clips", build_clips_view, False),
        ("files", "analysis.view.files", build_files_view, False),
    )

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLORS["bg"])
        self.app = app
        self.results_dir = "batch_results"
        self.current_view = "ranking"
        self.current_figure = None

        self._builders = {key: fn for key, _, fn, _ in self.VIEWS}
        self._chart_views = {key for key, _, _, is_chart in self.VIEWS if is_chart}
        self._rebuild_view_labels()

        self._build_ui()
        self.switch_view("ranking")
        i18n.subscribe(self.update_texts)

    def _rebuild_view_labels(self) -> None:
        self._label_to_key = {t(tkey): key for key, tkey, _, _ in self.VIEWS}
        self._key_to_label = {key: t(tkey) for key, tkey, _, _ in self.VIEWS}

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 12))

        left_h = ctk.CTkFrame(header, fg_color="transparent")
        left_h.pack(side="left", fill="x", expand=True)
        self.lbl_title = ctk.CTkLabel(left_h, text=t("analysis.title"), font=font(20, "bold"), text_color=COLORS["text"])
        self.lbl_title.pack(anchor="w")
        self.lbl_folder = ctk.CTkLabel(
            left_h, text=t("analysis.results_folder", path=os.path.abspath(self.results_dir)),
            font=font(11), text_color=COLORS["text_muted"], anchor="w",
        )
        self.lbl_folder.pack(anchor="w", pady=(2, 0))

        self.btn_save_png = make_secondary_button(header, t("analysis.btn_save_png"), self.save_current_chart, width=136, height=34)
        self.btn_save_png.pack(side="right", padx=(8, 0))

        self.btn_refresh = make_secondary_button(header, t("analysis.btn_refresh"), self.refresh_current_view, width=90, height=34)
        self.btn_refresh.pack(side="right", padx=(8, 0))
        self.btn_change_folder = make_secondary_button(header, t("analysis.btn_change_folder"), self.choose_results_dir, width=110, height=34)
        self.btn_change_folder.pack(side="right")

        # Segmented navigation bar
        seg_wrap = ctk.CTkFrame(self, fg_color="transparent")
        seg_wrap.pack(fill="x", padx=24, pady=(0, 14))

        self.segmented = ctk.CTkSegmentedButton(
            seg_wrap,
            values=[self._key_to_label[key] for key, _, _, _ in self.VIEWS],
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

    def update_texts(self) -> None:
        self._rebuild_view_labels()
        self.lbl_title.configure(text=t("analysis.title"))
        self.btn_save_png.configure(text=t("analysis.btn_save_png"))
        self.btn_refresh.configure(text=t("analysis.btn_refresh"))
        self.btn_change_folder.configure(text=t("analysis.btn_change_folder"))
        self.segmented.configure(values=[self._key_to_label[key] for key, _, _, _ in self.VIEWS])
        self.segmented.set(self._key_to_label[self.current_view])
        self.refresh_current_view()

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
        self.lbl_folder.configure(text=t("analysis.results_folder", path=os.path.abspath(self.results_dir)))
        self.switch_view(self.current_view)

    def choose_results_dir(self) -> None:
        directory = filedialog.askdirectory(
            initialdir=self.results_dir if os.path.isdir(self.results_dir) else ".",
            title=t("analysis.dialog_select_dir"),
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
            messagebox.showinfo(t("common.info"), t("analysis.info_no_chart"))
            return
        save_path = filedialog.asksaveasfilename(
            title=t("analysis.dialog_save_chart"),
            defaultextension=".png",
            filetypes=[(t("analysis.filetype_png"), "*.png"), (t("analysis.filetype_pdf"), "*.pdf")],
            initialfile=f"wykres_{self.current_view}.png",
        )
        if save_path:
            try:
                self.current_figure.savefig(save_path, dpi=160, facecolor=self.current_figure.get_facecolor())
                messagebox.showinfo(t("common.success"), t("analysis.success_save_chart", filename=os.path.basename(save_path)))
            except Exception as exc:
                messagebox.showerror(t("common.error"), t("analysis.err_save_chart", error=exc))
