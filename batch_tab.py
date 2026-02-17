import tkinter as tk
from tkinter import filedialog, messagebox, ttk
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
        self.is_analyzing = False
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
        
        threading.Thread(target=self.run_batch_analysis, args=(model_name,), daemon=True).start()

    def run_batch_analysis(self, model_name):
        try:
            model = YOLO(model_name)
            output_dir = "batch_results"
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)

            total_files = len(self.selected_files)
            self.app.root.after(0, lambda: self.progress.config(maximum=total_files, value=0))

            for i, file_path in enumerate(self.selected_files):
                filename = os.path.basename(file_path)
                self.app.root.after(0, lambda f=filename: self.status_label.config(text=f"Analizowanie ({i+1}/{total_files}): {f}"))
                
                # Inference
                results = model.predict(source=file_path, conf=0.4, verbose=False, stream=True)
                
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
                    "analysis_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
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
                json_name = f"{os.path.splitext(filename)[0]}_results.json"
                json_path = os.path.join(output_dir, json_name)
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)

                self.app.root.after(0, lambda v=i+1: self.progress.config(value=v))

            self.app.root.after(0, self.finalize_analysis)

        except Exception as e:
            self.app.root.after(0, lambda msg=str(e): messagebox.showerror("Błąd", f"Wystąpił błąd podczas analizy: {msg}"))
            self.app.root.after(0, self.reset_ui)

    def finalize_analysis(self):
        self.reset_ui()
        messagebox.showinfo("Sukces", "Analiza zbiorcza zakończona! Wyniki zapisano w folderze 'batch_results'.")
        self.status_label.config(text="Analiza zakończona.")

    def reset_ui(self):
        self.is_analyzing = False
        self.btn_process.config(state="normal", text="🚀 Rozpocznij analizę zbiorczą")
        self.btn_add.config(state="normal")
        self.btn_clear.config(state="normal")
        self.progress.config(value=0)
        if not self.status_label.cget("text").startswith("Analiza zakończona"):
            self.update_status()
