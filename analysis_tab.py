import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
from datetime import datetime
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

class JSONAnalysisTab:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.results_dir = "batch_results"
        self.current_view = None
        self.setup_ui()
        self.switch_to_json_view() # Default view

    def setup_ui(self):
        # 0. MAIN CONTAINER for Sidebar + Content
        self.main_container = tk.Frame(self.parent, bg="#1a1a1a")
        self.main_container.pack(fill="both", expand=True)

        # 1. NAVIGATION SIDEBAR (Left)
        self.nav_frame = tk.Frame(self.main_container, bg="#1e272e", width=150)
        self.nav_frame.pack(side="left", fill="y")
        self.nav_frame.pack_propagate(False)

        self.lbl_nav = tk.Label(self.nav_frame, text="ANALIZA", font=("Inter", 12, "bold"), bg="#1e272e", fg="#3498db")
        self.lbl_nav.pack(pady=20)

        self.btn_daily = tk.Button(
            self.nav_frame, text="📅 Dzienna", font=("Inter", 10), 
            bg="#2c3e50", fg="white", relief="flat", cursor="hand2",
            padx=10, pady=8, anchor="w", command=self.switch_to_daily_view
        )
        self.btn_daily.pack(fill="x", padx=10, pady=5)

        self.btn_monthly = tk.Button(
            self.nav_frame, text="🗓️ Miesięczna", font=("Inter", 10), 
            bg="#2c3e50", fg="white", relief="flat", cursor="hand2",
            padx=10, pady=8, anchor="w", command=self.switch_to_monthly_view
        )
        self.btn_monthly.pack(fill="x", padx=10, pady=5)

        # Standard button for JSON view (File list)
        self.btn_files = tk.Button(
            self.nav_frame, text="📁 Lista plików", font=("Inter", 10), 
            bg="#2c3e50", fg="white", relief="flat", cursor="hand2",
            padx=10, pady=8, anchor="w", command=self.switch_to_json_view
        )
        self.btn_files.pack(fill="x", padx=10, pady=5)

        # Folder selection button in sidebar
        tk.Label(self.nav_frame, text="FOLDER WYNIKÓW:", font=("Inter", 9), bg="#1e272e", fg="#7f8c8d").pack(pady=(20, 5))
        
        self.btn_change_results = tk.Button(
            self.nav_frame, text="📁 Zmień folder", font=("Inter", 10),
            bg="#34495e", fg="white", relief="flat", cursor="hand2",
            padx=10, pady=5, command=self.choose_results_dir
        )
        self.btn_change_results.pack(fill="x", padx=10, pady=5)

        # 2. CONTENT AREA (Right)
        self.content_frame = tk.Frame(self.main_container, bg="#2c3e50")
        self.content_frame.pack(side="left", fill="both", expand=True)

    def clear_content(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def choose_results_dir(self):
        directory = filedialog.askdirectory(initialdir=self.results_dir, title="Wybierz folder z wynikami JSON")
        if directory:
            self.results_dir = directory
            # Refresh current view
            if self.current_view == "daily":
                self.switch_to_daily_view()
            elif self.current_view == "json":
                self.switch_to_json_view()
            elif self.current_view == "monthly":
                self.switch_to_monthly_view()

    def switch_to_json_view(self):
        self.current_view = "json"
        self.clear_content()
        self.btn_files.config(bg="#3498db")
        self.btn_daily.config(bg="#2c3e50")
        self.btn_monthly.config(bg="#2c3e50")

        # Main layout: PanedWindow for list and details
        self.paned = tk.PanedWindow(self.content_frame, orient=tk.HORIZONTAL, bg="#2c3e50", sashwidth=4, borderwidth=0)
        self.paned.pack(fill="both", expand=True)

        # LEFT PANEL (within paned window): File List
        self.left_panel = tk.Frame(self.paned, bg="#2c3e50", width=250)
        self.paned.add(self.left_panel)

        self.lbl_files = tk.Label(self.left_panel, text="Pliki wyników", font=("Inter", 11, "bold"), bg="#2c3e50", fg="white")
        self.lbl_files.pack(pady=10)

        self.btn_refresh = tk.Button(
            self.left_panel, text="🔄 Odśwież", command=self.refresh_file_list,
            font=("Inter", 10), bg="#3498db", fg="white", relief="flat", cursor="hand2"
        )
        self.btn_refresh.pack(fill="x", padx=10, pady=(0, 10))

        self.list_frame = tk.Frame(self.left_panel, bg="#2c3e50")
        self.list_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.scrollbar = tk.Scrollbar(self.list_frame)
        self.scrollbar.pack(side="right", fill="y")

        self.files_listbox = tk.Listbox(
            self.list_frame, font=("Inter", 10), bg="#1e272e", fg="#ecf0f1",
            yscrollcommand=self.scrollbar.set, borderwidth=0, highlightthickness=0,
            selectbackground="#3498db"
        )
        self.files_listbox.pack(side="left", fill="both", expand=True)
        self.files_listbox.bind("<<ListboxSelect>>", self.on_file_select)
        self.scrollbar.config(command=self.files_listbox.yview)

        # RIGHT SIDE: Details View
        self.right_panel = tk.Frame(self.paned, bg="#1a1a1a")
        self.paned.add(self.right_panel)

        # Info Header Area
        self.info_frame = tk.Frame(self.right_panel, bg="#1a1a1a", padx=20, pady=20)
        self.info_frame.pack(fill="x")

        self.lbl_video = tk.Label(self.info_frame, text="Wideo: -", font=("Inter", 12, "bold"), bg="#1a1a1a", fg="white")
        self.lbl_video.pack(anchor="w")

        self.lbl_date = tk.Label(self.info_frame, text="Data analizy: -", font=("Inter", 10), bg="#1a1a1a", fg="#bdc3c7")
        self.lbl_date.pack(anchor="w", pady=2)

        self.lbl_model = tk.Label(self.info_frame, text="Model: -", font=("Inter", 10), bg="#1a1a1a", fg="#bdc3c7")
        self.lbl_model.pack(anchor="w")

        # Table for Detections
        self.table_frame = tk.Frame(self.right_panel, bg="#1a1a1a", padx=20, pady=0)
        self.table_frame.pack(fill="both", expand=True, pady=(0, 20))

        columns = ("object", "count", "avg_conf", "max_conf")
        self.tree = ttk.Treeview(self.table_frame, columns=columns, show="headings")
        
        # Define headings
        self.tree.heading("object", text="Klasa (Obiekt)")
        self.tree.heading("count", text="Ilość")
        self.tree.heading("avg_conf", text="Średnia pewność")
        self.tree.heading("max_conf", text="Max pewność")

        # Define columns
        self.tree.column("object", width=150)
        self.tree.column("count", width=80, anchor="center")
        self.tree.column("avg_conf", width=120, anchor="center")
        self.tree.column("max_conf", width=120, anchor="center")

        self.tree_scroll = tk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.tree_scroll.set)

        self.tree.pack(side="left", fill="both", expand=True)
        self.tree_scroll.pack(side="right", fill="y")
        
        self.refresh_file_list()

    def switch_to_daily_view(self):
        self.current_view = "daily"
        self.clear_content()
        self.btn_files.config(bg="#2c3e50")
        self.btn_daily.config(bg="#3498db")
        self.btn_monthly.config(bg="#2c3e50")

        self.daily_frame = tk.Frame(self.content_frame, bg="#1a1a1a", padx=20, pady=20)
        self.daily_frame.pack(fill="both", expand=True)

        self.lbl_title = tk.Label(self.daily_frame, text="Analiza dzienna", font=("Inter", 14, "bold"), bg="#1a1a1a", fg="white")
        self.lbl_title.pack(anchor="w", pady=(0, 10))

        # Date and Model selectors
        self.selectors_frame = tk.Frame(self.daily_frame, bg="#1a1a1a")
        self.selectors_frame.pack(fill="x", pady=5)

        # Date Selector
        tk.Label(self.selectors_frame, text="Data:", bg="#1a1a1a", fg="white").pack(side="left", padx=(0, 5))
        dates = self.get_available_dates()
        self.combo_date = ttk.Combobox(self.selectors_frame, values=dates, state="readonly", width=12)
        self.combo_date.pack(side="left", padx=(0, 15))
        if dates:
            self.combo_date.set(dates[0])
            self.combo_date.bind("<<ComboboxSelected>>", lambda e: self.show_daily_chart())

        # Model Selector
        tk.Label(self.selectors_frame, text="Model:", bg="#1a1a1a", fg="white").pack(side="left", padx=(0, 5))
        available_models = ["(Wszystkie)"] + self.get_available_models_in_results()
        self.combo_model_filter = ttk.Combobox(self.selectors_frame, values=available_models, state="readonly", width=20)
        self.combo_model_filter.pack(side="left", padx=(0, 10))
        self.combo_model_filter.set("(Wszystkie)")
        self.combo_model_filter.bind("<<ComboboxSelected>>", lambda e: self.show_daily_chart())

        self.btn_show = tk.Button(
            self.selectors_frame, text="🔄 Odśwież", command=self.show_daily_chart,
            font=("Inter", 10), bg="#27ae60", fg="white", relief="flat", padx=10
        )
        self.btn_show.pack(side="left", padx=10)

        # Chart area
        self.chart_container = tk.Frame(self.daily_frame, bg="#1a1a1a")
        self.chart_container.pack(fill="both", expand=True, pady=20)
        
        if dates:
            self.show_daily_chart()

    def get_available_models_in_results(self):
        models = set()
        if not os.path.exists(self.results_dir):
            return []
        for file in os.listdir(self.results_dir):
            if file.endswith(".json"):
                try:
                    with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        model = data.get("model_used", "")
                        if model:
                            models.add(model)
                except:
                    continue
        return sorted(list(models))

    def get_available_dates(self):
        dates = set()
        if not os.path.exists(self.results_dir):
            return []
        for file in os.listdir(self.results_dir):
            if file.endswith(".json"):
                try:
                    with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        date_str = data.get("analysis_date", "")
                        if date_str:
                            date_only = date_str.split(" ")[0]
                            dates.add(date_only)
                except:
                    continue
        return sorted(list(dates), reverse=True)

    def show_daily_chart(self):
        # Clear chart container
        for widget in self.chart_container.winfo_children():
            widget.destroy()

        selected_date = self.combo_date.get()
        selected_model = self.combo_model_filter.get()
        if not selected_date:
            return

        # Data aggregation: hourly buckets
        # {hour: {label: count}}
        hourly_data = {h: {} for h in range(24)}
        
        for file in os.listdir(self.results_dir):
            if file.endswith(".json"):
                try:
                    with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        analysis_date = data.get("analysis_date", "")
                        model_used = data.get("model_used", "")
                        
                        # Filter by date and model
                        if selected_date in analysis_date:
                            if selected_model != "(Wszystkie)" and model_used != selected_model:
                                continue
                                
                            # Extract hour
                            dt = datetime.strptime(analysis_date, "%Y-%m-%d %H:%M:%S")
                            hour = dt.hour
                            
                            for det in data.get("detections", []):
                                label = det.get("object")
                                count = det.get("occurences", 0)
                                if label:
                                     hourly_data[hour][label] = hourly_data[hour].get(label, 0) + count
                except:
                    continue

        # Prepare data for plotting
        labels = set()
        for h in hourly_data:
            for l in hourly_data[h]:
                labels.add(l)
        
        labels = sorted(list(labels))
        if not labels:
            tk.Label(self.chart_container, text="Brak danych dla wybranej daty.", bg="#1a1a1a", fg="#7f8c8d").pack()
            return

        fig, ax = plt.subplots(figsize=(10, 5), facecolor="#1a1a1a")
        ax.set_facecolor("#1a1a1a")
        
        hours = range(24)
        bottom = [0] * 24
        
        for label in labels:
            vals = [hourly_data[h].get(label, 0) for h in hours]
            ax.bar(hours, vals, bottom=bottom, label=label)
            bottom = [b + v for b, v in zip(bottom, vals)]

        ax.set_title(f"Aktywność w dniu {selected_date}", color="white", fontname="Inter", fontsize=12)
        ax.set_xlabel("Godzina", color="white")
        ax.set_ylabel("Ilość wykryć", color="white")
        ax.set_xticks(hours)
        ax.tick_params(colors="white")
        ax.legend(facecolor="#2c3e50", edgecolor="none", labelcolor="white")
        
        # Remove spines
        for spine in ax.spines.values():
            spine.set_edgecolor("#7f8c8d")

        canvas = FigureCanvasTkAgg(fig, master=self.chart_container)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        
        # Close the figure to free memory (it's already drawn on the canvas)
        plt.close(fig)

    def switch_to_monthly_view(self):
        self.current_view = "monthly"
        self.clear_content()
        self.btn_files.config(bg="#2c3e50")
        self.btn_daily.config(bg="#2c3e50")
        self.btn_monthly.config(bg="#3498db")

        tk.Label(
            self.content_frame, text="Analiza miesięczna (Wkrótce...)", 
            font=("Inter", 14), bg="#2c3e50", fg="#7f8c8d"
        ).pack(expand=True)

    def refresh_file_list(self):
        if not hasattr(self, 'files_listbox') or not self.files_listbox.winfo_exists():
            return
        self.files_listbox.delete(0, tk.END)
        if not os.path.exists(self.results_dir):
            return
        
        files = [f for f in os.listdir(self.results_dir) if f.endswith(".json")]
        for f in sorted(files, reverse=True):
            self.files_listbox.insert(tk.END, f)

    def on_file_select(self, event):
        selection = self.files_listbox.curselection()
        if selection:
            filename = self.files_listbox.get(selection[0])
            path = os.path.join(self.results_dir, filename)
            self.load_analysis_data(path)

    def load_analysis_data(self, path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Update Labels
            self.lbl_video.config(text=f"Wideo: {data.get('video_name', '-')}")
            self.lbl_date.config(text=f"Data analizy: {data.get('analysis_date', '-')}")
            self.lbl_model.config(text=f"Model: {data.get('model_used', '-')}")

            # Clear and Fill Table
            for item in self.tree.get_children():
                self.tree.delete(item)

            detections = data.get("detections", [])
            for d in detections:
                self.tree.insert("", tk.END, values=(
                    d.get("object", "-"),
                    d.get("occurences", 0),
                    f"{d.get('avg_confidence', 0)*100:.1f}%",
                    f"{d.get('max_confidence', 0)*100:.1f}%"
                ))

        except Exception as e:
            messagebox.showerror("Błąd", f"Nie można wczytać pliku: {e}")
