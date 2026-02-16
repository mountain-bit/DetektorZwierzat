import tkinter as tk
from tkinter import messagebox
import threading
import time
from ultralytics import YOLO

class TrainingTab:
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.training_in_progress = False
        self.setup_ui()

    def setup_ui(self):
        self.container = tk.Frame(self.parent, bg="#1a1a1a")
        self.container.pack(expand=True)

        self.lbl_train = tk.Label(
            self.container, text="Trenowanie modelu YOLO (COCO)",
            font=("Inter", 18, "bold"), bg="#1a1a1a", fg="white"
        )
        self.lbl_train.pack(pady=(0, 20))

        self.btn_train = tk.Button(
            self.container, text="🚀 Trenuj Model COCO",
            command=self.handle_train_button,
            font=("Inter", 14, "bold"), bg="#e67e22", fg="white",
            padx=20, pady=10, relief="flat", cursor="hand2"
        )
        self.btn_train.pack()

        self.train_status = tk.Label(
            self.container, text="Gotowy do rozpoczęcia treningu na bazie COCO",
            font=("Inter", 10), bg="#1a1a1a", fg="#bdc3c7"
        )
        self.train_status.pack(pady=10)

    def handle_train_button(self):
        """
        Handler for starting model training.
        """
        if self.training_in_progress:
            messagebox.showinfo("Informacja", "Trening jest już w toku.")
            return

        confirmed = messagebox.askyesno("Potwierdzenie", "Czy na pewno chcesz rozpocząć trenowanie modelu na bazie COCO?")
        if not confirmed:
            return

        self.training_in_progress = True
        self.btn_train.config(state="disabled", text="⌛ Trenowanie...")
        self.train_status.config(text="Inicjalizacja YOLO i bazy COCO (wątek tła)...")

        def run_training():
            try:
                # Load a small model
                model = YOLO("yolo26n.pt") 
                
                self.app.root.after(0, lambda: self.train_status.config(text="Rozpoczynanie treningu: coco.yaml, 5 epok..."))
                
                # Perform actual training. 
                # Note: This will block the thread until finished.
                # 'coco8.yaml' is a very small dataset for demonstration.
                results = model.train(
                    data='coco.yaml', 
                    epochs=100, 
                    imgsz=640,
                    verbose=True
                )
                
                # Finalize
                self.app.root.after(0, self.finalize_train_ui)
                
            except Exception as e:
                self.app.root.after(0, lambda: messagebox.showerror("Błąd Treningu", f"Wystąpił błąd podczas treningu: {str(e)}"))
                self.app.root.after(0, self.reset_train_ui)

        threading.Thread(target=run_training, daemon=True).start()

    def finalize_train_ui(self):
        self.reset_train_ui()
        messagebox.showinfo("Sukces", "Trening na bazie COCO zakończony pomyślnie!")
        self.train_status.config(text="Trening zakończony.")

    def reset_train_ui(self):
        self.training_in_progress = False
        self.btn_train.config(state="normal", text="🚀 Trenuj Model COCO")
        if not self.train_status.cget("text").startswith("Trening zakończony"):
            self.train_status.config(text="Gotowy do rozpoczęcia treningu")
