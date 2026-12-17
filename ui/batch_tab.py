import os
import threading
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from core import (
    AnimalAnalysisPipeline,
    PipelineConfig,
    export_records_to_csv,
    load_all_results,
    load_result_json,
    save_result_json,
)
from i18n import i18n, t
from ui.theme import (
    COLORS,
    font,
    make_card,
    make_danger_button,
    make_primary_button,
    make_secondary_button,
    make_switch,
)

CLIP_MODE_KEYS = ("reencode", "copy", "annotated")


class BatchTab(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLORS["bg"])
        self.app = app
        self.selected_files = []
        self.output_dir = "batch_results"
        self.is_analyzing = False
        self.stop_event = threading.Event()
        self.batch_start_time = None
        self.total_processed_time = 0.0
        self.processed_files_count = 0
        self.timer_running = False
        self.advanced_visible = False
        self.last_elapsed_str = "00:00"
        self.last_avg_str = "--"
        self.last_eta_str = "--"
        self.current_clip_mode = "reencode"

        self.model_files = self.app.get_available_models()
        self.model_var = tk.StringVar(value=self.model_files[0] if self.model_files else "yolo26n.pt")
        self.enable_species_var = tk.BooleanVar(value=True)
        self.europe_only_var = tk.BooleanVar(value=True)
        self.extract_clips_var = tk.BooleanVar(value=True)
        self.highlight_var = tk.BooleanVar(value=False)
        self.force_reanalyze_var = tk.BooleanVar(value=False)
        self.clip_mode_var = tk.StringVar(value=t(f"batch.clip_mode.{self.current_clip_mode}"))
        self.frame_stride_var = tk.StringVar(value="2")
        self.pad_sec_var = tk.StringVar(value="2.0")
        self.det_conf_var = tk.StringVar(value="0.35")
        self.species_conf_var = tk.StringVar(value="0.40")

        self.stat_labels = {}
        self.pill_title_labels = {}
        self.switch_widgets = []
        self.adv_field_labels = []
        self._build_ui()
        i18n.subscribe(self.update_texts)

    def _clip_mode_labels(self):
        return [t(f"batch.clip_mode.{k}") for k in CLIP_MODE_KEYS]

    def _on_clip_mode_select(self, label: str) -> None:
        for k in CLIP_MODE_KEYS:
            if t(f"batch.clip_mode.{k}") == label:
                self.current_clip_mode = k
                break

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 14))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        self.lbl_title = ctk.CTkLabel(title_col, text=t("batch.title"), font=font(20, "bold"), text_color=COLORS["text"])
        self.lbl_title.pack(anchor="w")
        self.lbl_subtitle = ctk.CTkLabel(
            title_col,
            text=t("batch.subtitle"),
            font=font(12),
            text_color=COLORS["text_muted"],
        )
        self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        self.btn_stop = make_danger_button(header, t("batch.btn_stop"), self.stop_batch_analysis, width=108, state="disabled")
        self.btn_stop.pack(side="right", padx=(8, 0))

        self.btn_process = make_primary_button(header, t("batch.btn_start"), self.start_batch_analysis, width=165)
        self.btn_process.pack(side="right")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2, minsize=360)
        body.grid_rowconfigure(0, weight=1)

        self._build_left_column(body)
        self._build_right_column(body)

    def _build_left_column(self, parent) -> None:
        left = ctk.CTkFrame(parent, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # Queue card
        queue_card = make_card(left)
        queue_card.grid(row=0, column=0, sticky="nsew", pady=(0, 14))

        top = ctk.CTkFrame(queue_card, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 10))

        self.lbl_queue_title = ctk.CTkLabel(top, text=t("batch.queue_title"), font=font(14, "bold"), text_color=COLORS["text"])
        self.lbl_queue_title.pack(side="left")
        self.lbl_queue_count = ctk.CTkLabel(top, text=t("batch.queue_count_many", n=0), font=font(11), text_color=COLORS["text_muted"])
        self.lbl_queue_count.pack(side="left", padx=(10, 0))

        self.btn_clear = make_secondary_button(top, t("batch.btn_clear"), self.clear_list, width=82, height=30, font=font(11))
        self.btn_clear.pack(side="right")

        self.btn_add_folder = make_secondary_button(
            top, t("batch.btn_add_folder"), self.add_folder_videos, width=104, height=30, font=font(11)
        )
        self.btn_add_folder.pack(side="right", padx=(0, 6))

        self.btn_add = make_primary_button(
            top, t("batch.btn_add_videos"), self.add_videos, width=102, height=30, font=font(11, "bold")
        )
        self.btn_add.pack(side="right", padx=(0, 6))

        table_wrap = ctk.CTkFrame(queue_card, fg_color=COLORS["input"], corner_radius=8)
        table_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        self.queue_tree = ttk.Treeview(
            table_wrap,
            columns=("name", "folder", "size"),
            show="headings",
            style="App.Treeview",
        )
        self.queue_tree.heading("name", text=t("batch.col_name"))
        self.queue_tree.heading("folder", text=t("batch.col_folder"))
        self.queue_tree.heading("size", text=t("batch.col_size"))
        self.queue_tree.column("name", width=260, anchor="w")
        self.queue_tree.column("folder", width=180, anchor="w")
        self.queue_tree.column("size", width=80, anchor="e")

        scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.queue_tree.yview)
        self.queue_tree.configure(yscrollcommand=scroll.set)
        self.queue_tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        scroll.pack(side="right", fill="y", pady=4, padx=(0, 4))
        self.queue_tree.bind("<Delete>", self._remove_selected_from_queue)

        # Progress & session summary card
        prog_card = make_card(left)
        prog_card.grid(row=1, column=0, sticky="ew")

        p_head = ctk.CTkFrame(prog_card, fg_color="transparent")
        p_head.pack(fill="x", padx=16, pady=(12, 6))
        self.status_label = ctk.CTkLabel(
            p_head, text=t("batch.status_ready_empty"),
            font=font(12), text_color=COLORS["text_soft"], anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        self.lbl_pct = ctk.CTkLabel(p_head, text="0%", font=font(12, "bold"), text_color=COLORS["accent"])
        self.lbl_pct.pack(side="right")

        self.progress = ctk.CTkProgressBar(
            prog_card, height=10, corner_radius=5,
            fg_color=COLORS["input"], progress_color=COLORS["accent"],
        )
        self.progress.pack(fill="x", padx=16, pady=(0, 12))
        self.progress.set(0)

        pills = ctk.CTkFrame(prog_card, fg_color="transparent")
        pills.pack(fill="x", padx=12, pady=(0, 10))
        for key, tkey, color in (
            ("animals", "batch.pill_animals", COLORS["accent"]),
            ("empty", "batch.pill_empty", COLORS["text_muted"]),
            ("visits", "batch.pill_visits", COLORS["blue"]),
            ("clips", "batch.pill_clips", COLORS["purple"]),
        ):
            pill = ctk.CTkFrame(pills, fg_color=COLORS["input"], corner_radius=8)
            pill.pack(side="left", fill="x", expand=True, padx=4)
            title_lbl = ctk.CTkLabel(pill, text=t(tkey), font=font(10), text_color=COLORS["text_dim"])
            title_lbl.pack(anchor="w", padx=10, pady=(6, 0))
            self.pill_title_labels[key] = (title_lbl, tkey)
            val_lbl = ctk.CTkLabel(pill, text="0", font=font(16, "bold"), text_color=color)
            val_lbl.pack(anchor="w", padx=10, pady=(0, 6))
            self.stat_labels[key] = val_lbl

        timing = ctk.CTkFrame(prog_card, fg_color="transparent")
        timing.pack(fill="x", padx=16, pady=(0, 12))
        self.lbl_elapsed = ctk.CTkLabel(timing, text=t("batch.elapsed", time="00:00"), font=font(11), text_color=COLORS["text_muted"])
        self.lbl_elapsed.pack(side="left")
        self.lbl_avg_time = ctk.CTkLabel(timing, text=t("batch.avg", time="--"), font=font(11), text_color=COLORS["text_muted"])
        self.lbl_avg_time.pack(side="left", padx=20)
        self.lbl_eta = ctk.CTkLabel(timing, text=t("batch.eta", time="--"), font=font(11, "bold"), text_color=COLORS["amber"])
        self.lbl_eta.pack(side="right")

    def _build_right_column(self, parent) -> None:
        right_scroll = ctk.CTkScrollableFrame(
            parent, fg_color="transparent",
            scrollbar_button_color=COLORS["neutral"],
            scrollbar_button_hover_color=COLORS["neutral_hover"],
        )
        right_scroll.grid(row=0, column=1, sticky="nsew")

        # Settings card
        cfg_card = make_card(right_scroll)
        cfg_card.pack(fill="x", pady=(0, 14))

        self.lbl_config_title = ctk.CTkLabel(cfg_card, text=t("batch.config_title"), font=font(14, "bold"), text_color=COLORS["text"])
        self.lbl_config_title.pack(anchor="w", padx=16, pady=(14, 10))

        # Detector selector
        self.lbl_detector_model = ctk.CTkLabel(cfg_card, text=t("batch.detector_model"), font=font(11), text_color=COLORS["text_muted"])
        self.lbl_detector_model.pack(anchor="w", padx=16)
        ctk.CTkOptionMenu(
            cfg_card,
            variable=self.model_var,
            values=self.model_files or ["yolo26n.pt"],
            fg_color=COLORS["input"],
            button_color=COLORS["neutral"],
            button_hover_color=COLORS["neutral_hover"],
            dropdown_fg_color=COLORS["card"],
            dropdown_hover_color=COLORS["neutral"],
            text_color=COLORS["text"],
            font=font(12),
            height=34,
        ).pack(fill="x", padx=16, pady=(4, 12))

        # Output folder
        self.lbl_output_folder = ctk.CTkLabel(cfg_card, text=t("batch.output_folder"), font=font(11), text_color=COLORS["text_muted"])
        self.lbl_output_folder.pack(anchor="w", padx=16)
        dir_row = ctk.CTkFrame(cfg_card, fg_color=COLORS["input"], corner_radius=8)
        dir_row.pack(fill="x", padx=16, pady=(4, 12))
        self.lbl_output_path = ctk.CTkLabel(
            dir_row, text=os.path.abspath(self.output_dir), font=font(11),
            text_color=COLORS["text_soft"], anchor="w",
        )
        self.lbl_output_path.pack(side="left", fill="x", expand=True, padx=10, pady=7)

        dir_btns = ctk.CTkFrame(cfg_card, fg_color="transparent")
        dir_btns.pack(fill="x", padx=16, pady=(0, 12))
        self.btn_change_folder = make_secondary_button(dir_btns, t("batch.btn_change_folder"), self.choose_output_dir, height=30, font=font(11))
        self.btn_change_folder.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_open_clips = make_secondary_button(dir_btns, t("batch.btn_open_clips"), self.open_clips_folder, height=30, font=font(11))
        self.btn_open_clips.pack(side="left", fill="x", expand=True)

        ctk.CTkFrame(cfg_card, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=16, pady=(0, 12))

        # Switches
        for tkey, var in (
            ("batch.sw_species", self.enable_species_var),
            ("batch.sw_europe", self.europe_only_var),
            ("batch.sw_clips", self.extract_clips_var),
            ("batch.sw_highlight", self.highlight_var),
            ("batch.sw_force", self.force_reanalyze_var),
        ):
            sw = make_switch(cfg_card, t(tkey), var)
            sw.pack(anchor="w", padx=16, pady=5)
            self.switch_widgets.append((sw, tkey))

        # Clip mode
        self.lbl_clip_mode = ctk.CTkLabel(cfg_card, text=t("batch.clip_mode_label"), font=font(11), text_color=COLORS["text_muted"])
        self.lbl_clip_mode.pack(anchor="w", padx=16, pady=(10, 4))
        self.clip_mode_menu = ctk.CTkOptionMenu(
            cfg_card,
            variable=self.clip_mode_var,
            values=self._clip_mode_labels(),
            command=self._on_clip_mode_select,
            fg_color=COLORS["input"],
            button_color=COLORS["neutral"],
            button_hover_color=COLORS["neutral_hover"],
            dropdown_fg_color=COLORS["card"],
            dropdown_hover_color=COLORS["neutral"],
            text_color=COLORS["text"],
            font=font(12),
            height=34,
        )
        self.clip_mode_menu.pack(fill="x", padx=16, pady=(0, 10))

        # Collapsible advanced parameters
        self.btn_advanced = ctk.CTkButton(
            cfg_card,
            text=t("batch.adv_show"),
            anchor="w",
            height=28,
            fg_color="transparent",
            hover_color=COLORS["card_alt"],
            text_color=COLORS["text_muted"],
            font=font(11),
            command=self._toggle_advanced,
        )
        self.btn_advanced.pack(fill="x", padx=14, pady=(0, 8))

        self.advanced_frame = ctk.CTkFrame(cfg_card, fg_color=COLORS["input"], corner_radius=8)
        adv_grid = ctk.CTkFrame(self.advanced_frame, fg_color="transparent")
        adv_grid.pack(fill="x", padx=10, pady=10)
        adv_grid.grid_columnconfigure((0, 1), weight=1)

        fields = (
            ("batch.adv_stride", self.frame_stride_var),
            ("batch.adv_pad", self.pad_sec_var),
            ("batch.adv_det_conf", self.det_conf_var),
            ("batch.adv_species_conf", self.species_conf_var),
        )
        for i, (tkey, var) in enumerate(fields):
            r, c = divmod(i, 2)
            cell = ctk.CTkFrame(adv_grid, fg_color="transparent")
            cell.grid(row=r, column=c, sticky="ew", padx=4, pady=4)
            lbl = ctk.CTkLabel(cell, text=t(tkey), font=font(10), text_color=COLORS["text_muted"])
            lbl.pack(anchor="w")
            self.adv_field_labels.append((lbl, tkey))
            ctk.CTkEntry(
                cell, textvariable=var, height=28, font=font(11),
                fg_color=COLORS["card"], border_color=COLORS["border"], text_color=COLORS["text"],
            ).pack(fill="x", pady=(2, 0))

        # Reports card
        rep_card = make_card(right_scroll)
        rep_card.pack(fill="x")

        self.lbl_reports_title = ctk.CTkLabel(rep_card, text=t("batch.reports_title"), font=font(14, "bold"), text_color=COLORS["text"])
        self.lbl_reports_title.pack(anchor="w", padx=16, pady=(14, 4))
        self.lbl_reports_desc = ctk.CTkLabel(
            rep_card,
            text=t("batch.reports_desc"),
            font=font(11),
            text_color=COLORS["text_muted"],
            wraplength=310,
            justify="left",
        )
        self.lbl_reports_desc.pack(anchor="w", padx=16, pady=(0, 12))

        self.btn_export_folder = make_primary_button(rep_card, t("batch.btn_export_folder_csv"), self.export_folder_csv, height=34)
        self.btn_export_folder.pack(fill="x", padx=16, pady=(0, 8))
        self.btn_export_picked = make_secondary_button(rep_card, t("batch.btn_export_picked_csv"), self.export_picked_jsons_csv, height=32, font=font(11))
        self.btn_export_picked.pack(fill="x", padx=16, pady=(0, 8))

        f_row = ctk.CTkFrame(rep_card, fg_color="transparent")
        f_row.pack(fill="x", padx=16, pady=(0, 14))
        self.btn_with_animals = make_secondary_button(
            f_row, t("batch.btn_with_animals"), lambda: self.show_filtered_dialog("with_animals"), height=32, font=font(11)
        )
        self.btn_with_animals.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_empty_bg = make_secondary_button(
            f_row, t("batch.btn_empty_bg"), lambda: self.show_filtered_dialog("empty"), height=32, font=font(11)
        )
        self.btn_empty_bg.pack(side="left", fill="x", expand=True)

    def update_texts(self) -> None:
        self.lbl_title.configure(text=t("batch.title"))
        self.lbl_subtitle.configure(text=t("batch.subtitle"))
        self.btn_stop.configure(text=t("batch.btn_stop"))
        self.btn_process.configure(text=t("batch.btn_analyzing") if self.is_analyzing else t("batch.btn_start"))
        self.lbl_queue_title.configure(text=t("batch.queue_title"))
        self.btn_clear.configure(text=t("batch.btn_clear"))
        self.btn_add_folder.configure(text=t("batch.btn_add_folder"))
        self.btn_add.configure(text=t("batch.btn_add_videos"))
        self.queue_tree.heading("name", text=t("batch.col_name"))
        self.queue_tree.heading("folder", text=t("batch.col_folder"))
        self.queue_tree.heading("size", text=t("batch.col_size"))
        for title_lbl, tkey in self.pill_title_labels.values():
            title_lbl.configure(text=t(tkey))
        self.lbl_elapsed.configure(text=t("batch.elapsed", time=self.last_elapsed_str))
        self.lbl_avg_time.configure(text=t("batch.avg", time=self.last_avg_str))
        self.lbl_eta.configure(text=t("batch.eta", time=self.last_eta_str))
        self.lbl_config_title.configure(text=t("batch.config_title"))
        self.lbl_detector_model.configure(text=t("batch.detector_model"))
        self.lbl_output_folder.configure(text=t("batch.output_folder"))
        self.btn_change_folder.configure(text=t("batch.btn_change_folder"))
        self.btn_open_clips.configure(text=t("batch.btn_open_clips"))
        for sw, tkey in self.switch_widgets:
            sw.configure(text=t(tkey))
        self.lbl_clip_mode.configure(text=t("batch.clip_mode_label"))
        self.clip_mode_menu.configure(values=self._clip_mode_labels())
        self.clip_mode_var.set(t(f"batch.clip_mode.{self.current_clip_mode}"))
        self.btn_advanced.configure(text=t("batch.adv_hide") if self.advanced_visible else t("batch.adv_show"))
        for lbl, tkey in self.adv_field_labels:
            lbl.configure(text=t(tkey))
        self.lbl_reports_title.configure(text=t("batch.reports_title"))
        self.lbl_reports_desc.configure(text=t("batch.reports_desc"))
        self.btn_export_folder.configure(text=t("batch.btn_export_folder_csv"))
        self.btn_export_picked.configure(text=t("batch.btn_export_picked_csv"))
        self.btn_with_animals.configure(text=t("batch.btn_with_animals"))
        self.btn_empty_bg.configure(text=t("batch.btn_empty_bg"))
        self._refresh_queue_badge()

    def _toggle_advanced(self) -> None:
        self.advanced_visible = not self.advanced_visible
        if self.advanced_visible:
            self.advanced_frame.pack(fill="x", padx=16, pady=(0, 12))
            self.btn_advanced.configure(text=t("batch.adv_hide"))
        else:
            self.advanced_frame.pack_forget()
            self.btn_advanced.configure(text=t("batch.adv_show"))

    def add_videos(self) -> None:
        if self.is_analyzing:
            return
        files = filedialog.askopenfilenames(
            title=t("batch.dialog_select_videos"),
            filetypes=[(t("batch.filetype_videos"), "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm"), (t("common.all_files"), "*.*")],
        )
        for path in files or ():
            self._append_file(path)
        self._refresh_queue_badge()

    def add_folder_videos(self) -> None:
        if self.is_analyzing:
            return
        directory = filedialog.askdirectory(title=t("batch.dialog_select_folder"))
        if not directory:
            return
        added = 0
        for root_dir, _, files in os.walk(directory):
            for fname in sorted(files):
                if fname.lower().endswith(self.app.video_extensions):
                    if self._append_file(os.path.join(root_dir, fname)):
                        added += 1
        if added == 0:
            messagebox.showinfo(t("common.info"), t("batch.info_no_new_videos"))
        self._refresh_queue_badge()

    def _append_file(self, path: str) -> bool:
        if path in self.selected_files:
            return False
        self.selected_files.append(path)
        size_mb = os.path.getsize(path) / (1024 * 1024) if os.path.exists(path) else 0.0
        folder = os.path.basename(os.path.dirname(path)) or os.path.dirname(path)
        self.queue_tree.insert("", tk.END, values=(os.path.basename(path), folder, f"{size_mb:.1f} MB"))
        return True

    def _remove_selected_from_queue(self, _event=None) -> None:
        if self.is_analyzing:
            return
        sel = self.queue_tree.selection()
        if not sel:
            return
        indices = sorted((self.queue_tree.index(item) for item in sel), reverse=True)
        for item in sel:
            self.queue_tree.delete(item)
        for idx in indices:
            if 0 <= idx < len(self.selected_files):
                self.selected_files.pop(idx)
        self._refresh_queue_badge()

    def clear_list(self) -> None:
        if self.is_analyzing:
            return
        self.selected_files.clear()
        self.queue_tree.delete(*self.queue_tree.get_children())
        self._refresh_queue_badge()

    def _refresh_queue_badge(self) -> None:
        n = len(self.selected_files)
        if n == 1:
            txt = t("batch.queue_count_1", n=n)
        elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            txt = t("batch.queue_count_few", n=n)
        else:
            txt = t("batch.queue_count_many", n=n)
        self.lbl_queue_count.configure(text=txt)
        if not self.is_analyzing:
            self.status_label.configure(
                text=t("batch.status_ready") if n > 0 else t("batch.status_ready_empty")
            )

    def choose_output_dir(self) -> None:
        if self.is_analyzing:
            return
        directory = filedialog.askdirectory(initialdir=self.output_dir, title=t("batch.dialog_select_output"))
        if directory:
            self.output_dir = directory
            self.lbl_output_path.configure(text=os.path.abspath(self.output_dir))

    def open_clips_folder(self) -> None:
        clips_dir = os.path.abspath(os.path.join(self.output_dir, "clips"))
        target = clips_dir if os.path.isdir(clips_dir) else os.path.abspath(self.output_dir)
        os.makedirs(target, exist_ok=True)
        try:
            os.startfile(target)
        except Exception as exc:
            messagebox.showinfo(t("batch.clips_folder_title"), t("batch.clips_folder_msg", path=target, error=exc))

    @staticmethod
    def _parse_float(value: str, default: float, lo: float, hi: float) -> float:
        try:
            return min(hi, max(lo, float(value.strip().replace(",", "."))))
        except ValueError:
            return default

    @staticmethod
    def _parse_int(value: str, default: int, lo: int) -> int:
        try:
            return max(lo, int(value.strip()))
        except ValueError:
            return default

    def _build_pipeline_config(self) -> PipelineConfig:
        pad = self._parse_float(self.pad_sec_var.get(), 2.0, 0.0, 30.0)
        return PipelineConfig(
            detector_model=self.model_var.get(),
            enable_species_classifier=self.enable_species_var.get(),
            europe_only_filter=self.europe_only_var.get(),
            conf_threshold=self._parse_float(self.det_conf_var.get(), 0.35, 0.05, 0.95),
            species_conf_threshold=self._parse_float(self.species_conf_var.get(), 0.40, 0.05, 0.95),
            frame_stride=self._parse_int(self.frame_stride_var.get(), 2, 1),
            extract_clips=self.extract_clips_var.get(),
            clip_mode=self.current_clip_mode,
            pre_pad_sec=pad,
            post_pad_sec=pad,
            create_highlight_reel=self.highlight_var.get(),
            save_thumbnails=True,
        )

    def start_batch_analysis(self) -> None:
        if self.is_analyzing:
            return
        if not self.selected_files:
            messagebox.showwarning(t("common.warning"), t("batch.warn_add_queue"))
            return

        cfg = self._build_pipeline_config()
        self.stop_event.clear()
        self.is_analyzing = True
        self._set_controls_enabled(False)
        for lbl in self.stat_labels.values():
            lbl.configure(text="0")
        self.progress.set(0)
        self.lbl_pct.configure(text="0%")

        self.batch_start_time = datetime.now()
        self.total_processed_time = 0.0
        self.processed_files_count = 0
        self.timer_running = True
        self._tick_timer()

        threading.Thread(
            target=self._run_worker,
            args=(cfg, self.force_reanalyze_var.get()),
            daemon=True,
        ).start()

    def stop_batch_analysis(self) -> None:
        if self.is_analyzing:
            self.stop_event.set()
            self.btn_stop.configure(state="disabled")
            self.status_label.configure(text=t("batch.status_stopping"))

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.btn_process.configure(state=state, text=t("batch.btn_start") if enabled else t("batch.btn_analyzing"))
        self.btn_stop.configure(state="disabled" if enabled else "normal")
        self.btn_add.configure(state=state)
        self.btn_add_folder.configure(state=state)
        self.btn_clear.configure(state=state)

    def _tick_timer(self) -> None:
        if not self.timer_running:
            return
        secs = int((datetime.now() - self.batch_start_time).total_seconds())
        mins, secs = divmod(secs, 60)
        hours, mins = divmod(mins, 60)
        formatted = f"{hours:02d}:{mins:02d}:{secs:02d}" if hours else f"{mins:02d}:{secs:02d}"
        self.last_elapsed_str = formatted
        self.lbl_elapsed.configure(text=t("batch.elapsed", time=formatted))
        self.app.root.after(1000, self._tick_timer)

    def _run_worker(self, cfg: PipelineConfig, force_reanalyze: bool) -> None:
        try:
            self.app.root.after(0, lambda: self.status_label.configure(text=t("batch.status_loading_models")))
            pipeline = AnimalAnalysisPipeline(cfg)
            os.makedirs(self.output_dir, exist_ok=True)

            files = list(self.selected_files)
            total = len(files)
            counters = {"animals": 0, "empty": 0, "visits": 0, "clips": 0}
            model_stem = os.path.splitext(os.path.basename(cfg.detector_model))[0]

            for idx, file_path in enumerate(files):
                if self.stop_event.is_set():
                    break

                filename = os.path.basename(file_path)
                json_path = os.path.join(self.output_dir, f"{os.path.splitext(filename)[0]}_{model_stem}_results.json")
                mtime = os.path.getmtime(file_path)

                if not force_reanalyze and os.path.exists(json_path):
                    existing = load_result_json(json_path)
                    if existing and existing.get("schema_version", 1) >= 2 and existing.get("video_mtime") == mtime:
                        self._accumulate(counters, existing)
                        self._post_progress(counters, (idx + 1) / total, t("batch.status_skipped", filename=filename))
                        continue

                t0 = datetime.now()

                def on_progress(pct, msg, i=idx, fn=filename):
                    overall = (i + pct) / total
                    self.app.root.after(
                        0,
                        lambda frac=overall, txt=f"({i + 1}/{total}) {fn} - {msg}": (
                            self.progress.set(frac),
                            self.lbl_pct.configure(text=f"{int(frac * 100)}%"),
                            self.status_label.configure(text=txt),
                        ),
                    )

                result = pipeline.analyze_video(
                    video_path=file_path,
                    output_dir=self.output_dir,
                    progress_cb=on_progress,
                    stop_event=self.stop_event,
                )
                if result is None:
                    break

                save_result_json(result, json_path)
                self._accumulate(counters, result)

                self.total_processed_time += (datetime.now() - t0).total_seconds()
                self.processed_files_count += 1
                avg = self.total_processed_time / self.processed_files_count
                eta = (datetime.now() + timedelta(seconds=(total - idx - 1) * avg)).strftime("%H:%M:%S")
                avg_str = f"{avg:.1f} s" if avg < 60 else f"{int(avg // 60)}m {int(avg % 60)}s"
                self._post_progress(counters, (idx + 1) / total, None, avg_str, eta)

            cancelled = self.stop_event.is_set()
            snap = dict(counters)
            self.app.root.after(0, lambda s=snap, c=cancelled: self._finalize(s, c))
        except Exception as exc:
            self.app.root.after(0, lambda msg=str(exc): messagebox.showerror(t("common.error"), t("batch.err_analysis", error=msg)))
            self.app.root.after(0, self._reset_ui)

    @staticmethod
    def _accumulate(counters: dict, result: dict) -> None:
        counters["animals" if result.get("has_animals") else "empty"] += 1
        counters["visits"] += int(result.get("total_visits", 0))
        counters["clips"] += len(result.get("clips", []))

    def _post_progress(self, counters: dict, fraction: float, status_text=None, avg_str=None, eta_str=None) -> None:
        snap = dict(counters)

        def apply():
            self.progress.set(fraction)
            self.lbl_pct.configure(text=f"{int(fraction * 100)}%")
            for key, val in snap.items():
                self.stat_labels[key].configure(text=str(val))
            if status_text:
                self.status_label.configure(text=status_text)
            if avg_str and eta_str:
                self.last_avg_str = avg_str
                self.last_eta_str = eta_str
                self.lbl_avg_time.configure(text=t("batch.avg", time=avg_str))
                self.lbl_eta.configure(text=t("batch.eta", time=eta_str))

        self.app.root.after(0, apply)

    def _finalize(self, counters: dict, cancelled: bool) -> None:
        self._reset_ui()
        self.app.analysis_module.results_dir = self.output_dir
        self.app.analysis_module.refresh_current_view()

        summary = t(
            "batch.summary_body",
            animals=counters["animals"],
            empty=counters["empty"],
            visits=counters["visits"],
            clips=counters["clips"],
        )
        if cancelled:
            self.status_label.configure(text=t("batch.status_stopped"))
            messagebox.showinfo(t("batch.stopped_title"), t("batch.stopped_msg", summary=summary))
        else:
            self.progress.set(1.0)
            self.lbl_pct.configure(text="100%")
            self.status_label.configure(text=t("batch.status_done"))
            messagebox.showinfo(
                t("batch.done_title"),
                t("batch.done_msg", summary=summary, folder=os.path.abspath(self.output_dir)),
            )

    def _reset_ui(self) -> None:
        self.is_analyzing = False
        self.timer_running = False
        self._set_controls_enabled(True)
        self.last_avg_str = "--"
        self.last_eta_str = "--"
        self.lbl_avg_time.configure(text=t("batch.avg", time="--"))
        self.lbl_eta.configure(text=t("batch.eta", time="--"))

    def export_folder_csv(self) -> None:
        records = load_all_results(self.output_dir)
        if not records:
            messagebox.showinfo(t("common.info"), t("batch.info_no_json_folder", folder=os.path.abspath(self.output_dir)))
            return
        self._save_records_csv(records)

    def export_picked_jsons_csv(self) -> None:
        files = filedialog.askopenfilenames(
            initialdir=self.output_dir if os.path.isdir(self.output_dir) else ".",
            title=t("batch.dialog_select_json"),
            filetypes=[(t("batch.filetype_json"), "*.json"), (t("common.all_files"), "*.*")],
        )
        if not files:
            return
        records = [rec for p in files if (rec := load_result_json(p))]
        if not records:
            messagebox.showerror(t("common.error"), t("batch.err_read_json"))
            return
        self._save_records_csv(records)

    def _save_records_csv(self, records) -> None:
        save_path = filedialog.asksaveasfilename(
            title=t("batch.dialog_save_csv"),
            defaultextension=".csv",
            filetypes=[(t("batch.filetype_csv"), "*.csv")],
            initialfile=f"raport_zbiorczy_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        )
        if not save_path:
            return
        try:
            export_records_to_csv(records, save_path)
            messagebox.showinfo(t("common.success"), t("batch.success_csv", filename=os.path.basename(save_path)))
        except Exception as exc:
            messagebox.showerror(t("common.error"), t("batch.err_csv", error=exc))

    def show_filtered_dialog(self, mode: str) -> None:
        records = load_all_results(self.output_dir)
        if not records:
            messagebox.showinfo(t("common.info"), t("batch.info_no_analyzed"))
            return

        if mode == "empty":
            title = t("batch.filter_empty_title")
            items = [r["video_name"] for r in records if not r.get("has_animals")]
        else:
            title = t("batch.filter_animals_title")
            items = [
                t(
                    "batch.filter_animals_item",
                    name=r["video_name"],
                    visits=r.get("total_visits", 0),
                    species=", ".join(s["species_pl"] for s in r.get("species_summary", [])),
                )
                for r in records if r.get("has_animals")
            ]

        if not items:
            messagebox.showinfo(t("common.info"), t("batch.info_no_category", title=title))
            return

        win = ctk.CTkToplevel(self.app.root)
        win.title(title)
        win.geometry("640x440")
        win.configure(fg_color=COLORS["bg"])
        win.transient(self.app.root)

        ctk.CTkLabel(win, text=f"{title} ({len(items)})", font=font(15, "bold"), text_color=COLORS["text"]).pack(
            anchor="w", padx=20, pady=(16, 10)
        )
        box = ctk.CTkScrollableFrame(win, fg_color=COLORS["card"], corner_radius=10, border_width=1, border_color=COLORS["border"])
        box.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        for item in items:
            ctk.CTkLabel(box, text=item, font=font(12), text_color=COLORS["text_soft"], anchor="w").pack(
                fill="x", padx=10, pady=4
            )

        make_secondary_button(win, t("common.close"), win.destroy, width=100).pack(pady=(0, 16))
