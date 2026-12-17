import customtkinter as ctk

from ui import VideoPlayerApp
from ui.theme import configure_appearance, configure_ttk_styles


def main() -> None:
    configure_appearance()
    root = ctk.CTk()
    configure_ttk_styles(root)
    app = VideoPlayerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
