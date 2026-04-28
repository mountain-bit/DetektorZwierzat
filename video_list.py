import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk
from pyvidplayer2 import Video
import threading
import time
from static_ffmpeg import add_paths
import button_handlers
from datetime import datetime
from batch_tab import BatchTab
from analysis_tab import JSONAnalysisTab

# Fix for missing FFmpeg/FFprobe on Windows
add_paths()

class VideoPlayerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Detektor Wideo - Odtwarzacz z Dźwiękiem")
        self.root.geometry("1100x750")
        self.root.configure(bg="#1a1a1a")

        # Style for Tabs
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TNotebook", background="#1a1a1a", borderwidth=0)
        style.configure("TNotebook.Tab", background="#2c3e50", foreground="white", padding=[10, 5], font=("Inter", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#3498db")])

        # Variables
        self.current_directory = ""
        self.video_extensions = ('.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm')
        self.video = None
        self.current_video_path = ""
        self.running = True

        self.setup_ui()
        
        # Start background update loop
        self.update_loop()

    def setup_ui(self):
        # Create Notebook (Tabs)
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True)

        # TAB 1: Video Player
        self.tab_video = tk.Frame(self.notebook, bg="#1a1a1a")
        self.notebook.add(self.tab_video, text="🎥 Odtwarzanie filmów")

        # TAB 2: Batch Processing
        self.tab_batch = tk.Frame(self.notebook, bg="#1a1a1a")
        self.notebook.add(self.tab_batch, text="📦 Przetwarzanie wsadowe")

        # TAB 3: JSON Analysis
        self.tab_analysis = tk.Frame(self.notebook, bg="#1a1a1a")
        self.notebook.add(self.tab_analysis, text="📊 Analiza wyników")

        # --- SETUP TAB 1 (Video Player - Original UI) ---
        # PanedWindow for side-by-side layout (inside tab_video instead of root)
        self.paned = tk.PanedWindow(self.tab_video, orient=tk.HORIZONTAL, bg="#2c3e50", sashwidth=4, borderwidth=0)
        self.paned.pack(fill="both", expand=True)

        # LEFT PANEL: File List
        self.left_panel = tk.Frame(self.paned, bg="#2c3e50", width=300)
        self.paned.add(self.left_panel)

        self.btn_select = tk.Button(
            self.left_panel, text="📁 Wybierz folder", command=self.browse_directory,
            font=("Inter", 11, "bold"), bg="#3498db", fg="white",
            padx=10, pady=8, relief="flat", cursor="hand2"
        )
        self.btn_select.pack(fill="x", padx=10, pady=10)

        self.list_frame = tk.Frame(self.left_panel, bg="#2c3e50")
        self.list_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.scrollbar = tk.Scrollbar(self.list_frame)
        self.scrollbar.pack(side="right", fill="y")

        self.video_listbox = tk.Listbox(
            self.list_frame, font=("Inter", 10), bg="#1e272e", fg="#ecf0f1",
            yscrollcommand=self.scrollbar.set, borderwidth=0, highlightthickness=0,
            selectbackground="#3498db"
        )
        self.video_listbox.pack(side="left", fill="both", expand=True)
        self.video_listbox.bind("<<ListboxSelect>>", self.on_video_select)
        self.scrollbar.config(command=self.video_listbox.yview)

        # RIGHT PANEL: Video Player
        self.right_panel = tk.Frame(self.paned, bg="#1a1a1a")
        self.paned.add(self.right_panel)

        # Video Container (Fixed Size)
        self.video_container = tk.Frame(self.right_panel, width=800, height=450, bg="black")
        self.video_container.pack(pady=20, padx=20)
        self.video_container.pack_propagate(False)

        # Video Display Label
        self.video_canvas = tk.Label(self.video_container, bg="black")
        self.video_canvas.place(relx=0.5, rely=0.5, anchor="center")

        # Status Label
        self.status_label = tk.Label(
            self.right_panel, text="Wybierz plik wideo z listy", font=("Inter", 10),
            bg="#1a1a1a", fg="#bdc3c7"
        )
        self.status_label.pack(pady=5)
        
        self.metadata_label = tk.Label(
            self.right_panel, text="", font=("Inter", 9),
            bg="#1a1a1a", fg="#7f8c8d"
        )
        self.metadata_label.pack(pady=0)

        # Controls Frame
        self.controls_frame = tk.Frame(self.right_panel, bg="#1a1a1a")
        self.controls_frame.pack(fill="x", pady=10)

        self.btn_play_pause = tk.Button(
            self.controls_frame, text="▶ Play", command=self.toggle_play,
            font=("Inter", 11), bg="#27ae60", fg="white",
            width=10, relief="flat", cursor="hand2"
        )
        self.btn_play_pause.pack(side="left", padx=(150, 5)) # Adjusted padding to make room

        self.btn_stop = tk.Button(
            self.controls_frame, text="⏹ Stop", command=self.stop_video,
            font=("Inter", 11), bg="#c0392b", fg="white",
            width=10, relief="flat", cursor="hand2"
        )
        self.btn_stop.pack(side="left", padx=5)

        self.btn_info = tk.Button(
            self.controls_frame, text="ℹ Info", command=lambda: button_handlers.handle_info_button(self),
            font=("Inter", 11), bg="#34495e", fg="white",
            width=10, relief="flat", cursor="hand2"
        )
        self.btn_info.pack(side="left", padx=5)

        # Model selection dropdown
        self.model_label = tk.Label(self.controls_frame, text="Model:", bg="#1a1a1a", fg="white", font=("Inter", 10))
        self.model_label.pack(side="left", padx=(20, 5))

        self.model_files = self.get_available_models()
        self.model_selector = ttk.Combobox(self.controls_frame, values=self.model_files, state="readonly", width=15)
        self.model_selector.pack(side="left", padx=5)
        
        if "yolo26n.yaml" in self.model_files:
            self.model_selector.set("yolo26n.yaml")
        elif self.model_files:
            self.model_selector.set(self.model_files[0])

        # --- SETUP TAB 2 (Batch Processing) ---
        self.batch_module = BatchTab(self.tab_batch, self)

        # --- SETUP TAB 3 (JSON Analysis) ---
        self.analysis_module = JSONAnalysisTab(self.tab_analysis, self)

    def get_available_models(self):
        """Returns a list of .pt and .yaml files in the current directory."""
        files = os.listdir(".")
        models = [f for f in files if f.endswith(('.pt', '.yaml'))]
        return sorted(models)


    def browse_directory(self):
        directory = filedialog.askdirectory()
        if directory:
            self.current_directory = directory
            self.list_videos(directory)

    def list_videos(self, directory):
        self.video_listbox.delete(0, tk.END)
        try:
            files = os.listdir(directory)
            video_files = sorted([f for f in files if f.lower().endswith(self.video_extensions)])
            
            if not video_files:
                self.video_listbox.insert(tk.END, "Brak plików wideo.")
            else:
                for video in video_files:
                    self.video_listbox.insert(tk.END, video)
        except Exception as e:
            messagebox.showerror("Błąd", f"Nie można odczytać folderu: {e}")

    def on_video_select(self, event):
        selection = self.video_listbox.curselection()
        if selection:
            video_name = self.video_listbox.get(selection[0])
            if video_name != "Brak plików wideo.":
                path = os.path.join(self.current_directory, video_name)
                self.load_video(path)

    def load_video(self, path):
        if self.video:
            self.video.close()
            
        self.current_video_path = path
        try:
            # Load video but keep it paused initially
            self.video = Video(path)
            self.video.pause() 
            
            self.status_label.config(text=f"Wczytano: {os.path.basename(path)}")
            
            # Get and display modification time
            mtime = os.path.getmtime(path)
            dt_m = datetime.fromtimestamp(mtime)
            formatted_date = dt_m.strftime("%Y-%m-%d %H:%M:%S")
            self.metadata_label.config(text=f"Zmodyfikowano: {formatted_date}")
            self.btn_play_pause.config(text="▶ Play")
            
            # Ensure the first frame is loaded and displayed
            self.force_refresh()
        except Exception as e:
            messagebox.showerror("Błąd", f"Nie można załadować wideo: {e}")

    def force_refresh(self):
        """Robustly waits for the video library to load a frame and displays it."""
        if not self.video:
            return
            
        # Give the library some iterations to fetch the first frame
        for _ in range(15):
            self.video.update()
            self.root.update()
            frame = self.video.frame_data
            if frame is not None:
                self.update_canvas(frame)
                break
            time.sleep(0.02)

    def show_current_frame(self):
        if self.video:
            frame = self.video.frame_data
            if frame is not None:
                self.update_canvas(frame)

    def update_canvas(self, frame):
        target_width = 800
        target_height = 450
        
        # Color Fix: pyvidplayer2 backends may return BGR
        if len(frame.shape) == 3 and frame.shape[2] == 3:
            frame = frame[:, :, ::-1] # BGR to RGB
            
        img = Image.fromarray(frame)
        
        # Resize maintaining aspect ratio
        w, h = img.size
        aspect = w / h
        
        if target_width / target_height > aspect:
            new_h = target_height
            new_w = int(new_h * aspect)
        else:
            new_w = target_width
            new_h = int(new_w / aspect)
            
        if new_w > 0 and new_h > 0:
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        
        img_tk = ImageTk.PhotoImage(image=img)
        self.video_canvas.config(image=img_tk)
        self.video_canvas.image = img_tk

    def update_loop(self):
        if not self.running:
            return
            
        if self.video and not self.video.paused:
            if self.video.update():
                self.show_current_frame()
                
            if not self.video.active:
                self.stop_video()

        self.root.after(16, self.update_loop)

    def toggle_play(self):
        if not self.video:
            return
        
        self.video.toggle_pause()
        self.btn_play_pause.config(text="▶ Play" if self.video.paused else "⏸ Pause")

    def stop_video(self):
        if self.video:
            self.video.pause()
            self.video.seek(0)
            self.video.restart()
            self.force_refresh()
            self.btn_play_pause.config(text="▶ Play")
            self.status_label.config(text="Cofnięto do początku")

    def on_closing(self):
        self.running = False
        if self.video:
            self.video.close()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = VideoPlayerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


