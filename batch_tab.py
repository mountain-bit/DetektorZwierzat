import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import json
import threading
import csv
from datetime import datetime
import matplotlib.pyplot as plt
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
        
        # JSON Aggregation Data
        self.selected_json_files = []
        self.chart_source_var = tk.StringVar(value="json") # "json" or "csv"
        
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

        # SEPARATOR
        ttk.Separator(self.container, orient="horizontal").pack(fill="x", pady=20)

        # AGGREGATION SECTION
        self.agg_frame = tk.LabelFrame(
            self.container, text=" 📊 Agregacja wyników (JSON → CSV) ",
            bg="#1a1a1a", fg="#3498db", font=("Inter", 11, "bold"),
            padx=15, pady=15, relief="groove", borderwidth=1
        )
        self.agg_frame.pack(fill="x", pady=(0, 10))

        # Aggregation Buttons
        self.agg_btn_frame = tk.Frame(self.agg_frame, bg="#1a1a1a")
        self.agg_btn_frame.pack(fill="x", pady=(0, 10))

        self.btn_add_json = tk.Button(
            self.agg_btn_frame, text="✚ Dodaj pliki JSON", command=self.add_json_files,
            font=("Inter", 10), bg="#2980b9", fg="white",
            padx=12, pady=5, relief="flat", cursor="hand2"
        )
        self.btn_add_json.pack(side="left", padx=5)

        self.btn_clear_json = tk.Button(
            self.agg_btn_frame, text="🗑 Wyczyść listę", command=self.clear_json_list,
            font=("Inter", 10), bg="#7f8c8d", fg="white",
            padx=12, pady=5, relief="flat", cursor="hand2"
        )
        self.btn_clear_json.pack(side="left", padx=5)

        self.btn_aggregate = tk.Button(
            self.agg_btn_frame, text="⚡ Generuj raport CSV", command=self.aggregate_jsons,
            font=("Inter", 10, "bold"), bg="#27ae60", fg="white",
            padx=15, pady=5, relief="flat", cursor="hand2"
        )
        self.btn_aggregate.pack(side="right", padx=5)

        # Chart Options Frame
        self.chart_opt_frame = tk.Frame(self.agg_frame, bg="#1a1a1a")
        self.chart_opt_frame.pack(fill="x", pady=(0, 10))

        tk.Label(self.chart_opt_frame, text="Źródło wykresu:", bg="#1a1a1a", fg="#bdc3c7", font=("Inter", 9)).pack(side="left", padx=(5, 5))
        
        tk.Radiobutton(
            self.chart_opt_frame, text="Lista JSON", variable=self.chart_source_var, value="json",
            bg="#1a1a1a", fg="white", selectcolor="#2c3e50", activebackground="#1a1a1a", activeforeground="white"
        ).pack(side="left", padx=5)

        tk.Radiobutton(
            self.chart_opt_frame, text="Plik CSV", variable=self.chart_source_var, value="csv",
            bg="#1a1a1a", fg="white", selectcolor="#2c3e50", activebackground="#1a1a1a", activeforeground="white"
        ).pack(side="left", padx=5)

        self.btn_show_chart = tk.Button(
            self.chart_opt_frame, text="📊 Pokaż wykres", command=self.on_show_chart_click,
            font=("Inter", 10), bg="#8e44ad", fg="white",
            padx=15, pady=3, relief="flat", cursor="hand2"
        )
        self.btn_show_chart.pack(side="right", padx=5)

        # Empty Results Buttons Frame
        self.empty_btns_frame = tk.Frame(self.agg_frame, bg="#1a1a1a")
        self.empty_btns_frame.pack(fill="x", pady=(5, 0))

        self.btn_show_empty = tk.Button(
            self.empty_btns_frame, text="🔍 Filmy kompletnie puste", command=lambda: self.on_show_filtered_results("empty"),
            font=("Inter", 9), bg="#57606f", fg="white",
            padx=10, pady=3, relief="flat", cursor="hand2"
        )
        self.btn_show_empty.pack(side="left", padx=5)

        self.btn_show_no_birds = tk.Button(
            self.empty_btns_frame, text="🔍 Filmy bez ptaków (bird)", command=lambda: self.on_show_filtered_results("no_birds"),
            font=("Inter", 9), bg="#57606f", fg="white",
            padx=10, pady=3, relief="flat", cursor="hand2"
        )
        self.btn_show_no_birds.pack(side="left", padx=5)

        # JSON List Frame
        self.json_list_frame = tk.Frame(self.agg_frame, bg="#1a1a1a")
        self.json_list_frame.pack(fill="x")

        self.json_scrollbar = tk.Scrollbar(self.json_list_frame)
        self.json_scrollbar.pack(side="right", fill="y")

        self.json_listbox = tk.Listbox(
            self.json_list_frame, font=("Inter", 9), bg="#1e272e", fg="#bdc3c7",
            height=4, yscrollcommand=self.json_scrollbar.set, borderwidth=0, highlightthickness=0
        )
        self.json_listbox.pack(side="left", fill="x", expand=True)
        self.json_scrollbar.config(command=self.json_listbox.yview)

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
                results = model.predict(source=file_path, conf=0.5, verbose=False, stream=True)
                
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

    # --- JSON AGGREGATION METHODS ---

    def add_json_files(self):
        files = filedialog.askopenfilenames(
            title="Wybierz pliki wyników JSON",
            filetypes=[("Pliki JSON", "*.json"), ("Wszystkie pliki", "*.*")]
        )
        if files:
            for file in files:
                if file not in self.selected_json_files:
                    self.selected_json_files.append(file)
                    self.json_listbox.insert(tk.END, os.path.basename(file))

    def clear_json_list(self):
        self.selected_json_files = []
        self.json_listbox.delete(0, tk.END)

    def aggregate_jsons(self):
        if not self.selected_json_files:
            messagebox.showwarning("Uwaga", "Najpierw dodaj pliki JSON do listy!")
            return

        save_path = filedialog.asksaveasfilename(
            title="Zapisz raport CSV",
            defaultextension=".csv",
            filetypes=[("Pliki CSV", "*.csv")],
            initialfile=f"raport_zbiorczy_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )

        if not save_path:
            return

        try:
            all_species = set()
            video_data = []

            # Phase 1: Read all files and collect unique species
            for file_path in self.selected_json_files:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        
                    detections = {}
                    for d in data.get("detections", []):
                        species = d.get("object")
                        count = d.get("occurences", 0)
                        if species:
                            all_species.add(species)
                            detections[species] = count
                    
                    video_info = {
                        "video_name": data.get("video_name", os.path.basename(file_path)),
                        "analysis_date": data.get("analysis_date", ""),
                        "detections": detections
                    }
                    video_data.append(video_info)
                except Exception as e:
                    print(f"Błąd podczas czytania {file_path}: {e}")

            if not video_data:
                messagebox.showerror("Błąd", "Nie udało się pobrać danych z wybranych plików.")
                return

            # Sort species alphabetically
            sorted_species = sorted(list(all_species))

            # Phase 2: Write to CSV
            with open(save_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
                fieldnames = ["Wideo", "Data analizy"] + sorted_species + ["Suma detekcji"]
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter=';')

                writer.writeheader()
                for video in video_data:
                    row = {
                        "Wideo": video["video_name"],
                        "Data analizy": video["analysis_date"]
                    }
                    total_count = 0
                    for species in sorted_species:
                        count = video["detections"].get(species, 0)
                        row[species] = count
                        total_count += count
                    
                    row["Suma detekcji"] = total_count
                    writer.writerow(row)

            messagebox.showinfo("Sukces", f"Raport został pomyślnie wygenerowany:\n{os.path.basename(save_path)}")

        except Exception as e:
            messagebox.showerror("Błąd", f"Wystąpił błąd podczas generowania raportu: {str(e)}")

    def on_show_chart_click(self):
        source = self.chart_source_var.get()
        if source == "json":
            self.show_chart_from_json()
        else:
            self.show_chart_from_csv()

    def show_chart_from_json(self):
        if not self.selected_json_files:
            messagebox.showwarning("Uwaga", "Najpierw dodaj pliki JSON do listy!")
            return
        
        aggregated_stats = {}
        for file_path in self.selected_json_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for d in data.get("detections", []):
                    species = d.get("object")
                    count = d.get("occurences", 0)
                    if species:
                        aggregated_stats[species] = aggregated_stats.get(species, 0) + count
            except:
                continue
        
        if not aggregated_stats:
            messagebox.showinfo("Informacja", "Brak detekcji do wyświetlenia na wykresie.")
            return
            
        self.create_plot(aggregated_stats, "Statystyki zbiorcze (z plików JSON)")

    def show_chart_from_csv(self):
        csv_path = filedialog.askopenfilename(
            title="Wybierz plik raportu CSV",
            filetypes=[("Pliki CSV", "*.csv"), ("Wszystkie pliki", "*.*")]
        )
        if not csv_path:
            return
        
        try:
            aggregated_stats = {}
            with open(csv_path, 'r', encoding='utf-8-sig') as f:
                # Assuming semicolon delimiter and matching the structure we generate
                reader = csv.DictReader(f, delimiter=';')
                
                # Species are columns between "Data analizy" and "Suma detekcji"
                species_cols = [col for col in reader.fieldnames if col not in ("Wideo", "Data analizy", "Suma detekcji")]
                
                for row in reader:
                    for species in species_cols:
                        try:
                            count = int(row.get(species, 0))
                            aggregated_stats[species] = aggregated_stats.get(species, 0) + count
                        except:
                            pass
            
            if not aggregated_stats:
                messagebox.showinfo("Informacja", "Brak danych detekcji w wybranym pliku CSV.")
                return
                
            self.create_plot(aggregated_stats, f"Statystyki z pliku: {os.path.basename(csv_path)}")
        except Exception as e:
            messagebox.showerror("Błąd", f"Nie udało się wczytać pliku CSV: {e}")

    def create_plot(self, data_dict, title):
        # Sort by count descending
        sorted_data = sorted(data_dict.items(), key=lambda x: x[1], reverse=True)
        species = [x[0] for x in sorted_data]
        counts = [x[1] for x in sorted_data]

        plt.figure(figsize=(10, 6))
        bars = plt.bar(species, counts, color='#3498db')
        
        plt.title(title, fontsize=14, fontweight='bold', pad=20)
        plt.xlabel("Gatunek / Obiekt", fontsize=11)
        plt.ylabel("Liczba detekcji", fontsize=11)
        plt.xticks(rotation=45, ha='right')
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        
        # Add labels on top of bars
        for bar in bars:
            yval = bar.get_height()
            plt.text(bar.get_x() + bar.get_width()/2, yval + 0.1, yval, ha='center', va='bottom', fontweight='bold')

        plt.tight_layout()
        plt.show()

    def on_show_filtered_results(self, filter_type):
        source = self.chart_source_var.get()
        data = []
        
        if source == "json":
            if not self.selected_json_files:
                messagebox.showwarning("Uwaga", "Najpierw dodaj pliki JSON do listy!")
                return
            
            for file_path in self.selected_json_files:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        json_data = json.load(f)
                    detections = {d["object"]: d["occurences"] for d in json_data.get("detections", [])}
                    data.append({"name": json_data.get("video_name", os.path.basename(file_path)), "detections": detections})
                except:
                    continue
        else:
            csv_path = filedialog.askopenfilename(
                title="Wybierz plik raportu CSV",
                filetypes=[("Pliki CSV", "*.csv"), ("Wszystkie pliki", "*.*")]
            )
            if not csv_path: return
            
            try:
                with open(csv_path, 'r', encoding='utf-8-sig') as f:
                    reader = csv.DictReader(f, delimiter=';')
                    species_cols = [col for col in reader.fieldnames if col not in ("Wideo", "Data analizy", "Suma detekcji")]
                    for row in reader:
                        detections = {}
                        for s in species_cols:
                            count = int(row.get(s, 0))
                            if count > 0: detections[s] = count
                        data.append({"name": row.get("Wideo", "Unknown"), "detections": detections})
            except Exception as e:
                messagebox.showerror("Błąd", f"Nie udało się wczytać pliku CSV: {e}")
                return

        filtered_list = []
        title = ""
        
        if filter_type == "empty":
            filtered_list = [v["name"] for v in data if not v["detections"]]
            title = "Filmy bez żadnych detekcji"
        elif filter_type == "no_birds":
            filtered_list = [v["name"] for v in data if "bird" not in v["detections"]]
            title = "Filmy bez detekcji ptaków (bird)"

        if not filtered_list:
            messagebox.showinfo("Informacja", f"Nie znaleziono filmów spełniających kryterium: {title}")
            return

        self.display_list_window(title, filtered_list)

    def display_list_window(self, title, items):
        win = tk.Toplevel(self.app.root)
        win.title(title)
        win.geometry("500x400")
        win.configure(bg="#1a1a1a")
        
        lbl = tk.Label(win, text=title, font=("Inter", 12, "bold"), bg="#1a1a1a", fg="#3498db", pady=10)
        lbl.pack()

        frame = tk.Frame(win, bg="#1a1a1a")
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        lb = tk.Listbox(frame, font=("Inter", 10), bg="#1e272e", fg="#ecf0f1", borderwidth=0, highlightthickness=0, yscrollcommand=scrollbar.set)
        for item in items:
            lb.insert(tk.END, item)
        lb.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=lb.yview)

        btn_close = tk.Button(win, text="Zamknij", command=win.destroy, bg="#34495e", fg="white", relief="flat", padx=20, pady=5)
        btn_close.pack(pady=10)
