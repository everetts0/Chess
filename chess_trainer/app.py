"""Chess Trainer v2 - modern dark UI with Play, Coach, Openings and Puzzles."""
import math
import queue
import threading
import tkinter as tk
from tkinter import ttk

from chess_trainer import coach as C
from chess_trainer.engine import Board, choose_move, analyse, move_score
from chess_trainer.openings import OPENINGS, build_line
from chess_trainer.puzzles import PUZZLES
from chess_trainer.ui import (
    BG, NAV, PANEL, CARD, CARD2, LINE, ACCENT, TEXT, SOFT, MUTED, FONT, GRADE_COL,
    FlatButton, NavButton, Segmented, card, setup_tags, style_ttk)

# ---- board colours
LIGHT_SQ, DARK_SQ = "#dcecf7", "#5a86a6"
LAST_L, LAST_D = "#bfe3f6", "#6aa6c8"
SEL_C, CHECK_C = "#38bdf8", "#f87171"
HINT_C = "#fbbf24"
MARK_C = "#0f3a57"
GLYPH = {"K": "\u265a", "Q": "\u265b", "R": "\u265c", "B": "\u265d", "N": "\u265e", "P": "\u265f"}

LEVELS_UI = ["Beginner", "Club", "Strong"]
SIDE_W, NAV_W = 400, 214
TITLES = {
    "play": ("Play", "Practice against the computer."),
    "coach": ("Coach", "Play the computer with a coach beside you."),
    "openings": ("Openings", "Learn the moves everybody plays."),
    "puzzles": ("Puzzles", "Find the winning move."),
}
END_TEXT = {
    "stalemate": "Draw by stalemate.",
    "fifty": "Draw by the 50-move rule.",
    "repetition": "Draw by threefold repetition.",
    "insufficient": "Draw: not enough material to win.",
}


def _dark_titlebar(root):
    """Windows 10/11: ask for a dark title bar (harmless elsewhere)."""
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


class _Analysis:
    """Background analysis of one position (used by the coach)."""

    def __init__(self, board, ply):
        self.board, self.ply, self.turn = board, ply, board.turn
        self.event = threading.Event()
        self.result = (None, 0, 0)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            self.result = analyse(self.board, 4, 2.5)
        except Exception:
            self.result = (None, 0, 0)
        self.event.set()


class ChessTrainerApp:
    def __init__(self, root):
        self.root = root
        try:
            self.S = max(1.0, root.winfo_fpixels("1i") / 96.0)
        except Exception:
            self.S = 1.0
        root.title("Chess Trainer")
        root.configure(bg=BG)
        root.geometry("%dx%d" % (int(1380 * self.S), int(880 * self.S)))
        root.minsize(int(1100 * self.S), int(720 * self.S))
        self.fullscreen = False
        root.bind("<F11>", lambda e: self.toggle_fullscreen())
        root.bind("<Escape>", lambda e: self.exit_fullscreen())
        style_ttk(root)

        # --- shared state
        self.mode = "play"
        self.board = Board()
        self.player = "w"
        self.flipped = False
        self.sel, self.targets, self.last, self.hint = None, [], None, None
        self.log = []
        self.start_full, self.start_turn = 1, "w"
        self.thinking = False
        self.over = False
        self.gen = 0
        self.geo = (76, 0, 0)
        self.pending_start = None
        # coach
        self.analysis, self.hint_pending, self.eval_cp = None, False, None
        self.coach_stats, self.shown_tips = {}, set()
        # openings
        self.op, self.op_line, self.op_step, self.op_wrong = OPENINGS[0], [], 0, 0
        self.visible_ops, self.lesson_msgs = list(OPENINGS), []
        self.op_cache = {}
        # puzzles
        self.puzzle_i, self.line, self.step, self.solved = 0, [], 0, False
        self.pz_done = set()

        self.color_var = tk.StringVar(value="White")
        self.level_var = tk.StringVar(value=LEVELS_UI[1])
        self.filter_var = tk.StringVar(value="All")
        self.style_var = tk.StringVar(value="Learn")

        self._build_ui()
        self.set_mode("play")
        _dark_titlebar(root)

    # =================================================================== UI build
    def _build_ui(self):
        root = self.root
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(0, weight=1)
        self._build_nav(root)
        center = tk.Frame(root, bg=BG)
        center.grid(row=0, column=1, sticky="nsew")
        self.canvas = tk.Canvas(center, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<Button-1>", self.on_click)
        side = tk.Frame(root, bg=PANEL, width=int(SIDE_W * self.S))
        side.grid(row=0, column=2, sticky="ns")
        side.pack_propagate(False)
        self._build_side(side)

    def _build_nav(self, root):
        nav = tk.Frame(root, bg=NAV, width=int(NAV_W * self.S))
        nav.grid(row=0, column=0, sticky="ns")
        nav.pack_propagate(False)
        tk.Label(nav, text="\u265e", font=("Segoe UI Symbol", 30), bg=NAV, fg=ACCENT).pack(anchor="w", padx=22, pady=(26, 0))
        tk.Label(nav, text="Chess Trainer", font=(FONT, 15, "bold"), bg=NAV, fg=TEXT).pack(anchor="w", padx=22)
        tk.Label(nav, text="VERSION 2", font=(FONT, 8, "bold"), bg=NAV, fg=MUTED).pack(anchor="w", padx=22, pady=(0, 6))
        tk.Frame(nav, bg=LINE, height=1).pack(fill="x", padx=18, pady=16)
        self.nav = {}
        for key, glyph, label in (("play", "\u265e", "Play"), ("coach", "\u265b", "Coach"),
                                  ("openings", "\u265d", "Openings"), ("puzzles", "\u265c", "Puzzles")):
            b = NavButton(nav, glyph, label, lambda k=key: self.set_mode(k))
            b.pack(fill="x")
            self.nav[key] = b
        self.fs_btn = FlatButton(nav, "Full screen   F11", self.toggle_fullscreen)
        self.fs_btn.pack(side="bottom", fill="x", padx=18, pady=18)

    def _build_side(self, side):
        wrap = int((SIDE_W - 90) * self.S)
        self.title_lbl = tk.Label(side, text="", font=(FONT, 22, "bold"), bg=PANEL, fg=TEXT)
        self.title_lbl.pack(anchor="w", padx=20, pady=(24, 0))
        self.sub_lbl = tk.Label(side, text="", font=(FONT, 10), bg=PANEL, fg=MUTED)
        self.sub_lbl.pack(anchor="w", padx=20)

        sc = card(side)
        sc.pack(fill="x", padx=20, pady=(14, 8))
        tk.Frame(sc, bg=ACCENT, width=4).pack(side="left", fill="y")
        self.status = tk.Label(sc, text="", bg=CARD, fg=TEXT, font=(FONT, 11, "bold"), justify="left",
                               anchor="w", wraplength=wrap, padx=12, pady=10)
        self.status.pack(side="left", fill="x", expand=True)

        mv = tk.Frame(side, bg=PANEL)
        mv.pack(side="bottom", fill="x", padx=20, pady=(6, 18))
        tk.Label(mv, text="MOVES", font=(FONT, 8, "bold"), bg=PANEL, fg=MUTED).pack(anchor="w")
        box = card(mv)
        box.pack(fill="x")
        self.moves_text = tk.Text(box, height=5, state="disabled", wrap="word", bg=CARD, fg=SOFT,
                                  bd=0, highlightthickness=0, padx=10, pady=8, font=("Consolas", 10))
        sb = ttk.Scrollbar(box, orient="vertical", style="Dark.Vertical.TScrollbar", command=self.moves_text.yview)
        self.moves_text.config(yscrollcommand=sb.set)
        self.moves_text.pack(side="left", fill="x", expand=True)
        sb.pack(side="right", fill="y")

        self.mode_box = tk.Frame(side, bg=PANEL)
        self.mode_box.pack(fill="both", expand=True, padx=20)
        self.mode_frames = {
            "play": self._build_play(), "coach": self._build_coach(),
            "openings": self._build_openings(), "puzzles": self._build_puzzles(),
        }

    # ---- small builders
    def _frame(self):
        return tk.Frame(self.mode_box, bg=PANEL)

    def _label(self, parent, text):
        return tk.Label(parent, text=text, font=(FONT, 9, "bold"), bg=PANEL, fg=MUTED)

    def _options(self, parent):
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        self._label(row, "PLAY AS").grid(row=0, column=0, sticky="w")
        a = Segmented(row, ["White", "Black"], self.color_var)
        a.grid(row=0, column=1, padx=12, pady=4, sticky="w")
        self._label(row, "LEVEL").grid(row=1, column=0, sticky="w")
        b = Segmented(row, LEVELS_UI, self.level_var)
        b.grid(row=1, column=1, padx=12, pady=4, sticky="w")
        self.opt_widgets = getattr(self, "opt_widgets", []) + [a, b]

    def _actions(self, parent, specs):
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", pady=10)
        out = []
        for i, (text, cmd, style) in enumerate(specs):
            b = FlatButton(row, text, cmd, style)
            b.grid(row=0, column=i, padx=(0 if i == 0 else 4, 0), sticky="ew")
            row.grid_columnconfigure(i, weight=1, uniform="act")
            out.append(b)
        return out

    def _text_card(self, parent, **kw):
        c = card(parent)
        c.pack(fill="both", expand=True, pady=(0, 6))
        t = tk.Text(c, wrap="word", state="disabled", bg=CARD, fg=SOFT, bd=0, highlightthickness=0,
                    padx=12, pady=10, font=(FONT, 10), cursor="arrow", **kw)
        sb = ttk.Scrollbar(c, orient="vertical", style="Dark.Vertical.TScrollbar", command=t.yview)
        t.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        setup_tags(t)
        return t

    # ---- mode frames
    def _build_play(self):
        f = self._frame()
        self._options(f)
        self._actions(f, [("New game", self.new_game, "primary"), ("Undo", self.on_undo, "ghost"),
                          ("Flip", self.on_flip, "ghost")])
        c = card(f)
        c.pack(fill="x", pady=(4, 0))
        tk.Label(c, text="Play a normal game with no help.\nWant live guidance? Try Coach mode.",
                 bg=CARD, fg=SOFT, font=(FONT, 10), justify="left", anchor="w", padx=14, pady=12).pack(fill="x")
        return f

    def _build_coach(self):
        f = self._frame()
        self._options(f)
        btns = self._actions(f, [("New game", self.new_game, "ghost"), ("Ask coach", self.on_hint, "primary"),
                                 ("Undo", self.on_undo, "ghost"), ("Flip", self.on_flip, "ghost")])
        self.coach_btn = btns[1]
        self._label(f, "COACH").pack(anchor="w")
        self.feed = self._text_card(f)
        return f

    def _build_openings(self):
        f = self._frame()
        top = tk.Frame(f, bg=PANEL)
        top.pack(fill="x", pady=(4, 6))
        self._label(top, "SHOW").pack(side="left")
        Segmented(top, ["All", "White", "Black"], self.filter_var,
                  command=lambda v: self.refresh_op_list()).pack(side="left", padx=10)
        lc = card(f)
        lc.pack(fill="x")
        self.op_list = tk.Listbox(lc, height=6, bg=CARD, fg=TEXT, bd=0, highlightthickness=0,
                                  selectbackground=ACCENT, selectforeground="#04131d",
                                  activestyle="none", exportselection=False, font=(FONT, 10))
        sb = ttk.Scrollbar(lc, orient="vertical", style="Dark.Vertical.TScrollbar", command=self.op_list.yview)
        self.op_list.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.op_list.pack(side="left", fill="x", expand=True, padx=4, pady=4)
        self.op_list.bind("<<ListboxSelect>>", lambda e: self.on_select_opening())
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", pady=8)
        self._label(row, "PRACTICE").pack(side="left")
        Segmented(row, ["Learn", "Quiz"], self.style_var, command=lambda v: self.new_game()).pack(side="left", padx=10)
        self.lesson = self._text_card(f)
        btns = self._actions(f, [("Restart", self.new_game, "ghost"), ("Hint", self.on_hint, "ghost"),
                                 ("Play on", self.play_on, "primary"), ("Flip", self.on_flip, "ghost")])
        self.playon_btn = btns[2]
        return f

    def _build_puzzles(self):
        f = self._frame()
        c = card(f)
        c.pack(fill="x", pady=(4, 0))
        self.pz_label = tk.Label(c, text="", bg=CARD, fg=SOFT, font=(FONT, 10), justify="left", anchor="w",
                                 wraplength=int((SIDE_W - 90) * self.S), padx=14, pady=12)
        self.pz_label.pack(fill="x")
        self._actions(f, [("Hint", self.on_hint, "ghost"), ("Retry", self.new_game, "ghost"),
                          ("Next puzzle", self.on_next_puzzle, "primary")])
        return f

    # ================================================================ mode / window
    def set_mode(self, m):
        self.mode = m
        for k, b in self.nav.items():
            b.set_active(k == m)
        for fr in self.mode_frames.values():
            fr.pack_forget()
        self.mode_frames[m].pack(fill="both", expand=True)
        self.title_lbl.config(text=TITLES[m][0])
        self.sub_lbl.config(text=TITLES[m][1])
        for w in getattr(self, "opt_widgets", []):
            w.refresh()
        if m == "openings":
            self.refresh_op_list(restart=False)
        self.new_game()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)
        self.fs_btn.config(text="Exit full screen   Esc" if self.fullscreen else "Full screen   F11")

    def exit_fullscreen(self):
        if self.fullscreen:
            self.toggle_fullscreen()

    def set_status(self, text):
        self.status.config(text=text)

    def level(self):
        return LEVELS_UI.index(self.level_var.get()) + 1

    # ================================================================== new game
    def new_game(self):
        self.gen += 1
        self.thinking, self.over = False, False
        self.sel, self.targets, self.last, self.hint = None, [], None, None
        self.log = []
        self.analysis, self.hint_pending, self.eval_cp = None, False, None
        self.start_full, self.start_turn = 1, "w"
        if self.mode in ("play", "coach"):
            self._start_vs_computer()
        elif self.mode == "openings":
            self._start_opening()
        else:
            self._start_puzzle()
        self.refresh_movelist()
        self.draw()

    def _start_vs_computer(self):
        if self.pending_start:
            fen, self.player = self.pending_start
            self.pending_start = None
            self.board = Board(fen)
            self.color_var.set("White" if self.player == "w" else "Black")
            for w in getattr(self, "opt_widgets", []):
                w.refresh()
        else:
            self.board = Board()
            self.player = "w" if self.color_var.get() == "White" else "b"
        self.flipped = self.player == "b"
        self.start_full, self.start_turn = self.board.full, self.board.turn
        self.coach_stats, self.shown_tips = {}, set()
        if self.mode == "coach":
            self.clear_feed()
            self.say("Hi, I'm your coach",
                     "Play your move. I'll grade every move you make, warn you about threats and "
                     "tell you why the computer moved. Press Ask coach any time for a suggestion.", "best")
        if self.board.turn != self.player:
            self.ai_turn()
        else:
            self.set_status("Your move.")
            if self.mode == "coach":
                self.start_analysis()

    def on_flip(self):
        self.flipped = not self.flipped
        self.draw()

    def on_undo(self):
        if self.thinking or self.mode not in ("play", "coach") or not self.log:
            return
        self.gen += 1
        self.over, self.hint, self.hint_pending = False, None, False
        while self.log:
            self.log.pop()
            self.board.unmake()
            if self.board.turn == self.player:
                break
        self.last = (self.log[-1][0].frm, self.log[-1][0].to) if self.log else None
        self.sel, self.targets = None, []
        self.refresh_movelist()
        self.draw()
        if self.board.turn != self.player:
            self.ai_turn()
        else:
            self.set_status("Your move.")
            if self.mode == "coach":
                self.say("Taken back", "No problem. Try a different move.", "info")
                self.start_analysis()

    # ==================================================================== drawing
    def display_to_idx(self, row, col):
        return (7 - row) * 8 + (7 - col) if self.flipped else row * 8 + col

    def idx_xy(self, idx):
        sq, x0, y0 = self.geo
        r, c = divmod(idx, 8)
        if self.flipped:
            r, c = 7 - r, 7 - c
        return x0 + c * sq, y0 + r * sq

    def draw(self):
        c, bd = self.canvas, self.board
        w, h = c.winfo_width(), c.winfo_height()
        c.delete("all")
        if w < 60 or h < 60:
            return
        coach = self.mode == "coach"
        bar, gap, pad = (int(16 * self.S), int(34 * self.S), int(40 * self.S)) if coach else (0, 0, int(40 * self.S))
        sq = max(24, min((w - 2 * pad - bar - gap) // 8, (h - 2 * pad) // 8))
        bw = sq * 8
        x0 = (w - (bw + bar + gap)) // 2 + bar + gap
        y0 = (h - bw) // 2
        self.geo = (sq, x0, y0)

        c.create_rectangle(x0 - 8, y0 - 8, x0 + bw + 8, y0 + bw + 8, fill=CARD, outline=LINE, width=2)
        chk = bd.king_square(bd.turn) if bd.in_check() else None
        for idx in range(64):
            px, py = self.idx_xy(idx)
            r, col = divmod(idx, 8)
            light = (r + col) % 2 == 0
            color = LIGHT_SQ if light else DARK_SQ
            if self.last and idx in self.last:
                color = LAST_L if light else LAST_D
            if idx == self.sel:
                color = SEL_C
            if idx == chk:
                color = CHECK_C
            c.create_rectangle(px, py, px + sq, py + sq, fill=color, outline=color)

        small = ("Segoe UI", max(8, int(sq * 0.14)), "bold")
        for i in range(8):
            fidx = i if not self.flipped else 7 - i
            c.create_text(x0 + i * sq + sq / 2, y0 + bw + 20, text="abcdefgh"[fidx], fill=MUTED, font=small)
            ridx = 8 - i if not self.flipped else i + 1
            c.create_text(x0 - 20, y0 + i * sq + sq / 2, text=str(ridx), fill=MUTED, font=small)

        font = ("Segoe UI Symbol", -int(sq * 0.72))
        o = max(1.0, sq / 50.0)
        for idx in range(64):
            p = bd.board[idx]
            if p == ".":
                continue
            px, py = self.idx_xy(idx)
            cx, cy = px + sq / 2, py + sq / 2 + 1
            g = GLYPH[p.upper()]
            if p.isupper():
                for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (-o, -o), (o, o), (-o, o), (o, -o)):
                    c.create_text(cx + dx, cy + dy, text=g, font=font, fill="#0a2233")
                c.create_text(cx, cy, text=g, font=font, fill="#ffffff")
            else:
                for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o)):
                    c.create_text(cx + dx, cy + dy, text=g, font=font, fill="#8fd6fb")
                c.create_text(cx, cy, text=g, font=font, fill="#06121c")

        for m in self.targets:
            px, py = self.idx_xy(m.to)
            cx, cy = px + sq / 2, py + sq / 2
            if bd.is_capture(m):
                rr = sq * 0.42
                c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=MARK_C, width=max(3, int(sq / 18)))
            else:
                rr = sq * 0.13
                c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, fill=MARK_C, outline="")

        if self.hint:
            (ax, ay), (bx, by) = self.idx_xy(self.hint[0]), self.idx_xy(self.hint[1])
            c.create_line(ax + sq / 2, ay + sq / 2, bx + sq / 2, by + sq / 2, fill=HINT_C,
                          width=max(6, int(sq / 9)), arrow=tk.LAST,
                          arrowshape=(sq * 0.32, sq * 0.38, sq * 0.15))

        if coach:
            self._draw_eval_bar(x0 - gap - bar + int(8 * self.S), y0, bar, bw)

    def _draw_eval_bar(self, bx, y0, bar, bw):
        c = self.canvas
        cp = self.eval_cp if self.eval_cp is not None else 0
        frac = 0.5 + 0.5 * math.tanh(max(-1500, min(1500, cp)) / 450.0)
        frac = max(0.03, min(0.97, frac))
        c.create_rectangle(bx, y0, bx + bar, y0 + bw, fill="#0b141d", outline=LINE)
        white_h = bw * frac
        if self.flipped:
            c.create_rectangle(bx, y0, bx + bar, y0 + white_h, fill=ACCENT, outline="")
        else:
            c.create_rectangle(bx, y0 + bw - white_h, bx + bar, y0 + bw, fill=ACCENT, outline="")
        c.create_line(bx, y0 + bw / 2, bx + bar, y0 + bw / 2, fill=BG)
        label = C.fmt_eval(cp) if self.eval_cp is not None else "0.0"
        c.create_text(bx + bar / 2, y0 - 22, text=label, fill=ACCENT, font=("Segoe UI", 9, "bold"))
        c.create_text(bx + bar / 2, y0 + bw + 20, text="EVAL", fill=MUTED, font=("Segoe UI", 7, "bold"))

    def refresh_movelist(self):
        rows, cur = [], None
        num, turn = self.start_full, self.start_turn
        for _, san in self.log:
            if turn == "w":
                cur = ["%d. %s" % (num, san)]
                rows.append(cur)
            else:
                if cur is None:
                    cur = ["%d..." % num]
                    rows.append(cur)
                cur.append(san)
                cur = None
                num += 1
            turn = "b" if turn == "w" else "w"
        t = self.moves_text
        t.config(state="normal")
        t.delete("1.0", "end")
        t.insert("end", "\n".join("  ".join(r) for r in rows))
        t.see("end")
        t.config(state="disabled")

    # ===================================================================== helpers
    def commit(self, move):
        san = self.board.san(move)
        self.board.make(move)
        self.log.append((move, san))
        self.last = (move.frm, move.to)
        self.hint = None
        return san

    def after_move(self):
        """Redraw, detect game end. Returns True if the game is over."""
        self.refresh_movelist()
        self.draw()
        res = self.board.status()
        if res:
            self.over = True
            if res == "checkmate":
                winner = "Black" if self.board.turn == "w" else "White"
                self.set_status("Checkmate! %s wins." % winner)
            else:
                self.set_status(END_TEXT[res])
            return True
        return False

    def run_async(self, fn, cb):
        gen, q = self.gen, queue.Queue()
        threading.Thread(target=lambda: q.put(fn()), daemon=True).start()

        def poll():
            if gen != self.gen:
                return
            try:
                result = q.get_nowait()
            except queue.Empty:
                self.root.after(80, poll)
                return
            cb(result)
        self.root.after(80, poll)

    def ask_promotion(self):
        win = tk.Toplevel(self.root)
        win.title("Promote to")
        win.configure(bg=BG)
        win.transient(self.root)
        win.resizable(False, False)
        choice = {"v": None}

        def pick(v):
            choice["v"] = v
            win.destroy()
        tk.Label(win, text="Promote your pawn to", bg=BG, fg=TEXT, font=(FONT, 11, "bold")).pack(padx=20, pady=(16, 8))
        for label, v in (("Queen", "q"), ("Rook", "r"), ("Bishop", "b"), ("Knight", "n")):
            FlatButton(win, label, lambda v=v: pick(v), "primary" if v == "q" else "ghost").pack(fill="x", padx=20, pady=3)
        tk.Frame(win, bg=BG, height=12).pack()
        try:
            win.geometry("+%d+%d" % (self.root.winfo_rootx() + 400, self.root.winfo_rooty() + 250))
        except Exception:
            pass
        win.grab_set()
        self.root.wait_window(win)
        return choice["v"]

    # ====================================================================== input
    def on_click(self, e):
        if self.thinking or self.over or self.board.turn != self.player:
            return
        sq, x0, y0 = self.geo
        col, row = (e.x - x0) // sq, (e.y - y0) // sq
        if not (0 <= col < 8 and 0 <= row < 8):
            return
        idx = self.display_to_idx(row, col)
        if self.sel is not None:
            cands = [m for m in self.targets if m.to == idx]
            if cands:
                move = cands[0]
                if len(cands) > 1:
                    promo = self.ask_promotion()
                    if promo is None:
                        return
                    move = next(m for m in cands if m.promo == promo)
                self.sel, self.targets = None, []
                self.user_move(move)
                return
        p = self.board.board[idx]
        if p != "." and p.isupper() == (self.board.turn == "w"):
            self.sel = idx
            self.targets = [m for m in self.board.legal_moves() if m.frm == idx]
        else:
            self.sel, self.targets = None, []
        self.draw()

    def user_move(self, move):
        if self.mode == "puzzles":
            self.puzzle_user_move(move)
        elif self.mode == "openings":
            self.op_user_move(move)
        elif self.mode == "coach":
            self.coach_user_move(move)
        else:
            self.play_user_move(move)

    def on_hint(self):
        if self.thinking or self.over or self.board.turn != self.player:
            return
        if self.mode == "coach":
            self.coach_hint()
        elif self.mode == "openings":
            mv, san, _ = self.op_line[self.op_step]
            self.hint = (mv.frm, mv.to)
            self.lesson_push("Hint", "The book move is %s." % san, "info")
            self.draw()
        elif self.mode == "puzzles":
            mv = self.board.parse_uci(self.line[self.step])
            self.hint = (mv.frm, mv.to)
            self.draw()

    # ============================================================ play vs computer
    def play_user_move(self, move):
        self.commit(move)
        if not self.after_move():
            self.ai_turn()

    def ai_turn(self):
        self.thinking = True
        self.set_status("Computer is thinking...")
        snap, lvl = self.board.copy(), self.level()
        self.run_async(lambda: choose_move(snap, lvl), self.ai_done)

    def ai_done(self, mv):
        self.thinking = False
        if mv is None:
            return
        why = C.describe_move(self.board, mv) if self.mode == "coach" else ""
        san = self.commit(mv)
        over = self.after_move()
        if self.mode == "coach":
            self.coach_after_ai(san, why, over)
        elif not over:
            self.set_status(("Check! " if self.board.in_check() else "") + "Your move.")

    # ===================================================================== coach
    def clear_feed(self):
        self.feed.config(state="normal")
        self.feed.delete("1.0", "end")
        self.feed.config(state="disabled")

    def say(self, title, body, tag="info"):
        t = self.feed
        t.config(state="normal")
        t.insert("end", "\u25cf " + title + "\n", ("title_" + tag,))
        t.insert("end", body + "\n", ("body",))
        t.config(state="disabled")
        t.see("end")

    def start_analysis(self):
        if self.mode != "coach" or self.over or self.board.turn != self.player:
            return
        an = _Analysis(self.board.copy(), len(self.log))
        self.analysis = an
        self._poll_analysis(an, self.gen)

    def _poll_analysis(self, an, gen):
        if gen != self.gen:
            return
        if not an.event.is_set():
            self.root.after(150, lambda: self._poll_analysis(an, gen))
            return
        best, score, _ = an.result
        if best is not None and an.ply == len(self.log):
            self.eval_cp = score if an.turn == "w" else -score
            self.draw()
            if self.hint_pending:
                self.hint_pending = False
                self.show_coach_hint(an)

    def coach_hint(self):
        an = self.analysis
        if an is not None and an.ply == len(self.log) and an.event.is_set() and an.result[0] is not None:
            self.show_coach_hint(an)
            return
        self.hint_pending = True
        self.set_status("Coach is thinking...")
        if an is None or an.ply != len(self.log):
            self.start_analysis()

    def show_coach_hint(self, an):
        best = an.result[0]
        san = self.board.san(best)
        self.hint = (best.frm, best.to)
        self.say("Coach suggests %s" % san, "I'd play %s: it %s." % (san, C.describe_move(self.board, best)), "best")
        self.set_status("Your move. The arrow shows the coach's idea.")
        self.draw()

    def coach_user_move(self, move):
        before, an, ply0 = self.board.copy(), self.analysis, len(self.log)
        self.commit(move)
        if self.after_move():
            self.coach_game_over()
            return
        self.thinking = True
        self.hint_pending = False
        self.set_status("Coach is reviewing your move...")

        def job():
            res = (None, 0, 0)
            if an is not None and an.ply == ply0:
                an.event.wait(timeout=10)
                if an.event.is_set():
                    res = an.result
            best, bscore, depth = res
            if best is None:
                best, bscore, depth = analyse(before, 3, 2.0)
            pscore = bscore if best == move else move_score(before, move, depth)
            return best, bscore, pscore
        self.run_async(job, lambda r: self.coach_reviewed(before, move, r))

    def coach_reviewed(self, before, move, r):
        best, bscore, pscore = r
        key, title, body = C.review_move(before, move, best, bscore, pscore)
        self.coach_stats[key] = self.coach_stats.get(key, 0) + 1
        self.say(title, body, key)
        self.ai_turn()

    def coach_after_ai(self, san, why, over):
        if over:
            self.coach_game_over()
            return
        me = self.player
        lines = ["The computer's %s %s." % (san, why)]
        if self.board.in_check():
            lines.append("You're in check, so you must deal with it first.")
        threats = C.threatened(self.board, me)
        for t in threats[:2]:
            lines.append(C.threat_text(self.board, me, t))
        if not threats and not self.board.in_check():
            tip = C.opening_tip(self.board, me, self.shown_tips)
            if tip:
                self.shown_tips.add(tip[0])
                lines.append("Tip: " + tip[1])
        self.say("Computer played %s" % san, " ".join(lines), "info")
        self.set_status(("Check! " if self.board.in_check() else "") + "Your move.")
        self.start_analysis()

    def coach_game_over(self):
        order = ("best", "excellent", "good", "inaccuracy", "mistake", "blunder")
        parts = ["%d %s" % (self.coach_stats[k], k) for k in order if self.coach_stats.get(k)]
        body = self.status.cget("text") + " "
        body += ("Your moves: " + ", ".join(parts) + ".") if parts else "Press New game to play again."
        self.say("Game over", body, "best")

    # =================================================================== openings
    def refresh_op_list(self, restart=True):
        f = self.filter_var.get()
        self.visible_ops = [o for o in OPENINGS if f == "All" or o["color"] == ("w" if f == "White" else "b")]
        lb = self.op_list
        lb.delete(0, "end")
        for o in self.visible_ops:
            lb.insert("end", "  %s   \u00b7   %s" % (o["name"], "White" if o["color"] == "w" else "Black"))
        if self.op in self.visible_ops:
            i = self.visible_ops.index(self.op)
        else:
            i = 0
            self.op = self.visible_ops[0]
        lb.selection_clear(0, "end")
        lb.selection_set(i)
        if restart and self.mode == "openings":
            self.new_game()

    def on_select_opening(self):
        sel = self.op_list.curselection()
        if sel:
            self.op = self.visible_ops[sel[0]]
            self.new_game()

    def _start_opening(self):
        op = self.op
        self.board = Board()
        self.player = op["color"]
        self.flipped = self.player == "b"
        if op["name"] not in self.op_cache:
            self.op_cache[op["name"]] = build_line(op)
        self.op_line = self.op_cache[op["name"]]
        self.op_step, self.op_wrong, self.lesson_msgs = 0, 0, []
        self.playon_btn.set_enabled(False)
        self.op_advance()

    def render_lesson(self):
        t = self.lesson
        op = self.op
        t.config(state="normal")
        t.delete("1.0", "end")
        t.insert("end", op["name"] + "\n", "h1")
        t.insert("end", "%s  \u00b7  %s  \u00b7  step %d of %d\n" % (
            "You play White" if op["color"] == "w" else "You play Black", op["eco"],
            min(self.op_step + 1, len(self.op_line)), len(self.op_line)), "sub")
        t.insert("end", op["idea"] + "\n", "body")
        for title, body, tag in self.lesson_msgs:
            t.insert("end", "\u25cf " + title + "\n", ("title_" + tag,))
            t.insert("end", body + "\n", "body")
        t.config(state="disabled")
        t.see("end")

    def lesson_push(self, title, body, tag="info"):
        self.lesson_msgs = (self.lesson_msgs + [(title, body, tag)])[-3:]
        self.render_lesson()

    def op_advance(self):
        if self.op_step >= len(self.op_line):
            self.op_complete()
            return
        mv, san, note = self.op_line[self.op_step]
        if self.board.turn == self.player:
            if self.style_var.get() == "Learn":
                self.hint = (mv.frm, mv.to)
                self.lesson_push("Your move: play %s" % san, note, "best")
                self.set_status("Play the highlighted move.")
            else:
                self.hint = None
                self.lesson_push("Your move", "What's the book move here? Use Hint if you're stuck.", "best")
                self.set_status("Quiz: play the book move.")
        else:
            self.thinking = True
            self.set_status("Opponent replies...")
            gen = self.gen
            self.root.after(700, lambda: self.op_reply(gen))
        self.draw()

    def op_reply(self, gen):
        if gen != self.gen:
            return
        mv, san, note = self.op_line[self.op_step]
        self.commit(mv)
        self.op_step += 1
        self.thinking = False
        self.refresh_movelist()
        self.lesson_push("Opponent played %s" % san, note, "info")
        self.op_advance()

    def op_user_move(self, move):
        exp, san, note = self.op_line[self.op_step]
        if move == exp:
            self.commit(move)
            self.op_step += 1
            self.refresh_movelist()
            self.lesson_push("Correct: %s" % san, note, "excellent")
            self.op_advance()
            return
        self.op_wrong += 1
        played = self.board.san(move)
        msg = "%s is a legal move, but it isn't the %s line." % (played, self.op["name"])
        if self.style_var.get() == "Learn" or self.op_wrong >= 2:
            self.hint = (exp.frm, exp.to)
            msg += " Look for the highlighted move: %s." % san
        else:
            msg += " Give it another try."
        self.lesson_push("Not the book move", msg, "mistake")
        self.draw()

    def op_complete(self):
        self.over = True
        self.thinking = False
        self.hint = None
        slips = "no slips" if self.op_wrong == 0 else "%d slip%s" % (self.op_wrong, "" if self.op_wrong == 1 else "s")
        self.lesson_push("Line complete!", "You've played the main line of the %s with %s. "
                         "Restart to practise it again, or press Play on to continue this game "
                         "against the computer with the coach." % (self.op["name"], slips), "excellent")
        self.set_status("Line complete. Nice work!")
        self.playon_btn.set_enabled(True)
        self.draw()

    def play_on(self):
        if self.mode != "openings" or not self.over:
            return
        self.pending_start = (self.board.fen(), self.player)
        self.set_mode("coach")

    # =================================================================== puzzles
    def on_next_puzzle(self):
        self.puzzle_i += 1
        self.new_game()

    def _start_puzzle(self):
        pz = PUZZLES[self.puzzle_i % len(PUZZLES)]
        self.board = Board(pz["fen"])
        self.player = self.board.turn
        self.flipped = self.player == "b"
        self.line, self.step, self.solved = pz["solution"].split(), 0, False
        self.start_full, self.start_turn = self.board.full, self.board.turn
        side = "White" if self.player == "w" else "Black"
        self.pz_label.config(text="Puzzle %d of %d  \u00b7  %s\n%s to move. %s\nSolved so far: %d of %d" % (
            self.puzzle_i % len(PUZZLES) + 1, len(PUZZLES), pz["title"], side, pz["goal"],
            len(self.pz_done), len(PUZZLES)))
        self.set_status("%s to move. Find the best move." % side)

    def puzzle_user_move(self, move):
        ok = move.uci() == self.line[self.step]
        if not ok and self.step == len(self.line) - 1:
            self.board.make(move)                      # any other checkmate counts too
            ok = self.board.status() == "checkmate"
            self.board.unmake()
        if not ok:
            self.set_status("Not quite. Try again, or press Hint.")
            self.draw()
            return
        self.commit(move)
        self.step += 1
        self.refresh_movelist()
        self.draw()
        if self.step >= len(self.line):
            self.over, self.solved = True, True
            self.pz_done.add(self.puzzle_i % len(PUZZLES))
            self.set_status("Solved! Press Next puzzle.")
            return
        self.thinking = True                           # block clicks during the reply
        self.set_status("Correct!")
        gen = self.gen
        self.root.after(600, lambda: self.puzzle_reply(gen))

    def puzzle_reply(self, gen):
        if gen != self.gen:
            return
        mv = self.board.parse_uci(self.line[self.step])
        self.thinking = False
        self.commit(mv)
        self.step += 1
        if not self.after_move():
            self.set_status("Your move.")
