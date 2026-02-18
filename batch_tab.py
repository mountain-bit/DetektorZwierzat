import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import json
import threading
from datetime import datetime
from ultralytics import YOLO

class BatchTab:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.selected_files = []
        self.output_dir = "batch_results"
        self.is_analyzing = False
        self.batch_start_time = None
        self.total_processed_time = 0.0
        self.processed_files_count = 0
        self.timer_running = False
        self.setup_ui()

    def setup_ui(self):
        # Main container with padding
        self.container = tk.Frame(self.parent, bg="#1a1a1a")
        self.container.pack(fill="both", expand=True, padx=20, pady=20)

        # Header
        self.lbl_header = tk.Label(
            self.container, text="Przetwarzanie wsadowe (Analiza zbiorcza)",
            font=("Inter", 16, "bold"), bg="#1a1a1a", fg="white"
        )
        self.lbl_header.pack(pady=(0, 20))

        # Model and Action Frame
        self.top_frame = tk.Frame(self.container, bg="#1a1a1a")
        self.top_frame.pack(fill="x", pady=(0, 10))

        # Model Selection
        self.model_label = tk.Label(self.top_frame, text="Model:", bg="#1a1a1a", fg="white", font=("Inter", 10))
        self.model_label.pack(side="left", padx=(5, 5))

        self.model_files = self.app.get_available_models()
        self.model_selector = ttk.Combobox(self.top_frame, values=self.model_files, state="readonly", width=15)
        self.model_selector.pack(side="left", padx=5)
        
        if self.app.model_selector.get():
            self.model_selector.set(self.app.model_selector.get())
        elif self.model_files:
            self.model_selector.set(self.model_files[0])

        self.btn_process = tk.Button(
            self.top_frame, text="🚀 Rozpocznij analizę zbiorczą", command=self.start_batch_analysis,
            font=("Inter", 11, "bold"), bg="#e67e22", fg="white",
            padx=15, pady=8, relief="flat", cursor="hand2"
        )
        self.btn_process.pack(side="right", padx=5)

        # Output Directory Frame
        self.output_frame = tk.Frame(self.container, bg="#1a1a1a")
        self.output_frame.pack(fill="x", pady=(0, 10))

        self.lbl_output_title = tk.Label(self.output_frame, text="Folder zapisu:", bg="#1a1a1a", fg="white", font=("Inter", 10))
        self.lbl_output_title.pack(side="left", padx=(5, 5))

        self.lbl_output_path = tk.Label(
            self.output_frame, text=self.output_dir, bg="#1a1a1a", fg="#3498db", 
            font=("Inter", 10, "italic"), anchor="w"
        )
        self.lbl_output_path.pack(side="left", padx=5, fill="x", expand=True)

        self.btn_change_dir = tk.Button(
            self.output_frame, text="📁 Zmień folder", command=self.choose_output_dir,
            font=("Inter", 10), bg="#34495e", fg="white", relief="flat", cursor="hand2", padx=10
        )
        self.btn_change_dir.pack(side="right", padx=5)

        # Buttons Frame
        self.btn_frame = tk.Frame(self.container, bg="#1a1a1a")
        self.btn_frame.pack(fill="x", pady=(0, 10))

        self.btn_add = tk.Button(
            self.btn_frame, text="➕ Dodaj filmy", command=self.add_videos,
            font=("Inter", 11), bg="#27ae60", fg="white",
            padx=15, pady=5, relief="flat", cursor="hand2"
        )
        self.btn_add.pack(side="left", padx=5)

        self.btn_clear = tk.Button(
            self.btn_frame, text="🗑️ Wyczyść listę", command=self.clear_list,
            font=("Inter", 11), bg="#c0392b", fg="white",
            padx=15, pady=5, relief="flat", cursor="hand2"
        )
        self.btn_clear.pack(side="left", padx=5)

        # List Frame
        self.list_frame = tk.Frame(self.container, bg="#1a1a1a")
        self.list_frame.pack(fill="both", expand=True)

        self.scrollbar = tk.Scrollbar(self.list_frame)
        self.scrollbar.pack(side="right", fill="y")

        self.files_listbox = tk.Listbox(
            self.list_frame, font=("Inter", 10), bg="#1e272e", fg="#ecf0f1",
            yscrollcommand=self.scrollbar.set, borderwidth=0, highlightthickness=0,
            selectbackground="#3498db"
        )
        self.files_listbox.pack(side="left", fill="both", expand=True)
        self.scrollbar.config(command=self.files_listbox.yview)

        # Status Footer
        self.status_label = tk.Label(
            self.container, text="Brak wybranych plików",
            font=("Inter", 10, "italic"), bg="#1a1a1a", fg="#7f8c8d"
        )
        self.status_label.pack(pady=10)

        # Progress Bar
        self.progress = ttk.Progressbar(self.container, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", pady=(0, 5))

        # Stats Frame
        self.stats_frame = tk.Frame(self.container, bg="#1a1a1a")
        self.stats_frame.pack(fill="x", pady=5)

        self.lbl_elapsed = tk.Label(self.stats_frame, text="Czas trwania: 00:00", bg="#1a1a1a", fg="#bdc3c7", font=("Inter", 9))
        self.lbl_elapsed.pack(side="left", padx=5)

        self.lbl_avg_time = tk.Label(self.stats_frame, text="Średni czas: --", bg="#1a1a1a", fg="#bdc3c7", font=("Inter", 9))
        self.lbl_avg_time.pack(side="left", padx=20)

        self.lbl_eta = tk.Label(self.stats_frame, text="Przewidywany koniec: --", bg="#1a1a1a", fg="#f1c40f", font=("Inter", 9, "bold"))
        self.lbl_eta.pack(side="right", padx=5)

    def add_videos(self):
        if self.is_analyzing: return
        files = filedialog.askopenfilenames(
            title="Wybierz pliki wideo",
            filetypes=[("Pliki wideo", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm"), ("Wszystkie pliki", "*.*")]
        )
        if files:
            for file in files:
                if file not in self.selected_files:
                    self.selected_files.append(file)
                    self.files_listbox.insert(tk.END, file)
            self.update_status()

    def clear_list(self):
        if self.is_analyzing: return
        self.selected_files = []
        self.files_listbox.delete(0, tk.END)
        self.update_status()

    def choose_output_dir(self):
        if self.is_analyzing: return
        directory = filedialog.askdirectory(initialdir=self.output_dir, title="Wybierz folder zapisu wyników")
        if directory:
            self.output_dir = directory
            self.lbl_output_path.config(text=self.output_dir)

    def update_status(self):
        count = len(self.selected_files)
        if count == 0:
            self.status_label.config(text="Brak wybranych plików")
        elif count == 1:
            self.status_label.config(text="Wybrano 1 plik")
        else:
            self.status_label.config(text=f"Wybrano {count} plików")

    def start_batch_analysis(self):
        if self.is_analyzing:
            messagebox.showinfo("Informacja", "Analiza jest już w toku.")
            return

        if not self.selected_files:
            messagebox.showwarning("Uwaga", "Najpierw dodaj pliki do listy!")
            return

        model_name = self.model_selector.get()
        if not model_name:
            messagebox.showwarning("Uwaga", "Wybierz model!")
            return

        self.is_analyzing = True
        self.btn_process.config(state="disabled", text="⌛ Analiza...")
        self.btn_add.config(state="disabled")
        self.btn_clear.config(state="disabled")
        
        self.batch_start_time = datetime.now()
        self.total_processed_time = 0
        self.processed_files_count = 0
        self.timer_running = True
        self.update_timer()
        
        threading.Thread(target=self.run_batch_analysis, args=(model_name,), daemon=True).start()

    def update_timer(self):
        if not self.timer_running:
            return
        
        elapsed = datetime.now() - self.batch_start_time
        seconds = int(elapsed.total_seconds())
        mins, secs = divmod(seconds, 60)
        hours, mins = divmod(mins, 60)
        
        if hours > 0:
            time_str = f"{hours:02d}:{mins:02d}:{secs:02d}"
        else:
            time_str = f"{mins:02d}:{secs:02d}"
            
        self.lbl_elapsed.config(text=f"Czas trwania: {time_str}")
        self.app.root.after(1000, self.update_timer)

    def run_batch_analysis(self, model_name):
        try:
            model = YOLO(model_name)
            output_dir = self.output_dir
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)

            total_files = len(self.selected_files)
            self.app.root.after(0, lambda: self.progress.config(maximum=total_files, value=0))

            for i, file_path in enumerate(self.selected_files):
                video_start_time = datetime.now()
                filename = os.path.basename(file_path)
                
                # Safeguard: Check if results already exist and video hasn't changed
                model_stem = os.path.splitext(os.path.basename(model_name))[0]
                json_name = f"{os.path.splitext(filename)[0]}_{model_stem}_results.json"
                json_path = os.path.join(output_dir, json_name)
                video_mtime = os.path.getmtime(file_path)
                
                if os.path.exists(json_path):
                    try:
                        with open(json_path, 'r', encoding='utf-8') as f:
                            existing_data = json.load(f)
                            if existing_data.get("video_mtime") == video_mtime:
                                self.app.root.after(0, lambda f=filename: self.status_label.config(text=f"Pominięto (już przeanalizowano): {f}"))
                                self.app.root.after(0, lambda v=i+1: self.progress.config(value=v))
                                
                                # Even if skipped, we record time as very small to not break averages? 
                                # Or better: don't count skipped files in timing averages.
                                # Let's say we only count actual processing time.
                                continue
                    except:
                        pass # If error reading, re-analyze to be safe

                self.app.root.after(0, lambda f=filename: self.status_label.config(text=f"Analizowanie ({i+1}/{total_files}): {f}"))
                
                # Inference
                results = model.predict(source=file_path, conf=0.5, verbose=False, stream=True, device=0)
                
                stats = {}
                # results is a generator because of stream=True
                for r in results:
                    for box in r.boxes:
                        cls_id = int(box.cls[0])
                        conf = float(box.conf[0])
                        label = model.names[cls_id]
                        
                        # Skip "bench" and low confidence detections
                        if label == "bench":
                            continue
                        
                        if label not in stats:
                            stats[label] = {"count": 0, "conf_sum": 0, "max_conf": 0}
                        
                        stats[label]["count"] += 1
                        stats[label]["conf_sum"] += conf
                        stats[label]["max_conf"] = max(stats[label]["max_conf"], conf)

                # Prepare JSON data
                data = {
                    "video_name": filename,
                    "video_path": file_path,
                    "video_mtime": video_mtime,
                    "analysis_date": datetime.fromtimestamp(video_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "model_used": model_name,
                    "detections": []
                }
                
                for label, s in stats.items():
                    data["detections"].append({
                        "object": label,
                        "occurences": s["count"],
                        "avg_confidence": round(s["conf_sum"] / s["count"], 4),
                        "max_confidence": round(s["max_conf"], 4)
                    })

                # Save JSON
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)

                self.app.root.after(0, lambda v=i+1: self.progress.config(value=v))

                # Update stats
                video_end_time = datetime.now()
                process_duration = (video_end_time - video_start_time).total_seconds()
                self.total_processed_time += process_duration
                self.processed_files_count += 1
                
                avg_time = self.total_processed_time / self.processed_files_count
                remaining_files = total_files - self.processed_files_count
                eta_seconds = remaining_files * avg_time
                
                # Format Avg Time
                if avg_time < 60:
                    avg_str = f"{avg_time:.1f}s"
                else:
                    avg_str = f"{int(avg_time//60)}m {int(avg_time%60)}s"
                
                # Format ETA
                import datetime as dt_mod
                eta_time = datetime.now() + dt_mod.timedelta(seconds=eta_seconds)
                eta_str = eta_time.strftime("%H:%M:%S")
                
                self.app.root.after(0, lambda a=avg_str, e=eta_str: self.update_stats_ui(a, e))

            self.app.root.after(0, self.finalize_analysis)

        except Exception as e:
            self.app.root.after(0, lambda msg=str(e): messagebox.showerror("Błąd", f"Wystąpił błąd podczas analizy: {msg}"))
            self.app.root.after(0, self.reset_ui)

    def update_stats_ui(self, avg_str, eta_str):
        self.lbl_avg_time.config(text=f"Średni czas: {avg_str}")
        self.lbl_eta.config(text=f"Przewidywany koniec: {eta_str}")

    def finalize_analysis(self):
        self.reset_ui()
        messagebox.showinfo("Sukces", "Analiza zbiorcza zakończona! Wyniki zapisano w folderze 'batch_results'.")
        self.status_label.config(text="Analiza zakończona.")

    def reset_ui(self):
        self.is_analyzing = False
        self.timer_running = False
        self.btn_process.config(state="normal", text="🚀 Rozpocznij analizę zbiorczą")
        self.btn_add.config(state="normal")
        self.btn_clear.config(state="normal")
        self.progress.config(value=0)
        self.lbl_avg_time.config(text="Średni czas: --")
        self.lbl_eta.config(text="Przewidywany koniec: --")
        if not self.status_label.cget("text").startswith("Analiza zakończona"):
            self.update_status()
