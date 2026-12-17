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
from ui.theme import (
    COLORS,
    font,
    make_card,
    make_danger_button,
    make_primary_button,
    make_secondary_button,
    make_switch,
)

CLIP_MODES = {
    "Dokładny MP4 (z dźwiękiem)": "reencode",
    "Szybki bezstratny (copy)": "copy",
    "Z ramkami i gatunkiem": "annotated",
}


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

        self.model_files = self.app.get_available_models()
        self.model_var = tk.StringVar(value=self.model_files[0] if self.model_files else "yolo26n.pt")
        self.enable_species_var = tk.BooleanVar(value=True)
        self.europe_only_var = tk.BooleanVar(value=True)
        self.extract_clips_var = tk.BooleanVar(value=True)
        self.highlight_var = tk.BooleanVar(value=False)
        self.force_reanalyze_var = tk.BooleanVar(value=False)
        self.clip_mode_var = tk.StringVar(value="Dokładny MP4 (z dźwiękiem)")
        self.frame_stride_var = tk.StringVar(value="2")
        self.pad_sec_var = tk.StringVar(value="2.0")
        self.det_conf_var = tk.StringVar(value="0.35")
        self.species_conf_var = tk.StringVar(value="0.40")

        self.stat_labels = {}
        self._build_ui()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 14))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(title_col, text="Analiza wsadowa", font=font(20, "bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Dodaj nagrania z karmnika, aby policzyć wizyty, rozpoznać gatunki ptaków i wyciąć klipy bez pustego tła.",
            font=font(12),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        self.btn_stop = make_danger_button(header, "Zatrzymaj", self.stop_batch_analysis, width=108, state="disabled")
        self.btn_stop.pack(side="right", padx=(8, 0))

        self.btn_process = make_primary_button(header, "Rozpocznij analizę", self.start_batch_analysis, width=165)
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

        ctk.CTkLabel(top, text="Kolejka nagrań", font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")
        self.lbl_queue_count = ctk.CTkLabel(top, text="0 plików", font=font(11), text_color=COLORS["text_muted"])
        self.lbl_queue_count.pack(side="left", padx=(10, 0))

        self.btn_clear = make_secondary_button(top, "Wyczyść", self.clear_list, width=82, height=30, font=font(11))
        self.btn_clear.pack(side="right")

        self.btn_add_folder = make_secondary_button(
            top, "Dodaj folder", self.add_folder_videos, width=104, height=30, font=font(11)
        )
        self.btn_add_folder.pack(side="right", padx=(0, 6))

        self.btn_add = make_primary_button(
            top, "Dodaj filmy", self.add_videos, width=102, height=30, font=font(11, "bold")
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
        self.queue_tree.heading("name", text="Nazwa pliku")
        self.queue_tree.heading("folder", text="Folder")
        self.queue_tree.heading("size", text="Rozmiar")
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
            p_head, text="Gotowy do analizy. Dodaj pliki wideo, aby rozpocząć.",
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
        for key, label, color in (
            ("animals", "Ze zwierzętami", COLORS["accent"]),
            ("empty", "Puste tło", COLORS["text_muted"]),
            ("visits", "Wizyty", COLORS["blue"]),
            ("clips", "Wycięte klipy", COLORS["purple"]),
        ):
            pill = ctk.CTkFrame(pills, fg_color=COLORS["input"], corner_radius=8)
            pill.pack(side="left", fill="x", expand=True, padx=4)
            ctk.CTkLabel(pill, text=label, font=font(10), text_color=COLORS["text_dim"]).pack(anchor="w", padx=10, pady=(6, 0))
            val_lbl = ctk.CTkLabel(pill, text="0", font=font(16, "bold"), text_color=color)
            val_lbl.pack(anchor="w", padx=10, pady=(0, 6))
            self.stat_labels[key] = val_lbl

        timing = ctk.CTkFrame(prog_card, fg_color="transparent")
        timing.pack(fill="x", padx=16, pady=(0, 12))
        self.lbl_elapsed = ctk.CTkLabel(timing, text="Czas: 00:00", font=font(11), text_color=COLORS["text_muted"])
        self.lbl_elapsed.pack(side="left")
        self.lbl_avg_time = ctk.CTkLabel(timing, text="Średnio: --", font=font(11), text_color=COLORS["text_muted"])
        self.lbl_avg_time.pack(side="left", padx=20)
        self.lbl_eta = ctk.CTkLabel(timing, text="Koniec: --", font=font(11, "bold"), text_color=COLORS["amber"])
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

        ctk.CTkLabel(cfg_card, text="Konfiguracja", font=font(14, "bold"), text_color=COLORS["text"]).pack(
            anchor="w", padx=16, pady=(14, 10)
        )

        # Detector selector
        ctk.CTkLabel(cfg_card, text="Model detektora", font=font(11), text_color=COLORS["text_muted"]).pack(anchor="w", padx=16)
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
        ctk.CTkLabel(cfg_card, text="Folder wyników i klipów", font=font(11), text_color=COLORS["text_muted"]).pack(anchor="w", padx=16)
        dir_row = ctk.CTkFrame(cfg_card, fg_color=COLORS["input"], corner_radius=8)
        dir_row.pack(fill="x", padx=16, pady=(4, 12))
        self.lbl_output_path = ctk.CTkLabel(
            dir_row, text=os.path.abspath(self.output_dir), font=font(11),
            text_color=COLORS["text_soft"], anchor="w",
        )
        self.lbl_output_path.pack(side="left", fill="x", expand=True, padx=10, pady=7)

        dir_btns = ctk.CTkFrame(cfg_card, fg_color="transparent")
        dir_btns.pack(fill="x", padx=16, pady=(0, 12))
        make_secondary_button(dir_btns, "Zmień folder", self.choose_output_dir, height=30, font=font(11)).pack(side="left", fill="x", expand=True, padx=(0, 6))
        make_secondary_button(dir_btns, "Otwórz klipy", self.open_clips_folder, height=30, font=font(11)).pack(side="left", fill="x", expand=True)

        ctk.CTkFrame(cfg_card, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=16, pady=(0, 12))

        # Switches
        for text, var in (
            ("Rozpoznawaj gatunki ptaków", self.enable_species_var),
            ("Filtr gatunków Europy (karmnikowe)", self.europe_only_var),
            ("Wycinaj klipy ze zwierzętami", self.extract_clips_var),
            ("Sklej skrót filmu (highlight)", self.highlight_var),
            ("Przelicz pliki ponownie", self.force_reanalyze_var),
        ):
            make_switch(cfg_card, text, var).pack(anchor="w", padx=16, pady=5)

        # Clip mode
        ctk.CTkLabel(cfg_card, text="Tryb zapisu klipów", font=font(11), text_color=COLORS["text_muted"]).pack(
            anchor="w", padx=16, pady=(10, 4)
        )
        ctk.CTkOptionMenu(
            cfg_card,
            variable=self.clip_mode_var,
            values=list(CLIP_MODES.keys()),
            fg_color=COLORS["input"],
            button_color=COLORS["neutral"],
            button_hover_color=COLORS["neutral_hover"],
            dropdown_fg_color=COLORS["card"],
            dropdown_hover_color=COLORS["neutral"],
            text_color=COLORS["text"],
            font=font(12),
            height=34,
        ).pack(fill="x", padx=16, pady=(0, 10))

        # Collapsible advanced parameters
        self.btn_advanced = ctk.CTkButton(
            cfg_card,
            text="Pokaż ustawienia zaawansowane",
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
            ("Co N klatka", self.frame_stride_var),
            ("Margines klipów (s)", self.pad_sec_var),
            ("Próg detekcji", self.det_conf_var),
            ("Próg gatunku", self.species_conf_var),
        )
        for i, (lbl, var) in enumerate(fields):
            r, c = divmod(i, 2)
            cell = ctk.CTkFrame(adv_grid, fg_color="transparent")
            cell.grid(row=r, column=c, sticky="ew", padx=4, pady=4)
            ctk.CTkLabel(cell, text=lbl, font=font(10), text_color=COLORS["text_muted"]).pack(anchor="w")
            ctk.CTkEntry(
                cell, textvariable=var, height=28, font=font(11),
                fg_color=COLORS["card"], border_color=COLORS["border"], text_color=COLORS["text"],
            ).pack(fill="x", pady=(2, 0))

        # Reports card
        rep_card = make_card(right_scroll)
        rep_card.pack(fill="x")

        ctk.CTkLabel(rep_card, text="Raporty i podgląd wyników", font=font(14, "bold"), text_color=COLORS["text"]).pack(
            anchor="w", padx=16, pady=(14, 4)
        )
        ctk.CTkLabel(
            rep_card,
            text="Eksportuj bieżący folder wyników do pliku CSV lub sprawdź listę pustych nagrań.",
            font=font(11),
            text_color=COLORS["text_muted"],
            wraplength=310,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        make_primary_button(rep_card, "Eksportuj folder wyników do CSV", self.export_folder_csv, height=34).pack(
            fill="x", padx=16, pady=(0, 8)
        )
        make_secondary_button(rep_card, "Wybierz konkretne pliki JSON do CSV", self.export_picked_jsons_csv, height=32, font=font(11)).pack(
            fill="x", padx=16, pady=(0, 8)
        )

        f_row = ctk.CTkFrame(rep_card, fg_color="transparent")
        f_row.pack(fill="x", padx=16, pady=(0, 14))
        make_secondary_button(
            f_row, "Filmy ze zwierzętami", lambda: self.show_filtered_dialog("with_animals"), height=32, font=font(11)
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))
        make_secondary_button(
            f_row, "Puste tło", lambda: self.show_filtered_dialog("empty"), height=32, font=font(11)
        ).pack(side="left", fill="x", expand=True)

    def _toggle_advanced(self) -> None:
        self.advanced_visible = not self.advanced_visible
        if self.advanced_visible:
            self.advanced_frame.pack(fill="x", padx=16, pady=(0, 12))
            self.btn_advanced.configure(text="Ukryj ustawienia zaawansowane")
        else:
            self.advanced_frame.pack_forget()
            self.btn_advanced.configure(text="Pokaż ustawienia zaawansowane")

    def add_videos(self) -> None:
        if self.is_analyzing:
            return
        files = filedialog.askopenfilenames(
            title="Wybierz pliki wideo",
            filetypes=[("Pliki wideo", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm"), ("Wszystkie pliki", "*.*")],
        )
        for path in files or ():
            self._append_file(path)
        self._refresh_queue_badge()

    def add_folder_videos(self) -> None:
        if self.is_analyzing:
            return
        directory = filedialog.askdirectory(title="Wybierz folder z nagraniami")
        if not directory:
            return
        added = 0
        for root_dir, _, files in os.walk(directory):
            for fname in sorted(files):
                if fname.lower().endswith(self.app.video_extensions):
                    if self._append_file(os.path.join(root_dir, fname)):
                        added += 1
        if added == 0:
            messagebox.showinfo("Informacja", "Nie znaleziono nowych plików wideo w tym folderze.")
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
        suffix = "plik" if n == 1 else ("pliki" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "plików")
        self.lbl_queue_count.configure(text=f"{n} {suffix}")
        if not self.is_analyzing:
            self.status_label.configure(
                text="Gotowy do analizy." if n > 0 else "Gotowy do analizy. Dodaj pliki wideo, aby rozpocząć."
            )

    def choose_output_dir(self) -> None:
        if self.is_analyzing:
            return
        directory = filedialog.askdirectory(initialdir=self.output_dir, title="Wybierz folder wyników")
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
            messagebox.showinfo("Folder klipów", f"Ścieżka:\n{target}\n({exc})")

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
            clip_mode=CLIP_MODES.get(self.clip_mode_var.get(), "reencode"),
            pre_pad_sec=pad,
            post_pad_sec=pad,
            create_highlight_reel=self.highlight_var.get(),
            save_thumbnails=True,
        )

    def start_batch_analysis(self) -> None:
        if self.is_analyzing:
            return
        if not self.selected_files:
            messagebox.showwarning("Uwaga", "Najpierw dodaj nagrania do kolejki.")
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
            self.status_label.configure(text="Zatrzymywanie po bieżącej operacji...")

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.btn_process.configure(state=state, text="Rozpocznij analizę" if enabled else "Analizowanie...")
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
        self.lbl_elapsed.configure(text=f"Czas: {formatted}")
        self.app.root.after(1000, self._tick_timer)

    def _run_worker(self, cfg: PipelineConfig, force_reanalyze: bool) -> None:
        try:
            self.app.root.after(0, lambda: self.status_label.configure(text="Ładowanie modeli detekcji i gatunków..."))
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
                        self._post_progress(counters, (idx + 1) / total, f"Pominięto (już przeanalizowano): {filename}")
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
            self.app.root.after(0, lambda msg=str(exc): messagebox.showerror("Błąd", f"Błąd podczas analizy:\n{msg}"))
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
                self.lbl_avg_time.configure(text=f"Średnio: {avg_str}")
                self.lbl_eta.configure(text=f"Koniec: {eta_str}")

        self.app.root.after(0, apply)

    def _finalize(self, counters: dict, cancelled: bool) -> None:
        self._reset_ui()
        self.app.analysis_module.results_dir = self.output_dir
        self.app.analysis_module.refresh_current_view()

        summary = (
            f"Filmy ze zwierzętami: {counters['animals']}\n"
            f"Filmy bez zwierząt (puste tło): {counters['empty']}\n"
            f"Łączna liczba wizyt: {counters['visits']}\n"
            f"Wycięte klipy: {counters['clips']}"
        )
        if cancelled:
            self.status_label.configure(text="Analiza zatrzymana przez użytkownika.")
            messagebox.showinfo("Zatrzymano", f"Analiza została przerwana.\n\n{summary}")
        else:
            self.progress.set(1.0)
            self.lbl_pct.configure(text="100%")
            self.status_label.configure(text="Analiza zakończona. Możesz przejść do zakładki Statystyki i klipy.")
            messagebox.showinfo(
                "Zakończono",
                f"Analiza zbiorcza zakończona.\n\n{summary}\n\nFolder wyników:\n{os.path.abspath(self.output_dir)}",
            )

    def _reset_ui(self) -> None:
        self.is_analyzing = False
        self.timer_running = False
        self._set_controls_enabled(True)
        self.lbl_avg_time.configure(text="Średnio: --")
        self.lbl_eta.configure(text="Koniec: --")

    def export_folder_csv(self) -> None:
        records = load_all_results(self.output_dir)
        if not records:
            messagebox.showinfo("Informacja", f"Brak plików wyników JSON w folderze:\n{os.path.abspath(self.output_dir)}")
            return
        self._save_records_csv(records)

    def export_picked_jsons_csv(self) -> None:
        files = filedialog.askopenfilenames(
            initialdir=self.output_dir if os.path.isdir(self.output_dir) else ".",
            title="Wybierz pliki JSON do eksportu",
            filetypes=[("Pliki JSON", "*.json"), ("Wszystkie pliki", "*.*")],
        )
        if not files:
            return
        records = [rec for p in files if (rec := load_result_json(p))]
        if not records:
            messagebox.showerror("Błąd", "Nie udało się odczytać wybranych plików JSON.")
            return
        self._save_records_csv(records)

    def _save_records_csv(self, records) -> None:
        save_path = filedialog.asksaveasfilename(
            title="Zapisz raport CSV",
            defaultextension=".csv",
            filetypes=[("Pliki CSV", "*.csv")],
            initialfile=f"raport_zbiorczy_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        )
        if not save_path:
            return
        try:
            export_records_to_csv(records, save_path)
            messagebox.showinfo("Sukces", f"Zapisano raport CSV:\n{os.path.basename(save_path)}")
        except Exception as exc:
            messagebox.showerror("Błąd", f"Błąd podczas generowania CSV: {exc}")

    def show_filtered_dialog(self, mode: str) -> None:
        records = load_all_results(self.output_dir)
        if not records:
            messagebox.showinfo("Informacja", "Brak przeanalizowanych plików w folderze wyników.")
            return

        if mode == "empty":
            title = "Filmy bez zwierząt (puste tło)"
            items = [r["video_name"] for r in records if not r.get("has_animals")]
        else:
            title = "Filmy ze zwierzętami"
            items = [
                f"{r['video_name']}  ({r.get('total_visits', 0)} wizyt: {', '.join(s['species_pl'] for s in r.get('species_summary', []))})"
                for r in records if r.get("has_animals")
            ]

        if not items:
            messagebox.showinfo("Informacja", f"Brak wyników dla kategorii: {title}")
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

        make_secondary_button(win, "Zamknij", win.destroy, width=100).pack(pady=(0, 16))
