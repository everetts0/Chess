import tkinter as tk


def _crisp_text_on_windows():
    """Opt in to high-DPI so text and the board stay sharp on modern displays."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main():
    _crisp_text_on_windows()
    from chess_trainer.app import ChessTrainerApp
    root = tk.Tk()
    ChessTrainerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
