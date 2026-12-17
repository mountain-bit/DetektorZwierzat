import customtkinter as ctk

from ui import VideoPlayerApp
from ui.theme import configure_appearance


def main() -> None:
    configure_appearance()
    root = ctk.CTk()
    app = VideoPlayerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
