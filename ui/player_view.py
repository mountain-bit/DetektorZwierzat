import os
import time
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk
import cv2
from PIL import Image, ImageTk
from pyvidplayer2 import Video

from i18n import i18n, t
from ui.single_analysis import analyze_current_video
from ui.theme import (
    COLORS,
    font,
    make_card,
    make_danger_button,
    make_primary_button,
    make_secondary_button,
)


class PlayerView(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=COLORS["bg"])
        self.app = app
        self.current_directory = ""
        self.all_video_names = []
        self.file_buttons = []
        self.selected_filename = None
        self.video = None
        self.current_video_path = ""
        self.is_analyzing = False
        self.running = True
        self._after_id = None

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_file_list())

        self.model_files = self.app.get_available_models()
        self.model_var = tk.StringVar(value=self.model_files[0] if self.model_files else "")

        self._build_ui()
        i18n.subscribe(self.update_texts)
        self._update_loop()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 12))

        self.lbl_title = ctk.CTkLabel(header, text=t("player.title"), font=font(20, "bold"), text_color=COLORS["text"])
        self.lbl_title.pack(anchor="w")
        self.lbl_subtitle = ctk.CTkLabel(
            header,
            text=t("player.subtitle"),
            font=font(12),
            text_color=COLORS["text_muted"],
        )
        self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        body.grid_columnconfigure(0, weight=0, minsize=290)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # Left card: folder browser
        left_card = make_card(body, width=290)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        left_card.grid_propagate(False)

        left_top = ctk.CTkFrame(left_card, fg_color="transparent")
        left_top.pack(fill="x", padx=14, pady=(14, 10))

        self.btn_select_folder = make_primary_button(left_top, t("player.btn_select_folder"), self.browse_directory, height=36)
        self.btn_select_folder.pack(fill="x")

        self.lbl_folder = ctk.CTkLabel(
            left_top, text=t("player.no_folder"), font=font(11),
            text_color=COLORS["text_dim"], anchor="w",
        )
        self.lbl_folder.pack(fill="x", pady=(8, 6))

        self.search_entry = ctk.CTkEntry(
            left_top,
            textvariable=self.search_var,
            placeholder_text=t("player.search_placeholder"),
            fg_color=COLORS["input"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            height=32,
            font=font(12),
        )
        self.search_entry.pack(fill="x")

        self.file_list_frame = ctk.CTkScrollableFrame(
            left_card, fg_color=COLORS["input"], corner_radius=8,
            scrollbar_button_color=COLORS["neutral"],
            scrollbar_button_hover_color=COLORS["neutral_hover"],
        )
        self.file_list_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self._render_empty_file_list(t("player.empty_select_folder"))

        # Right side: video preview + controls
        right_col = ctk.CTkFrame(body, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.grid_rowconfigure(0, weight=1)
        right_col.grid_columnconfigure(0, weight=1)

        player_card = make_card(right_col, fg_color="#0b1015")
        player_card.grid(row=0, column=0, sticky="nsew", pady=(0, 14))
        player_card.pack_propagate(False)

        self.video_holder = tk.Frame(player_card, bg="#0b1015")
        self.video_holder.pack(fill="both", expand=True, padx=8, pady=8)

        self.video_canvas = tk.Label(
            self.video_holder,
            text=t("player.canvas_placeholder"),
            bg="#0b1015",
            fg=COLORS["text_dim"],
            font=("Segoe UI", 12),
            justify="center",
        )
        self.video_canvas.place(relx=0.5, rely=0.5, anchor="center")

        # Controls bar card
        ctrl_card = make_card(right_col)
        ctrl_card.grid(row=1, column=0, sticky="ew")

        info_row = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        info_row.pack(fill="x", padx=16, pady=(12, 8))

        self.status_label = ctk.CTkLabel(
            info_row, text=t("player.no_video_loaded"), font=font(13, "bold"),
            text_color=COLORS["text"], anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        self.metadata_label = ctk.CTkLabel(
            info_row, text="", font=font(11), text_color=COLORS["text_muted"], anchor="e",
        )
        self.metadata_label.pack(side="right")

        btn_row = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 14))

        self.btn_play_pause = make_primary_button(btn_row, t("player.btn_play"), self.toggle_play, width=106, height=34)
        self.btn_play_pause.pack(side="left", padx=(0, 8))

        self.btn_stop = make_danger_button(btn_row, t("player.btn_stop"), self.stop_video, width=86, height=34)
        self.btn_stop.pack(side="left", padx=(0, 16))

        self.btn_analyze = make_secondary_button(
            btn_row, t("player.btn_analyze"), lambda: analyze_current_video(self),
            fg_color=COLORS["blue"], hover_color=COLORS["blue_hover"],
            font=font(12, "bold"), width=130, height=34,
        )
        self.btn_analyze.pack(side="right")

        self.model_menu = ctk.CTkOptionMenu(
            btn_row,
            variable=self.model_var,
            values=self.model_files or ["yolo26n.pt"],
            fg_color=COLORS["input"],
            button_color=COLORS["neutral"],
            button_hover_color=COLORS["neutral_hover"],
            dropdown_fg_color=COLORS["card"],
            dropdown_hover_color=COLORS["neutral"],
            text_color=COLORS["text"],
            font=font(12),
            width=190,
            height=34,
        )
        self.model_menu.pack(side="right", padx=(6, 10))

        self.lbl_detector = ctk.CTkLabel(btn_row, text=t("player.lbl_detector"), font=font(12), text_color=COLORS["text_muted"])
        self.lbl_detector.pack(side="right")

    def update_texts(self) -> None:
        self.lbl_title.configure(text=t("player.title"))
        self.lbl_subtitle.configure(text=t("player.subtitle"))
        self.btn_select_folder.configure(text=t("player.btn_select_folder"))
        if not self.current_directory:
            self.lbl_folder.configure(text=t("player.no_folder"))
            self._render_empty_file_list(t("player.empty_select_folder"))
        else:
            self._render_file_list()
        self.search_entry.configure(placeholder_text=t("player.search_placeholder"))
        if not self.video:
            self.video_canvas.configure(text=t("player.canvas_placeholder"))
        if not self.current_video_path:
            self.status_label.configure(text=t("player.no_video_loaded"))
        self.btn_play_pause.configure(text=t("player.btn_pause") if (self.video and not self.video.paused) else t("player.btn_play"))
        self.btn_stop.configure(text=t("player.btn_stop"))
        self.btn_analyze.configure(text=t("batch.btn_analyzing") if self.is_analyzing else t("player.btn_analyze"))
        self.lbl_detector.configure(text=t("player.lbl_detector"))

    def browse_directory(self) -> None:
        directory = filedialog.askdirectory(title=t("player.dialog_select_folder"))
        if not directory:
            return
        self.current_directory = directory
        self.lbl_folder.configure(text=os.path.basename(directory) or directory)
        try:
            self.all_video_names = sorted(
                f for f in os.listdir(directory) if f.lower().endswith(self.app.video_extensions)
            )
            self.selected_filename = None
            self._render_file_list()
        except Exception as exc:
            messagebox.showerror(t("common.error"), t("player.err_read_folder", error=exc))

    def _render_empty_file_list(self, text: str) -> None:
        for w in self.file_list_frame.winfo_children():
            w.destroy()
        self.file_buttons.clear()
        ctk.CTkLabel(
            self.file_list_frame, text=text, font=font(11),
            text_color=COLORS["text_dim"], wraplength=210, justify="center",
        ).pack(pady=30, padx=8)

    def _render_file_list(self) -> None:
        if not self.current_directory:
            return
        query = self.search_var.get().strip().lower()
        filtered = [f for f in self.all_video_names if query in f.lower()]

        if not filtered:
            self._render_empty_file_list(t("player.empty_no_match"))
            return

        for w in self.file_list_frame.winfo_children():
            w.destroy()
        self.file_buttons.clear()

        for fname in filtered:
            is_sel = fname == self.selected_filename
            btn = ctk.CTkButton(
                self.file_list_frame,
                text=fname,
                anchor="w",
                height=32,
                corner_radius=6,
                font=font(11, "bold" if is_sel else "normal"),
                fg_color=COLORS["accent"] if is_sel else "transparent",
                hover_color=COLORS["accent_hover"] if is_sel else COLORS["neutral"],
                text_color="#ffffff" if is_sel else COLORS["text_soft"],
                command=lambda n=fname: self._select_file(n),
            )
            btn.pack(fill="x", pady=2, padx=2)
            self.file_buttons.append((fname, btn))

    def _select_file(self, filename: str) -> None:
        self.selected_filename = filename
        for name, btn in self.file_buttons:
            is_sel = name == filename
            btn.configure(
                fg_color=COLORS["accent"] if is_sel else "transparent",
                hover_color=COLORS["accent_hover"] if is_sel else COLORS["neutral"],
                text_color="#ffffff" if is_sel else COLORS["text_soft"],
                font=font(11, "bold" if is_sel else "normal"),
            )
        self.load_video(os.path.join(self.current_directory, filename))

    def load_video(self, path: str) -> None:
        if self.video:
            self.video.close()
            self.video = None

        self.current_video_path = path
        try:
            try:
                self.video = Video(path)
            except Exception:
                self.video = Video(path, no_audio=True)
            self.video.pause()
            self.video.seek(0, relative=False)
            self.status_label.configure(text=os.path.basename(path))
            dt_mod = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d  %H:%M:%S")
            size_mb = os.path.getsize(path) / (1024 * 1024)
            self.metadata_label.configure(text=f"{size_mb:.1f} MB  |  {dt_mod}")
            self.btn_play_pause.configure(text=t("player.btn_play"))
            self._show_first_frame_preview(path)
        except Exception as exc:
            messagebox.showerror(t("common.error"), t("player.err_load_video", error=exc))

    def _show_first_frame_preview(self, path: str) -> None:
        cap = cv2.VideoCapture(path)
        try:
            if cap.isOpened():
                ok, frame = cap.read()
                if ok and frame is not None:
                    self._render_frame(frame)
                    return
        finally:
            cap.release()
        self._force_refresh()

    def _force_refresh(self) -> None:
        if not self.video:
            return
        was_paused = self.video.paused
        if was_paused:
            self.video.resume()
        try:
            for _ in range(15):
                self.video.update()
                if self.video.frame_data is not None:
                    self._render_frame(self.video.frame_data)
                    break
                time.sleep(0.02)
        finally:
            if was_paused and self.video:
                self.video.pause()

    def _render_frame(self, frame) -> None:
        target_w = max(320, self.video_holder.winfo_width() - 8)
        target_h = max(200, self.video_holder.winfo_height() - 8)
        if target_w <= 320:
            target_w, target_h = 780, 440

        if len(frame.shape) == 3 and frame.shape[2] == 3:
            frame = frame[:, :, ::-1]

        img = Image.fromarray(frame)
        w, h = img.size
        aspect = w / h
        if target_w / target_h > aspect:
            new_h, new_w = target_h, int(target_h * aspect)
        else:
            new_w, new_h = target_w, int(target_w / aspect)

        if new_w > 0 and new_h > 0:
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        photo = ImageTk.PhotoImage(image=img)
        self.video_canvas.configure(image=photo, text="")
        self.video_canvas.image = photo

    def _update_loop(self) -> None:
        if not self.running:
            return
        if self.video and not self.video.paused:
            if self.video.update() and self.video.frame_data is not None:
                self._render_frame(self.video.frame_data)
            if not self.video.active:
                self.stop_video()
        self._after_id = self.app.root.after(16, self._update_loop)

    def toggle_play(self) -> None:
        if not self.video:
            return
        self.video.toggle_pause()
        self.btn_play_pause.configure(text=t("player.btn_play") if self.video.paused else t("player.btn_pause"))

    def stop_video(self) -> None:
        if not self.video:
            return
        self.video.restart()
        self.video.pause()
        if self.current_video_path:
            self._show_first_frame_preview(self.current_video_path)
        self.btn_play_pause.configure(text=t("player.btn_play"))

    def shutdown(self) -> None:
        self.running = False
        if self._after_id is not None:
            try:
                self.app.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if self.video:
            self.video.close()
            self.video = None
