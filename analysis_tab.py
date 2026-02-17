import tkinter as tk
from tkinter import ttk, messagebox
import json
import os

class JSONAnalysisTab:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.results_dir = "batch_results"
        self.setup_ui()
        self.refresh_file_list()

    def setup_ui(self):
        # Main layout: PanedWindow for list and details
        self.paned = tk.PanedWindow(self.parent, orient=tk.HORIZONTAL, bg="#2c3e50", sashwidth=4, borderwidth=0)
        self.paned.pack(fill="both", expand=True)

        # LEFT SIDE: File List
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

    def refresh_file_list(self):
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
