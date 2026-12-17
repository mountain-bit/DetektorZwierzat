import os
import threading
from tkinter import messagebox

from core import AnimalAnalysisPipeline, PipelineConfig, save_result_json


def analyze_current_video(player) -> None:
    if not player.current_video_path:
        messagebox.showwarning("Uwaga", "Najpierw wybierz i wczytaj plik wideo.")
        return

    model_name = player.model_var.get()
    if not model_name:
        messagebox.showwarning("Uwaga", "Wybierz model detektora.")
        return

    player.btn_analyze.configure(state="disabled", text="Analizowanie...")
    player.status_label.configure(text=f"Analiza wideo ({os.path.basename(model_name)})...")

    video_path = player.current_video_path
    out_dir = os.path.join("detect", "analiza")
    root = player.app.root

    def on_progress(_pct, msg):
        root.after(0, lambda m=msg: player.status_label.configure(text=f"Analiza: {m}"))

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
                lambda msg=str(exc): messagebox.showerror("Błąd analizy", f"Wystąpił błąd podczas analizy:\n{msg}"),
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
                "Wynik analizy",
                f"Nie wykryto zwierząt na nagraniu ({dur:.1f} s pustego tła).\nNie zapisano żadnych klipów.",
            )
            player.status_label.configure(text="Analiza zakończona - brak zwierząt.")
            return

        lines = [
            f"- {s['species_pl']}: {s['visits_count']} wizyt, max {s['max_simultaneous']} naraz, "
            f"czas {s['presence_sec']:.1f} s ({int(s['avg_confidence'] * 100)}%)"
            for s in summary
        ]
        msg = (
            f"Wykryte zwierzęta ({result.get('total_visits', 0)} wizyt):\n"
            + "\n".join(lines)
            + f"\n\nAktywność: {active:.1f} s z {dur:.1f} s (klipy: {len(clips)})."
        )

        first_clip = next((c.get("clip_path") for c in clips if c.get("clip_path")), "")
        if first_clip and os.path.exists(first_clip):
            msg += f"\n\nZapisano klip:\n{os.path.normpath(first_clip)}\n\nCzy odtworzyć pierwszy wycięty klip?"
            if messagebox.askyesno("Wynik analizy", msg):
                player.app.open_and_play_video(first_clip)
        else:
            messagebox.showinfo("Wynik analizy", msg)

        player.status_label.configure(text=f"Zakończono: {result.get('total_visits', 0)} wizyt, {len(clips)} klipów.")

    def reset_ui():
        player.btn_analyze.configure(state="normal", text="Analizuj film")
        if player.current_video_path:
            player.status_label.configure(text=f"Wczytano: {os.path.basename(player.current_video_path)}")

    threading.Thread(target=worker, daemon=True).start()
