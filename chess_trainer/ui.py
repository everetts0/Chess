"""Theme colours and small flat widgets (pure Tkinter, no dependencies)."""
import tkinter as tk

# ---- palette: near-black surfaces + light blue accent
BG = "#05080c"
NAV = "#080d13"
PANEL = "#0b1119"
CARD = "#111a25"
CARD2 = "#172433"
LINE = "#1d2e40"
ACCENT = "#7dd3fc"
ACCENT_HOVER = "#b6ecff"
ON_ACCENT = "#04131d"
TEXT = "#e8f3fb"
SOFT = "#c3d4e3"
MUTED = "#7f93a8"
FONT = "Segoe UI"

GRADE_COL = {
    "best": "#7dd3fc", "excellent": "#4ade80", "good": "#93c5fd",
    "inaccuracy": "#facc15", "mistake": "#fb923c", "blunder": "#f87171",
    "info": "#cbd5e1",
}


class FlatButton(tk.Label):
    STYLES = {
        "primary": (ACCENT, ON_ACCENT, ACCENT_HOVER),
        "ghost": (CARD2, TEXT, "#223850"),
    }

    def __init__(self, parent, text, command=None, style="ghost", **kw):
        bg, fg, hov = self.STYLES[style]
        tk.Label.__init__(self, parent, text=text, bg=bg, fg=fg, font=(FONT, 9, "bold"),
                          padx=8, pady=8, cursor="hand2", **kw)
        self._fb = {"bg": bg, "fg": fg, "hov": hov, "cmd": command, "on": True}
        self.bind("<Enter>", self._fb_enter)
        self.bind("<Leave>", self._fb_leave)
        self.bind("<Button-1>", self._fb_click)

    def _fb_enter(self, _e):
        if self._fb["on"]:
            self.config(bg=self._fb["hov"])

    def _fb_leave(self, _e):
        self.config(bg=self._fb["bg"] if self._fb["on"] else CARD)

    def _fb_click(self, _e):
        if self._fb["on"] and self._fb["cmd"]:
            self._fb["cmd"]()

    def set_enabled(self, on):
        self._fb["on"] = on
        if on:
            self.config(bg=self._fb["bg"], fg=self._fb["fg"], cursor="hand2")
        else:
            self.config(bg=CARD, fg="#4b5d70", cursor="arrow")


class NavButton(tk.Frame):
    def __init__(self, parent, glyph, text, command):
        tk.Frame.__init__(self, parent, bg=NAV, cursor="hand2")
        self._strip = tk.Frame(self, bg=NAV, width=4)
        self._strip.pack(side="left", fill="y")
        self._icon = tk.Label(self, text=glyph, font=("Segoe UI Symbol", 16), bg=NAV, fg=MUTED, width=2)
        self._icon.pack(side="left", padx=(14, 4), pady=12)
        self._lbl = tk.Label(self, text=text, font=(FONT, 12, "bold"), bg=NAV, fg=MUTED, anchor="w")
        self._lbl.pack(side="left", fill="x", expand=True)
        self._active = False
        for w in (self, self._icon, self._lbl):
            w.bind("<Button-1>", lambda _e: command())
            w.bind("<Enter>", lambda _e: self._hover(True))
            w.bind("<Leave>", lambda _e: self._hover(False))

    def _paint(self, bg, fg, strip):
        for w in (self, self._icon, self._lbl):
            w.config(bg=bg)
        self._icon.config(fg=fg)
        self._lbl.config(fg=fg)
        self._strip.config(bg=strip)

    def _hover(self, on):
        if not self._active:
            self._paint("#0e1620" if on else NAV, TEXT if on else MUTED, NAV)

    def set_active(self, on):
        self._active = on
        if on:
            self._paint(CARD, ACCENT, ACCENT)
        else:
            self._paint(NAV, MUTED, NAV)


class Segmented(tk.Frame):
    """Row of pill options bound to a StringVar."""

    def __init__(self, parent, options, variable, command=None):
        tk.Frame.__init__(self, parent, bg=CARD2, highlightthickness=1, highlightbackground=LINE)
        self.var, self.cmd, self.labels = variable, command, {}
        for opt in options:
            lb = tk.Label(self, text=opt, font=(FONT, 9, "bold"), padx=11, pady=5, cursor="hand2")
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda _e, o=opt: self.select(o))
            self.labels[opt] = lb
        self.refresh()

    def select(self, opt):
        self.var.set(opt)
        self.refresh()
        if self.cmd:
            self.cmd(opt)

    def refresh(self):
        cur = self.var.get()
        for o, lb in self.labels.items():
            on = o == cur
            lb.config(bg=ACCENT if on else CARD2, fg=ON_ACCENT if on else MUTED)


def card(parent, **kw):
    return tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, **kw)


def setup_tags(t):
    t.tag_configure("h1", font=(FONT, 14, "bold"), foreground=TEXT, spacing3=2)
    t.tag_configure("sub", font=(FONT, 9, "bold"), foreground=ACCENT, spacing3=6)
    t.tag_configure("body", font=(FONT, 10), foreground=SOFT, spacing3=2)
    for k, col in GRADE_COL.items():
        t.tag_configure("title_" + k, font=(FONT, 10, "bold"), foreground=col, spacing1=8)


def style_ttk(root):
    """Dark scrollbars (the 'clam' theme honours colours on every OS)."""
    try:
        from tkinter import ttk
        st = ttk.Style(root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("Dark.Vertical.TScrollbar", background="#223850", troughcolor=PANEL,
                     bordercolor=PANEL, lightcolor="#223850", darkcolor="#223850",
                     arrowcolor=ACCENT, gripcount=0)
        st.map("Dark.Vertical.TScrollbar", background=[("active", "#2f4d6b")])
    except Exception:
        pass
