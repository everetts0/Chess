"""Chess rules engine + simple AI. Pure Python, no third-party dependencies.

Board layout: list of 64 chars, index 0 = a8 ... 63 = h1.
Uppercase = white, lowercase = black, '.' = empty.
"""
import random
import time
from collections import namedtuple

FILES = "abcdefgh"
START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

KNIGHT_D = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
KING_D = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
ROOK_D = [(-1, 0), (1, 0), (0, -1), (0, 1)]
BISHOP_D = [(-1, -1), (-1, 1), (1, -1), (1, 1)]


def sq_name(i):
    return FILES[i % 8] + str(8 - i // 8)


def name_sq(s):
    return (8 - int(s[1])) * 8 + FILES.index(s[0])


class Move(namedtuple("Move", "frm to promo")):
    __slots__ = ()

    def uci(self):
        return sq_name(self.frm) + sq_name(self.to) + self.promo


class Board:
    def __init__(self, fen=START_FEN):
        self.set_fen(fen)

    # ------------------------------------------------------------ setup
    def set_fen(self, fen):
        parts = fen.split()
        b = []
        for row in parts[0].split("/"):
            for ch in row:
                if ch.isdigit():
                    b.extend("." * int(ch))
                else:
                    b.append(ch)
        if len(b) != 64:
            raise ValueError("Bad FEN: " + fen)
        self.board = b
        self.turn = parts[1] if len(parts) > 1 else "w"
        self.castling = parts[2] if len(parts) > 2 and parts[2] != "-" else ""
        self.ep = name_sq(parts[3]) if len(parts) > 3 and parts[3] != "-" else None
        self.half = int(parts[4]) if len(parts) > 4 else 0
        self.full = int(parts[5]) if len(parts) > 5 else 1
        self.stack = []
        self.keys = [self._key()]

    def fen(self):
        rows = []
        for r in range(8):
            s, empty = "", 0
            for c in range(8):
                p = self.board[r * 8 + c]
                if p == ".":
                    empty += 1
                else:
                    if empty:
                        s += str(empty)
                        empty = 0
                    s += p
            if empty:
                s += str(empty)
            rows.append(s)
        return "%s %s %s %s %d %d" % (
            "/".join(rows), self.turn, self.castling or "-",
            sq_name(self.ep) if self.ep is not None else "-", self.half, self.full)

    def copy(self):
        n = Board.__new__(Board)
        n.board = self.board[:]
        n.turn, n.castling, n.ep = self.turn, self.castling, self.ep
        n.half, n.full = self.half, self.full
        n.stack = []
        n.keys = self.keys[:]
        return n

    def _key(self):
        return ("".join(self.board), self.turn, self.castling, self.ep)

    # ------------------------------------------------------- attack tests
    def attacked(self, sq, by):
        b = self.board
        r, c = divmod(sq, 8)
        white = by == "w"
        pr = r + 1 if white else r - 1
        pawn = "P" if white else "p"
        if 0 <= pr < 8:
            if c > 0 and b[pr * 8 + c - 1] == pawn:
                return True
            if c < 7 and b[pr * 8 + c + 1] == pawn:
                return True
        n, k, bi, ro, q = ("NKBRQ" if white else "nkbrq")
        for dr, dc in KNIGHT_D:
            rr, cc = r + dr, c + dc
            if 0 <= rr < 8 and 0 <= cc < 8 and b[rr * 8 + cc] == n:
                return True
        for dr, dc in KING_D:
            rr, cc = r + dr, c + dc
            if 0 <= rr < 8 and 0 <= cc < 8 and b[rr * 8 + cc] == k:
                return True
        for dirs, slider in ((ROOK_D, ro), (BISHOP_D, bi)):
            for dr, dc in dirs:
                rr, cc = r + dr, c + dc
                while 0 <= rr < 8 and 0 <= cc < 8:
                    p = b[rr * 8 + cc]
                    if p != ".":
                        if p == slider or p == q:
                            return True
                        break
                    rr += dr
                    cc += dc
        return False

    def king_square(self, color):
        try:
            return self.board.index("K" if color == "w" else "k")
        except ValueError:
            return None

    def _king_attacked(self, color):
        ks = self.king_square(color)
        if ks is None:
            return False
        return self.attacked(ks, "b" if color == "w" else "w")

    def in_check(self, color=None):
        return self._king_attacked(color or self.turn)

    # --------------------------------------------------------- move gen
    @staticmethod
    def _add_pawn(out, f, t, promo):
        if promo:
            for pc in "qrbn":
                out.append(Move(f, t, pc))
        else:
            out.append(Move(f, t, ""))

    def pseudo_moves(self):
        b = self.board
        white = self.turn == "w"
        enemy = "b" if white else "w"
        out = []
        for i in range(64):
            p = b[i]
            if p == "." or p.isupper() != white:
                continue
            r, c = divmod(i, 8)
            t = p.upper()
            if t == "P":
                d = -1 if white else 1
                start = 6 if white else 1
                last = 0 if white else 7
                nr = r + d
                if 0 <= nr < 8:
                    if b[nr * 8 + c] == ".":
                        self._add_pawn(out, i, nr * 8 + c, nr == last)
                        if r == start and b[(r + 2 * d) * 8 + c] == ".":
                            out.append(Move(i, (r + 2 * d) * 8 + c, ""))
                    for dc in (-1, 1):
                        nc = c + dc
                        if 0 <= nc < 8:
                            to = nr * 8 + nc
                            q = b[to]
                            if q != "." and q.isupper() != white:
                                self._add_pawn(out, i, to, nr == last)
                            elif q == "." and to == self.ep:
                                out.append(Move(i, to, ""))
            elif t in "NK":
                for dr, dc in (KNIGHT_D if t == "N" else KING_D):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < 8 and 0 <= cc < 8:
                        q = b[rr * 8 + cc]
                        if q == "." or q.isupper() != white:
                            out.append(Move(i, rr * 8 + cc, ""))
                if t == "K":
                    self._castle_moves(out, i, white, enemy)
            else:
                dirs = ROOK_D if t == "R" else BISHOP_D if t == "B" else ROOK_D + BISHOP_D
                for dr, dc in dirs:
                    rr, cc = r + dr, c + dc
                    while 0 <= rr < 8 and 0 <= cc < 8:
                        q = b[rr * 8 + cc]
                        if q == ".":
                            out.append(Move(i, rr * 8 + cc, ""))
                        else:
                            if q.isupper() != white:
                                out.append(Move(i, rr * 8 + cc, ""))
                            break
                        rr += dr
                        cc += dc
        return out

    def _castle_moves(self, out, i, white, enemy):
        b, cr = self.board, self.castling
        if not cr:
            return
        if white and i == 60:
            if ("K" in cr and b[61] == "." and b[62] == "." and b[63] == "R"
                    and not any(self.attacked(s, enemy) for s in (60, 61, 62))):
                out.append(Move(60, 62, ""))
            if ("Q" in cr and b[59] == "." and b[58] == "." and b[57] == "." and b[56] == "R"
                    and not any(self.attacked(s, enemy) for s in (60, 59, 58))):
                out.append(Move(60, 58, ""))
        elif not white and i == 4:
            if ("k" in cr and b[5] == "." and b[6] == "." and b[7] == "r"
                    and not any(self.attacked(s, enemy) for s in (4, 5, 6))):
                out.append(Move(4, 6, ""))
            if ("q" in cr and b[3] == "." and b[2] == "." and b[1] == "." and b[0] == "r"
                    and not any(self.attacked(s, enemy) for s in (4, 3, 2))):
                out.append(Move(4, 2, ""))

    def is_capture(self, m):
        p = self.board[m.frm]
        return (self.board[m.to] != "." or bool(m.promo)
                or (p in "Pp" and m.frm % 8 != m.to % 8))

    def legal_moves(self, captures_only=False):
        us = self.turn
        res = []
        for m in self.pseudo_moves():
            if captures_only and not self.is_capture(m):
                continue
            self.make(m)
            if not self._king_attacked(us):
                res.append(m)
            self.unmake()
        return res

    # ------------------------------------------------------ make / unmake
    def make(self, m):
        self.stack.append((self.board[:], self.turn, self.castling, self.ep, self.half, self.full))
        b = self.board
        f, t, promo = m
        p = b[f]
        cap = b[t]
        white = p.isupper()
        pt = p.upper()
        if pt == "P" and t == self.ep and cap == "." and f % 8 != t % 8:
            b[(f // 8) * 8 + t % 8] = "."
            cap = "p"
        b[t] = p
        b[f] = "."
        if promo:
            b[t] = promo.upper() if white else promo.lower()
        if pt == "K" and abs(t - f) == 2:
            if t > f:
                b[f + 1], b[f + 3] = b[f + 3], "."
            else:
                b[f - 1], b[f - 4] = b[f - 4], "."
        self.ep = (f + t) // 2 if pt == "P" and abs(t - f) == 16 else None
        if self.castling:
            rights = self.castling
            if pt == "K":
                for ch in ("KQ" if white else "kq"):
                    rights = rights.replace(ch, "")
            for sq, ch in ((63, "K"), (56, "Q"), (7, "k"), (0, "q")):
                if f == sq or t == sq:
                    rights = rights.replace(ch, "")
            self.castling = rights
        self.half = 0 if (pt == "P" or cap != ".") else self.half + 1
        if not white:
            self.full += 1
        self.turn = "b" if white else "w"
        self.keys.append(self._key())

    def unmake(self):
        self.board, self.turn, self.castling, self.ep, self.half, self.full = self.stack.pop()
        self.keys.pop()

    # ------------------------------------------------------ game status
    def status(self):
        """None while the game goes on, else a string describing the end."""
        if not self.legal_moves():
            return "checkmate" if self.in_check() else "stalemate"
        if self.half >= 100:
            return "fifty"
        if self.keys.count(self.keys[-1]) >= 3:
            return "repetition"
        pieces = [p for p in self.board if p not in ".Kk"]
        if not pieces or (len(pieces) == 1 and pieces[0] in "NBnb"):
            return "insufficient"
        return None

    def parse_uci(self, s):
        for m in self.legal_moves():
            if m.uci() == s:
                return m
        return None

    def san(self, m):
        """Standard algebraic notation for a legal move (call before make)."""
        f, t, promo = m
        p = self.board[f]
        pt = p.upper()
        # a real capture only (is_capture also counts promotions, for the AI)
        cap = self.board[t] != "." or (pt == "P" and f % 8 != t % 8)
        if pt == "K" and abs(t - f) == 2:
            s = "O-O" if t > f else "O-O-O"
        elif pt == "P":
            s = (FILES[f % 8] + "x" if cap else "") + sq_name(t)
            if promo:
                s += "=" + promo.upper()
        else:
            others = [o for o in self.legal_moves()
                      if o.to == t and o.frm != f and self.board[o.frm] == p]
            dis = ""
            if others:
                if all(o.frm % 8 != f % 8 for o in others):
                    dis = FILES[f % 8]
                elif all(o.frm // 8 != f // 8 for o in others):
                    dis = str(8 - f // 8)
                else:
                    dis = sq_name(f)
            s = pt + dis + ("x" if cap else "") + sq_name(t)
        self.make(m)
        if self._king_attacked(self.turn):
            s += "#" if not self.legal_moves() else "+"
        self.unmake()
        return s

    def parse_san(self, text):
        """Find the legal move whose SAN matches `text` (check marks ignored)."""
        want = text.replace("0", "O").rstrip("+#!?")
        for m in self.legal_moves():
            if self.san(m).rstrip("+#") == want:
                return m
        return None



# =================================================================== AI
VAL = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}
MATE = 100000


def evaluate(b):
    """Static score from the side-to-move's point of view.
    Material plus simple positional ideas: centralization, development,
    central pawns and a castled king."""
    score = 0
    bd = b.board
    for i in range(64):
        p = bd[i]
        if p == ".":
            continue
        r, c = divmod(i, 8)
        white = p.isupper()
        t = p.upper()
        v = VAL[t]
        cd = abs(r - 3.5) + abs(c - 3.5)
        if t == "N":
            v += (7 - cd) * 5
        elif t == "B":
            v += (7 - cd) * 2
        elif t == "Q":
            v += 7 - cd
        elif t == "P":
            adv = (6 - r) if white else (r - 1)
            v += adv * 6 + (3.5 - abs(c - 3.5)) * 3
            if i in (27, 28, 35, 36):
                v += 12
        elif t == "K":
            if i in ((62, 58, 57) if white else (6, 2, 1)):
                v += 25
        if t in "NB" and r == (7 if white else 0):
            v -= 10                                   # still on its home square
        score += v if white else -v
    return score if b.turn == "w" else -score


def _order(b, moves):
    bd = b.board

    def key(m):
        s = 0
        v = bd[m.to]
        if v != ".":
            s += 10 * VAL[v.upper()] - VAL[bd[m.frm].upper()]
        elif bd[m.frm] in "Pp" and m.frm % 8 != m.to % 8:
            s += 900
        if m.promo:
            s += VAL[m.promo.upper()]
        return -s
    moves.sort(key=key)


class _Timeout(Exception):
    pass


class _Searcher:
    def __init__(self, deadline):
        self.deadline = deadline
        self.nodes = 0

    def tick(self):
        self.nodes += 1
        if self.nodes & 255 == 0 and time.time() > self.deadline:
            raise _Timeout()

    def negamax(self, b, depth, alpha, beta, ply):
        self.tick()
        moves = b.legal_moves()
        if not moves:
            return -(MATE - ply) if b.in_check() else 0
        if b.half >= 100:
            return 0
        if depth <= 0:
            return self.qsearch(b, alpha, beta, 0)
        _order(b, moves)
        for m in moves:
            b.make(m)
            sc = -self.negamax(b, depth - 1, -beta, -alpha, ply + 1)
            b.unmake()
            if sc >= beta:
                return sc
            if sc > alpha:
                alpha = sc
        return alpha

    def qsearch(self, b, alpha, beta, qd):
        self.tick()
        stand = evaluate(b)
        if stand >= beta:
            return stand
        if stand > alpha:
            alpha = stand
        if qd >= 4:
            return stand
        caps = b.legal_moves(captures_only=True)
        _order(b, caps)
        for m in caps:
            b.make(m)
            sc = -self.qsearch(b, -beta, -alpha, qd + 1)
            b.unmake()
            if sc >= beta:
                return sc
            if sc > alpha:
                alpha = sc
        return alpha


# level: (max depth, seconds, random noise in centipawns)
LEVELS = {1: (1, 1.0, 60), 2: (2, 3.0, 15), 3: (4, 6.0, 0)}


def _search_root(b, max_depth, limit, noise=0, rng=random):
    """Iterative-deepening root search. Returns (best_move, score_cp, depth_done)."""
    moves = b.legal_moves()
    _order(b, moves)
    deadline = time.time() + limit
    best, best_score, done = moves[0], 0, 0
    for depth in range(1, max_depth + 1):
        s = _Searcher(deadline)
        cur_best, cur_score, alpha = None, -MATE * 2, -MATE * 2
        try:
            for m in moves:
                b.make(m)
                # With noise on, scores must be exact (full window), otherwise
                # pruned bounds plus noise could beat the real best move.
                window = -MATE * 2 if noise else alpha
                sc = -s.negamax(b, depth - 1, -MATE * 2, -window, 1)
                b.unmake()
                if noise:
                    sc += rng.uniform(-noise, noise)
                if sc > cur_score:
                    cur_score, cur_best = sc, m
                alpha = max(alpha, sc)
        except _Timeout:
            break
        best, best_score, done = cur_best, cur_score, depth
        moves.remove(best)
        moves.insert(0, best)
        if cur_score > MATE - 100:
            break
    return best, best_score, done


def choose_move(board, level=2, rng=random):
    """Pick a move for the side to move. Runs on a copy; safe to call in a thread."""
    b = board.copy()
    legal = b.legal_moves()
    if not legal:
        return None
    if len(legal) == 1:
        return legal[0]
    depth, limit, noise = LEVELS.get(level, LEVELS[2])
    return _search_root(b, depth, limit, noise, rng)[0]


def analyse(board, max_depth=4, limit=2.5):
    """Best move + score (centipawns, side-to-move view) + depth reached."""
    b = board.copy()
    if not b.legal_moves():
        return None, 0, 0
    return _search_root(b, max_depth, limit)


def move_score(board, move, depth):
    """Score of one specific move at a fixed depth (side-to-move view)."""
    b = board.copy()
    b.make(move)
    s = _Searcher(float("inf"))
    return -s.negamax(b, max(1, depth) - 1, -MATE * 2, MATE * 2, 1)
