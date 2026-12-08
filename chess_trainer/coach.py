"""Coach logic: plain-English move descriptions, move grading, threat spotting.
Pure Python (no GUI) so it can be tested on its own."""
from chess_trainer.engine import VAL, MATE, sq_name

NAMES = {"P": "pawn", "N": "knight", "B": "bishop", "R": "rook", "Q": "queen", "K": "king"}
CENTER = {27, 28, 35, 36}        # d5 e5 d4 e4
SEMI_CENTER = {26, 29, 34, 37}   # c5 f5 c4 f4

GRADE_LABEL = {
    "best": "Best move", "excellent": "Excellent", "good": "Good",
    "inaccuracy": "Inaccuracy", "mistake": "Mistake", "blunder": "Blunder",
}


def pname(piece):
    return NAMES[piece.upper()]


def _aval(piece):
    """Attacker value; a king can only capture undefended pieces, so it counts as huge."""
    return 99999 if piece.upper() == "K" else VAL[piece.upper()]


def join_phrases(items):
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def threatened(board, color):
    """Pieces of `color` that the opponent could win or trade favourably.
    Returns [(square, piece, [attacker squares])], most valuable first."""
    opp = "b" if color == "w" else "w"
    c = board.copy()
    c.turn = opp
    c.ep = None
    hits = {}
    for m in c.pseudo_moves():
        v = c.board[m.to]
        if v != "." and v.upper() != "K" and v.isupper() == (color == "w"):
            hits.setdefault(m.to, set()).add(m.frm)
    out = []
    for sq, atk in hits.items():
        victim = board.board[sq]
        defended = board.attacked(sq, color)
        cheapest = min(_aval(board.board[a]) for a in atk)
        if not defended or cheapest < VAL[victim.upper()]:
            out.append((sq, victim, sorted(atk)))
    out.sort(key=lambda t: -VAL[t[1].upper()])
    return out


def attackers_of(board, sq, by):
    """Squares of `by` pieces that could capture on sq (ignores pins)."""
    c = board.copy()
    c.turn = by
    c.ep = None
    return sorted({m.frm for m in c.pseudo_moves() if m.to == sq})


def can_be_recaptured(after, sq, mover):
    """True if the opponent has a real capture on sq (a king can't capture a protected piece)."""
    opp = "b" if mover == "w" else "w"
    atk = attackers_of(after, sq, opp)
    if not atk:
        return False
    if after.attacked(sq, mover):
        atk = [a for a in atk if after.board[a].upper() != "K"]
    return bool(atk)


def threat_text(board, color, t):
    sq, victim, atk = t
    name = pname(victim)
    if not board.attacked(sq, color):
        return "Your %s on %s is attacked and has no protection." % (name, sq_name(sq))
    low = min(atk, key=lambda a: _aval(board.board[a]))
    return "Your %s on %s is attacked by a %s, which is worth less than it." % (
        name, sq_name(sq), pname(board.board[low]))


def describe_move(board, move):
    """Short phrase explaining what a (legal) move does. Call before making it."""
    p = board.board[move.frm]
    pt = p.upper()
    white = p.isupper()
    color, opp = ("w", "b") if white else ("b", "w")
    after = board.copy()
    after.make(move)
    n = pname(p)
    out = []

    if pt == "K" and abs(move.to - move.frm) == 2:
        out.append("castles, tucking the king away and bringing a rook into play")

    victim = board.board[move.to]
    if victim == "." and pt == "P" and move.frm % 8 != move.to % 8:
        victim = "p"                                   # en passant
    if victim != ".":
        vn = pname(victim)
        if not can_be_recaptured(after, move.to, color):
            out.append("captures a %s that nothing can recapture" % vn)
        elif VAL[victim.upper()] > VAL[pt]:
            out.append("wins a %s for a %s" % (vn, n))
        elif VAL[victim.upper()] == VAL[pt]:
            out.append("trades a %s for a %s" % (n, vn))
        else:
            out.append("captures a %s, though it can be recaptured" % vn)

    if move.promo:
        out.append("promotes to a %s" % pname(move.promo))

    if after.in_check():
        if not after.legal_moves():
            return join_phrases([x for x in out if x.startswith("captures") or x.startswith("wins")]
                                + ["delivers checkmate"])
        out.append("gives check")

    tb = {t[0] for t in threatened(board, color)}
    if move.frm in tb:
        ta = {t[0] for t in threatened(after, color)}
        if move.to not in ta:
            out.append("moves the %s out of danger" % n)

    if len(out) < 2:
        back = 7 if white else 0
        if pt in "NB" and move.frm // 8 == back and board.full <= 15:
            out.append("develops the %s toward the center" % n)
        elif pt == "P" and move.to in CENTER:
            out.append("stakes a claim in the center")
        elif pt == "P" and move.to in SEMI_CENTER and board.full <= 10:
            out.append("fights for the center from the side")
        elif pt == "R" and not any(after.board[r * 8 + move.to % 8] in "Pp" for r in range(8)):
            out.append("puts the rook on an open file")

    if len(out) < 3:
        hits = [t for t in threatened(after, opp) if move.to in t[2]][:2]
        if len(hits) == 2:
            out.append("attacks the %s on %s and the %s on %s at once" % (
                pname(hits[0][1]), sq_name(hits[0][0]), pname(hits[1][1]), sq_name(hits[1][0])))
        elif hits:
            out.append("attacks the %s on %s" % (pname(hits[0][1]), sq_name(hits[0][0])))

    if not out:
        if pt == "Q" and board.full <= 6:
            out.append("brings the queen out early, where it may get chased")
        elif pt == "P" and board.full <= 10:
            out.append("is a quiet pawn move that doesn't develop a piece or fight for the center")
        elif pt == "P":
            out.append("advances the pawn")
        else:
            out.append("improves the position of the %s" % n)
    return join_phrases(out[:3])


def clamp(cp):
    return max(-1500, min(1500, cp))


def grade(loss, is_best):
    if is_best:
        return "best"
    if loss <= 15:
        return "excellent"
    if loss <= 60:
        return "good"
    if loss <= 150:
        return "inaccuracy"
    if loss <= 300:
        return "mistake"
    return "blunder"


def review_move(before, move, best, best_score, played_score):
    """Grade the player's move. Returns (grade_key, title, body)."""
    san = before.san(move)
    is_best = best is None or move == best
    loss = 0 if is_best else max(0, clamp(best_score) - clamp(played_score))
    key = grade(loss, is_best)
    title = "%s: %s" % (GRADE_LABEL[key], san)
    why = describe_move(before, move)
    parts = []
    if key in ("best", "excellent", "good"):
        parts.append("%s %s." % (san, why))
        if key == "good" and best is not None:
            parts.append("I slightly preferred %s, which %s." % (
                before.san(best), describe_move(before, best)))
    else:
        after = before.copy()
        after.make(move)
        if played_score < -(MATE - 100):
            parts.append("%s walks into a forced checkmate." % san)
        else:
            parts.append("%s %s. Unfortunately that gives away about %.1f pawns of advantage." % (
                san, why, loss / 100.0))
        for t in threatened(after, before.turn)[:2]:
            parts.append("It leaves your %s on %s hanging." % (pname(t[1]), sq_name(t[0])))
        if best is not None:
            parts.append("Better was %s, which %s." % (before.san(best), describe_move(before, best)))
        parts.append("Press Undo if you'd like to take it back and try again.")
    return key, title, " ".join(parts)


def opening_tip(board, color, shown):
    """One opening principle that applies right now, as (tip_id, text), or None."""
    if board.full > 12:
        return None
    b = board.board
    own_pawn = "P" if color == "w" else "p"
    home = 7 if color == "w" else 0
    minors = ("N", "B") if color == "w" else ("n", "b")
    undeveloped = sum(1 for c in range(8) if b[home * 8 + c] in minors)
    developed = 4 - undeveloped
    candidates = []
    if board.full <= 3 and not any(b[i] == own_pawn for i in CENTER):
        candidates.append(("center", "Fight for the center: a pawn on e4 or d4 (e5 or d5 for Black) gives your pieces room."))
    if board.full >= 3 and undeveloped >= 2:
        candidates.append(("develop", "Bring out your knights and bishops before you start attacking, ideally one new piece every move."))
    king_home = 60 if color == "w" else 4
    rights = "KQ" if color == "w" else "kq"
    if board.full >= 5 and b[king_home] == ("K" if color == "w" else "k") and any(r in board.castling for r in rights):
        candidates.append(("castle", "Castle soon: it protects your king and brings a rook into the game."))
    queen = "Q" if color == "w" else "q"
    qhome = 59 if color == "w" else 3
    if board.full <= 6 and b[qhome] != queen and developed < 2:
        candidates.append(("queen", "Keep the queen at home until your minor pieces are out; an early queen just gets chased."))
    for tip_id, text in candidates:
        if tip_id not in shown:
            return tip_id, text
    return None


def fmt_eval(cp_white):
    if abs(cp_white) >= 90000:
        return "M"
    return "%+.1f" % (max(-99.0, min(99.0, cp_white / 100.0)))
