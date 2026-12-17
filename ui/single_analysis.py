import os
import threading
from tkinter import messagebox

from core import AnimalAnalysisPipeline, PipelineConfig, save_result_json
from i18n import t


def analyze_current_video(player) -> None:
    if not player.current_video_path:
        messagebox.showwarning(t("common.warning"), t("single.warn_no_video"))
        return

    model_name = player.model_var.get()
    if not model_name:
        messagebox.showwarning(t("common.warning"), t("single.warn_no_model"))
        return

    player.is_analyzing = True
    player.btn_analyze.configure(state="disabled", text=t("batch.btn_analyzing"))
    player.status_label.configure(text=t("single.status_running", model=os.path.basename(model_name)))

    video_path = player.current_video_path
    out_dir = os.path.join("detect", "analiza")
    root = player.app.root

    def on_progress(_pct, msg):
        root.after(0, lambda m=msg: player.status_label.configure(text=t("single.status_progress", msg=m)))

    def worker():
        try:
            cfg = PipelineConfig(
                detector_model=model_name,
                enable_species_classifier=True,
                europe_only_filter=True,
                extract_clips=True,
                clip_mode="annotated",
                save_thumbnails=True,
            )
            result = AnimalAnalysisPipeline(cfg).analyze_video(
                video_path=video_path,
                output_dir=out_dir,
                progress_cb=on_progress,
            )
            if result is None:
                root.after(0, reset_ui)
                return

            stem = os.path.splitext(os.path.basename(video_path))[0]
            save_result_json(result, os.path.join(out_dir, f"{stem}_results.json"))
            root.after(0, lambda r=result: finalize_ui(r))
        except Exception as exc:
            root.after(
                0,
                lambda msg=str(exc): messagebox.showerror(t("single.err_title"), t("single.err_msg", error=msg)),
            )
            root.after(0, reset_ui)

    def finalize_ui(result):
        reset_ui()
        summary = result.get("species_summary", [])
        clips = result.get("clips", [])
        dur = result.get("duration_sec", 0.0)
        active = result.get("active_sec", 0.0)

        if not summary:
            messagebox.showinfo(
                t("single.result_title"),
                t("single.no_animals_msg", dur=dur),
            )
            player.status_label.configure(text=t("single.status_no_animals"))
            return

        lines = [
            t(
                "single.summary_line",
                species=s["species_pl"],
                visits=s["visits_count"],
                max_sim=s["max_simultaneous"],
                presence=s["presence_sec"],
                conf=int(s["avg_confidence"] * 100),
            )
            for s in summary
        ]
        msg = t(
            "single.summary_msg",
            visits=result.get("total_visits", 0),
            lines="\n".join(lines),
            active=active,
            dur=dur,
            clips=len(clips),
        )

        first_clip = next((c.get("clip_path") for c in clips if c.get("clip_path")), "")
        if first_clip and os.path.exists(first_clip):
            msg += t("single.ask_play_clip", path=os.path.normpath(first_clip))
            if messagebox.askyesno(t("single.result_title"), msg):
                player.app.open_and_play_video(first_clip)
        else:
            messagebox.showinfo(t("single.result_title"), msg)

        player.status_label.configure(
            text=t("single.status_done", visits=result.get("total_visits", 0), clips=len(clips))
        )

    def reset_ui():
        player.is_analyzing = False
        player.btn_analyze.configure(state="normal", text=t("player.btn_analyze"))
        if player.current_video_path:
            player.status_label.configure(text=t("single.status_loaded", filename=os.path.basename(player.current_video_path)))

    threading.Thread(target=worker, daemon=True).start()
