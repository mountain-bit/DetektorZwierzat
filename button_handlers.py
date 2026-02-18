import threading
import os
from tkinter import messagebox
from ultralytics import YOLO

# Load model dynamically in the handler.

def handle_info_button(app):
    """
    Handler function that uses YOLO to predict objects in the current video.
    Runs in a background thread and saves an annotated video.
    """
    if not app.current_video_path:
        messagebox.showwarning("Uwaga", "Najpierw wybierz i wczytaj plik wideo!")
        return

    selected_model_name = app.model_selector.get()
    if not selected_model_name:
        messagebox.showwarning("Uwaga", "Wybierz model z listy!")
        return

    # Disable button and show status
    app.btn_info.config(state="disabled", text="⌛ Analiza...")
    app.status_label.config(text=f"Uruchamianie analizy YOLO ({selected_model_name})...")

    def run_prediction():
        try:
            # Load model dynamically inside the thread
            model = YOLO(selected_model_name)
            
            # Run prediction on the video file and SAVE the results
            # project/name helps organize output
            results = model.predict(
                source=app.current_video_path, 
                conf=0.25, 
                verbose=False, 
                save=True,
                project="detect",
                name="analiza",
                exist_ok=True, # Overwrites current 'analiza' folder each time
                device=0
            )
            
            detected_objects = set()
            save_path = ""
            
            for r in results:
                # Get the path where results are saved (from first frame/result)
                if not save_path and hasattr(r, 'save_dir'):
                    # The name of the saved file usually matches the source name
                    source_filename = os.path.basename(app.current_video_path)
                    # YOLOv8 often saves as .avi or .mp4 depending on backend
                    save_path = os.path.join(r.save_dir, source_filename)
                
                for c in r.boxes.cls:
                    detected_objects.add(model.names[int(c)])

            # Update UI from the main thread
            app.root.after(0, lambda: finalize_ui(detected_objects, save_path))
            
        except Exception as e:
            app.root.after(0, lambda: messagebox.showerror("Błąd YOLO", f"Wystąpił błąd podczas analizy: {str(e)}"))
            app.root.after(0, lambda: reset_ui())

    def finalize_ui(objects, path):
        reset_ui()
        
        info_msg = ""
        if objects:
            obj_list = ", ".join(sorted(list(objects)))
            info_msg = f"Na nagraniu wykryto: \n{obj_list}\n\n"
        else:
            info_msg = "Nie wykryto żadnych znanych obiektów.\n\n"
        
        if path:
            # Fix path for Windows display
            clean_path = os.path.normpath(path)
            info_msg += f"Zapisano wideo z oznaczeniami:\n{clean_path}"
        
        messagebox.showinfo("Wynik analizy YOLO", info_msg)
        
        if objects:
            app.status_label.config(text=f"Analiza zakończona. Wynik zapisany.")
        else:
            app.status_label.config(text="Analiza ukończona - brak wykryć.")

    def reset_ui():
        app.btn_info.config(state="normal", text="ℹ Info")
        if app.current_video_path:
            app.status_label.config(text=f"Wczytano: {os.path.basename(app.current_video_path)}")

    # Start detection in a separate thread
    threading.Thread(target=run_prediction, daemon=True).start()
