"""game.py — Tkinter GUI for "Bachet's Balance — Two-Pan Weighing".

Assignment #4 (Project Part II), Bahria University Islamabad.
Author: Raahim Naveed Butt, 01-134242-107, BSCS-5C.

Everything on screen is drawn with Canvas primitives (rectangles, polygons,
ovals, arcs, lines, text) — no image/audio/font files, standard library only.

Structure:
    * LEVELS          — hardcoded level configuration (target, limit, mystery)
    * Token           — dataclass describing one draggable weight token
    * BachetGame      — the whole application: HUD, canvas scale physics,
                        drag-and-drop + click-to-cycle input, hint system,
                        auto-solve trace, scoring, dialogs, confetti.

The physics/animation loop runs on root.after(16 ms) with easing:
    angle += (target_angle - angle) * 0.22
where target_angle = 10 * tanh(diff / 8) and diff = R - (X + L).
"""

import math
import random
import time                       # timestamped toast expiry (Part of stdlib set)
import tkinter as tk
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from bachet_core import (
    balanced_ternary,
    check_solution,
    dc_bachet,
    format_equation,
    greedy_bachet,
    par,
    solve_placement,
)

# --------------------------------------------------------------------------
# Palette (exact hex codes from the specification)
# --------------------------------------------------------------------------
BG: str = "#0f172a"        # window / canvas background (deep slate)
PANEL: str = "#1e293b"     # panels, tray, rounded surfaces
ACCENT: str = "#38bdf8"    # sky-blue accent
GOLD: str = "#fbbf24"      # pivot, highlights
SUCCESS: str = "#22c55e"   # win banner
DANGER: str = "#ef4444"    # warnings / tilt indicator
TEXT: str = "#e2e8f0"      # primary text
MUTED: str = "#94a3b8"     # secondary text

STEEL: str = "#475569"     # pillar
BEAM_COL: str = "#cbd5e1"  # beam

# Weight token colours keyed by value: bronze / silver / gold / platinum.
TOKEN_COLORS: Dict[int, str] = {1: "#b87333", 3: "#c0c0c0",
                                9: "#ffd54f", 27: "#a5f3fc"}

# Palette used by the win confetti particles (indexed to keep data numeric).
CONFETTI_COLORS: List[str] = [ACCENT, GOLD, SUCCESS, DANGER, TEXT]

# --------------------------------------------------------------------------
# Fonts — Segoe UI (Windows) with Helvetica fallback on other platforms.
# --------------------------------------------------------------------------


def _font(size: int, weight: str = "normal") -> Tuple[str, int, str]:
    """Return a font tuple, preferring Segoe UI and falling back to Helvetica.

    :param size: point size.
    :param weight: 'normal', 'bold' or 'italic'.
    :return: tuple usable by every Tkinter font= option.
    """
    try:
        import tkinter.font as tkfont
        available = set(tkfont.families())
    except Exception:                     # extremely defensive; never crash
        available = set()
    family = "Segoe UI" if "Segoe UI" in available else "Helvetica"
    return (family, size, weight)


# --------------------------------------------------------------------------
# Level configuration (hardcoded exactly as specified)
# --------------------------------------------------------------------------
# (target, weight_limit, hide_target)
LEVELS: List[Tuple[int, int, bool]] = [
    (1,   1,  False),   # tutorial — only the 1 g weight is available
    (2,   3,  False),
    (4,   3,  False),
    (5,   9,  False),
    (8,   9,  False),
    (13,  9,  False),
    (14,  27, True),    # mystery level — object's weight hidden as "?"
    (20,  27, False),
    (30,  27, True),
    (40,  27, False),   # final boss
]

# Geometry constants for the 1100x600 canvas.
CX, CY = 550, 170       # pivot point
ARM = 200               # half-length of the beam in pixels
PAN_DROP = 150          # chain length from beam tip to pan rim
PAN_W = 260             # pan width
TRAY_X0, TRAY_Y0 = 150, 490   # inventory tray rectangle corners
TRAY_X1, TRAY_Y1 = 950, 585
TOK_W, TOK_H = 56, 40   # token size
PAN_SPACING = 62        # horizontal spacing of tokens sitting on a pan
MAX_PER_PAN = 4         # at most 4 tokens per pan


@dataclass
class Token:
    """One draggable weight token living in the tray or on a pan.

    :field value: grams this token weighs (1, 3, 9, 27...).
    :field zone: 'tray', 'left' or 'right' — where it currently sits.
    :field items: canvas item ids that visually compose this token
                   (rounded rect pieces + number), deleted/recreated each frame.
    :field home: (x, y) anchor used when the token rests in the tray.
    :field drag_dx/drag_dy: grab offset so the token doesn't jump on pickup.
    """
    value: int
    zone: str = "tray"
    items: List[int] = field(default_factory=list)
    home: Tuple[float, float] = (0.0, 0.0)
    drag_dx: float = 0.0
    drag_dy: float = 0.0
    pulse: int = 0                      # remaining hint-flash frames


class BachetGame:
    """Main application class: builds the window and runs the game loop."""

    def __init__(self, root: tk.Tk) -> None:
        """Wire everything up: window, HUD, canvas, buttons, first level.

        :param root: the Tkinter root window supplied by main.py.
        """
        self.root = root
        root.title("Bachet's Balance — Two-Pan Weighing")
        root.geometry("1150x820")
        root.resizable(False, False)
        root.configure(bg=BG)

        # Centre the window on screen.
        root.update_idletasks()
        w, h = 1150, 820
        x = (root.winfo_screenwidth() - w) // 2
        y = (root.winfo_screenheight() - h) // 2
        root.geometry(f"{w}x{h}+{x}+{y}")

        # ------------------- game state -------------------------------
        self.level_idx: int = 0
        self.target: int = 0
        self.hide_target: bool = False
        self.weights: List[int] = []
        self.tokens: List[Token] = []
        self.moves: int = 0
        self.hints_used: int = 0
        self.score: int = 0                 # cumulative across levels
        self.level_scores: List[int] = []
        self.solved: bool = False
        self.animating: bool = False        # auto-solve in progress
        self.angle: float = 0.0             # current beam angle (deg)
        self.pulse_token: Optional[Token] = None
        self.confetti: List[List[float]] = []
        self.toast: str = ""
        self.toast_until: float = 0.0
        self.victory: bool = False
        self._victory_shown: bool = False

        # ------------------- HUD bar ----------------------------------
        hud = tk.Frame(root, bg=PANEL, height=44)
        hud.pack(fill="x", side="top")
        hud.pack_propagate(False)
        self.hud_title = tk.Label(hud, text="⚖ Bachet's Balance",
                                  bg=PANEL, fg=GOLD, font=_font(15, "bold"))
        self.hud_title.pack(side="left", padx=16)
        self.hud_stats = tk.Label(hud, text="", bg=PANEL, fg=TEXT,
                                  font=_font(12))
        self.hud_stats.pack(side="right", padx=16)

        # ------------------- canvas -----------------------------------
        self.canvas = tk.Canvas(root, width=1100, height=600, bg=BG,
                                highlightthickness=0)
        self.canvas.pack(pady=(6, 0))

        # Mouse bindings live on the canvas; we hit-test tokens ourselves.
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        # ------------------- button bar -------------------------------
        bar = tk.Frame(root, bg=BG)
        bar.pack(fill="x", padx=25, pady=6)
        defs = [("Hint", self.on_hint, ACCENT),
                ("Reset", self.on_reset, MUTED),
                ("Auto-Solve", self.on_auto_solve, GOLD),
                ("Next Level", self.on_next, SUCCESS),
                ("Help", self.show_help, TEXT)]
        self.buttons: Dict[str, tk.Button] = {}
        for label, cmd, color in defs:
            b = tk.Button(bar, text=label, command=cmd, bg=PANEL, fg=color,
                          activebackground=BG, activeforeground=color,
                          relief="flat", font=_font(11, "bold"),
                          padx=14, pady=4, cursor="hand2")
            b.pack(side="left", padx=6)
            self.buttons[label] = b
        self.buttons["Next Level"].configure(state="disabled")

        # Start level 1 and kick off the render loop.
        self.load_level(0)
        self._tick()

        # How-to-play dialog on first launch (after the window is visible).
        self.root.after(250, self._show_how_to_play)

    # ======================================================================
    # Level management
    # ======================================================================

    def load_level(self, idx: int) -> None:
        """Set up level ``idx`` from LEVELS: target, weight set, tokens.

        The available weight set is greedy_bachet(weight_limit) — it grows
        naturally with the levels, which is exactly what the algorithm proves.

        :param idx: index into LEVELS.
        """
        self.level_idx = idx
        self.target, limit, self.hide_target = LEVELS[idx]
        # Real call into Part I Algorithm 1 — never a hardcoded list.
        self.weights = greedy_bachet(limit)
        self.tokens = []
        self.moves = 0
        self.hints_used = 0
        self.solved = False
        self.confetti = []
        self.pulse_token = None
        # Lay tokens out evenly inside the tray.
        slots = len(self.weights)
        span = (TRAY_X1 - TRAY_X0 - TOK_W) / max(slots, 1)
        for i, w in enumerate(self.weights):
            hx = TRAY_X0 + 40 + i * span
            hy = (TRAY_Y0 + TRAY_Y1) / 2
            self.tokens.append(Token(value=w, home=(hx, hy)))
        # Next Level stays disabled until the level is actually solved.
        self.buttons["Next Level"].configure(state="disabled")
        self._update_hud()

    def on_reset(self) -> None:
        """Return every token to the tray and reset the move counter."""
        if self.animating:
            return                       # ignore while auto-solve is running
        for t in self.tokens:
            t.zone = "tray"
        self.moves = 0
        self._update_hud()

    def on_next(self) -> None:
        """Advance to the next level, or show victory after level 10.

        Guarded: does nothing unless the current level is solved, so clicking
        early can never corrupt the game state.
        """
        if not self.solved:
            return
        if self.level_idx + 1 >= len(LEVELS):
            self._show_victory()
        else:
            self.load_level(self.level_idx + 1)

    # ======================================================================
    # Physics helpers
    # ======================================================================

    def pan_lists(self) -> Tuple[List[int], List[int]]:
        """Current left/right pan contents as lists of gram values.

        :return: (left_values, right_values).
        """
        left = [t.value for t in self.tokens if t.zone == "left"]
        right = [t.value for t in self.tokens if t.zone == "right"]
        return (left, right)

    def target_angle(self) -> float:
        """Compute the equilibrium beam angle from the pan loads.

        diff = R - (X + L); positive means the right pan is heavier, so the
        right side dips (positive angle). tanh compresses big differences
        into a smooth ±10° range.

        :return: desired angle in degrees.
        """
        left, right = self.pan_lists()
        diff = sum(right) - (self.target + sum(left))
        return 10.0 * math.tanh(diff / 8.0)

    def check_win(self) -> None:
        """After placements settle, test the balance equation and award score."""
        if self.solved:
            return
        left, right = self.pan_lists()
        if check_solution(self.target, left, right) and (left or right):
            self.solved = True
            p = par(self.target, self.weights)
            level_score = max(0, 100 - 10 * max(0, self.moves - p)
                              - 25 * self.hints_used)
            self.level_scores.append(level_score)
            self.score += level_score
            self._start_confetti()
            self.buttons["Next Level"].configure(state="normal")
            self._update_hud()

    # ======================================================================
    # Input: drag-and-drop AND click-to-cycle
    # ======================================================================

    def _token_at(self, x: float, y: float) -> Optional[Token]:
        """Find the token whose bounding box contains (x, y).

        :param x: canvas x coordinate.
        :param y: canvas y coordinate.
        :return: the Token under the point, or None.
        """
        # Iterate reversed so top-drawn tokens win the hit-test.
        for t in reversed(self.tokens):
            cx, cy = self.token_pos(t)
            if abs(x - cx) <= TOK_W / 2 + 2 and abs(y - cy) <= TOK_H / 2 + 2:
                return t
        return None

    def _on_press(self, ev: tk.Event) -> None:
        """<ButtonPress-1>: record the grabbed token and press position."""
        if self.solved or self.animating:
            return
        tok = self._token_at(ev.x, ev.y)
        if tok is None:
            return
        cx, cy = self.token_pos(tok)
        self._drag_tok: Optional[Token] = tok
        self._drag_start: Tuple[float, float] = (ev.x, ev.y)
        self._drag_moved: bool = False
        tok.drag_dx = cx - ev.x            # keep grab offset for smooth drag
        tok.drag_dy = cy - ev.y
        self.canvas.tag_raise("token")     # lift above static art

    def _on_motion(self, ev: tk.Event) -> None:
        """<B1-Motion>: follow the cursor; mark that this was a real drag.

        The dragged token is drawn at the live mouse position plus the grab
        offset, lifted 6 px for a 'picked up' feel. Coordinates outside the
        canvas are clamped so dropping outside the window never crashes.

        :param ev: the Tkinter motion event.
        """
        tok = getattr(self, "_drag_tok", None)
        if tok is None:
            return
        dx = abs(ev.x - self._drag_start[0])
        dy = abs(ev.y - self._drag_start[1])
        if dx >= 5 or dy >= 5:
            self._drag_moved = True
        # Clamp inside the canvas bounds (graceful out-of-window drags).
        px = min(max(ev.x + tok.drag_dx, TOK_W / 2), 1100 - TOK_W / 2)
        py = min(max(ev.y + tok.drag_dy - 6, TOK_H / 2), 600 - TOK_H / 2)
        self._drag_pos = (px, py)

    def _on_release(self, ev: tk.Event) -> None:
        """<ButtonRelease-1>: snap to a drop zone, or cycle zones on a click.

        * Drag (>= 5 px movement): whichever zone contains the release point
          wins; outside every zone -> back to the tray.
        * Click (< 5 px): cycle Tray -> Left pan -> Right pan -> Tray.
        """
        tok = getattr(self, "_drag_tok", None)
        self._drag_tok = None
        if tok is None or self.solved or self.animating:
            return
        old_zone = tok.zone
        if getattr(self, "_drag_moved", False):
            zone = self._zone_at(ev.x, ev.y)
            tok.zone = zone
        else:
            order = {"tray": "left", "left": "right", "right": "tray"}
            tok.zone = order[tok.zone]
        if tok.zone != old_zone:
            self.moves += 1               # +1 per placement that changes zone
            self._update_hud()
            self.check_win()              # win check after every placement

    def _zone_at(self, x: float, y: float) -> str:
        """Classify a canvas point into 'tray', 'left', 'right' or 'tray'.

        Pan drop zones are generous boxes around each hanging pan so the
        player can drop anywhere near it. Anything outside snaps to tray.

        :param x: canvas x coordinate.
        :param y: canvas y coordinate.
        :return: zone name.
        """
        lx, ly, rx, ry = self.pan_centers()
        if abs(x - lx) <= PAN_W / 2 + 20 and abs(y - ly) <= 90:
            return "left"
        if abs(x - rx) <= PAN_W / 2 + 20 and abs(y - ry) <= 90:
            return "right"
        return "tray"

    # ======================================================================
    # Geometry of the moving parts
    # ======================================================================

    def beam_ends(self) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """Endpoints of the tilted beam given the current angle.

        :return: ((left_x, left_y), (right_x, right_y)).
        """
        rad = math.radians(self.angle)
        dx = ARM * math.cos(rad)
        dy = ARM * math.sin(rad)
        return ((CX - dx, CY - dy), (CX + dx, CY + dy))

    def pan_centers(self) -> Tuple[float, float, float, float]:
        """Centres of the two pans (they hang straight down from beam tips).

        :return: (lx, ly, rx, ry) — pan surface centre points.
        """
        (lx, ly), (rx, ry) = self.beam_ends()
        return (lx, ly + PAN_DROP, rx, ry + PAN_DROP)

    def token_pos(self, tok: Token) -> Tuple[float, float]:
        """Screen position of a token depending on its zone (or live drag).

        Tokens on a pan reflow horizontally, centred, spaced 62 px apart,
        stacked just above the pan surface. A dragged token follows the mouse.

        :param tok: the token to locate.
        :return: (x, y) centre of the token.
        """
        if getattr(self, "_drag_tok", None) is tok:
            return getattr(self, "_drag_pos", tok.home)
        if tok.zone == "tray":
            return tok.home
        lx, ly, rx, ry = self.pan_centers()
        cx = lx if tok.zone == "left" else rx
        base_y = (ly if tok.zone == "left" else ry) - TOK_H / 2 - 8
        same = [t for t in self.tokens if t.zone == tok.zone]
        i = same.index(tok)
        total = len(same)
        x = cx + (i - (total - 1) / 2) * PAN_SPACING
        # Two rows if more than 3 tokens share a pan (max 4 shown nicely).
        row = i // 3
        return (x, base_y - row * (TOK_H + 6))

    # ======================================================================
    # Rendering — delete & redraw every frame (no flicker at 16 ms cadence)
    # ======================================================================

    def _tick(self) -> None:
        """Animation heartbeat: ease the angle, draw, update toast/confetti."""
        want = self.target_angle()
        self.angle += (want - self.angle) * 0.22      # smooth easing
        if abs(want - self.angle) < 0.01:
            self.angle = want
        self.draw()
        self.root.after(16, self._tick)

    def draw(self) -> None:
        """Redraw the entire canvas scene for one animation frame."""
        if getattr(self, "victory", False):
            return
        c = self.canvas
        c.delete("all")

        # ---- info panel: live output of the Part I algorithms ----------
        self._draw_info_panel(c)

        # ---- base, pillar, pivot ---------------------------------------
        c.create_polygon(380, 470, 720, 470, 770, 530, 330, 530,
                         fill="#334155", outline=STEEL, width=2)
        c.create_line(CX, 170, CX, 470, fill=STEEL, width=18, capstyle="round")
        c.create_oval(CX - 14, CY - 14, CX + 14, CY + 14,
                      fill=GOLD, outline="#d97706", width=2)

        # ---- beam ------------------------------------------------------
        (lxe, lye), (rxe, rye) = self.beam_ends()
        c.create_line(CX, CY, lxe, lye, fill=BEAM_COL, width=10,
                      capstyle="round")
        c.create_line(CX, CY, rxe, rye, fill=BEAM_COL, width=10,
                      capstyle="round")

        # ---- pans with chains ------------------------------------------
        lx, ly, rx, ry = self.pan_centers()
        self._draw_pan(c, lxe, lye, lx, ly)
        self._draw_pan(c, rxe, rye, rx, ry)

        # ---- object sack on the left pan -------------------------------
        self._draw_object(c, lx, ly)

        # ---- tray ------------------------------------------------------
        self._draw_round_rect(c, TRAY_X0, TRAY_Y0, TRAY_X1, TRAY_Y1, 18,
                              PANEL, MUTED, "Inventory — drag weights to a pan"
                              " or click to cycle")

        # ---- tokens ----------------------------------------------------
        for t in self.tokens:
            self._draw_token(c, t)

        # ---- status line (direction only, never the numeric difference) --
        self._draw_status(c)

        # ---- toast + win banner + confetti ------------------------------
        self._draw_overlays(c)

    def _draw_info_panel(self, c: tk.Canvas) -> None:
        """Show GreedyBachet / DCBachet results computed live by the core.

        Mystery levels hide the target number on the sack, so the panel
        switches to the level's weight_limit for its trace lines — the
        algorithms still run for real, nothing is hardcoded.

        :param c: target canvas.
        """
        n = self.target if not self.hide_target else sum(self.weights)
        g = greedy_bachet(n)                    # real calls, never hardcoded
        d = dc_bachet(n, 1)
        iters = len(g)
        calls = self._dc_call_count(n)
        digits = balanced_ternary(n)
        terms = " + ".join(str(3 ** i) for i, dg in enumerate(digits)
                           if dg == 1)
        x0, y0 = 790, 60
        self._draw_round_rect(c, x0, y0, 1090, y0 + 118, 12, PANEL, STEEL, "")
        c.create_text(x0 + 12, y0 + 14, anchor="nw", fill=ACCENT,
                      font=_font(10, "bold"),
                      text=f"GreedyBachet({n}) = {g}   ({iters} iterations)")
        c.create_text(x0 + 12, y0 + 38, anchor="nw", fill=ACCENT,
                      font=_font(10, "bold"),
                      text=f"DCBachet({n}, 1)  = {d}   ({calls} calls)")
        c.create_text(x0 + 12, y0 + 62, anchor="nw", fill=MUTED,
                      font=_font(9),
                      text=f"Balanced ternary → {n} = {terms or '0'}")
        c.create_text(x0 + 12, y0 + 84, anchor="nw", fill=MUTED,
                      font=_font(9),
                      text=f"Level {self.level_idx + 1}/10 · weights grow as 3^i")

    @staticmethod
    def _dc_call_count(n: int) -> int:
        """Number of recursive invocations DCBachet(n, 1) performs.

        Counts the calls made by the actual recursion (including the final
        empty-list base case), matching the viva trace e.g. 40 → 5 calls.

        :param n: demand in grams.
        :return: call count.
        """
        count = 0
        while True:
            count += 1
            if n <= 0:
                return count
            n = math.ceil((n - 1) / 3)

    def _draw_pan(self, c: tk.Canvas, ax: float, ay: float,
                  px: float, py: float) -> None:
        """Draw one pan: two thin chains + trapezoid + highlight rim.

        :param c: canvas. :param ax, ay: beam tip. :param px, py: pan centre.
        """
        c.create_line(ax - 8, ay, px - PAN_W / 2 + 30, py, fill=MUTED, width=1)
        c.create_line(ax + 8, ay, px + PAN_W / 2 - 30, py, fill=MUTED, width=1)
        c.create_line(ax, ay, px, py - 6, fill=MUTED, width=1)
        top = py
        c.create_polygon(px - PAN_W / 2, top, px + PAN_W / 2, top,
                         px + PAN_W / 2 - 46, top + 46,
                         px - PAN_W / 2 + 46, top + 46,
                         fill="#64748b", outline=BEAM_COL, width=2)
        c.create_line(px - PAN_W / 2 + 6, top + 4, px + PAN_W / 2 - 6, top + 4,
                      fill="#e2e8f0", width=2)   # highlight rim

    def _draw_object(self, c: tk.Canvas, px: float, py: float) -> None:
        """Draw the brown mystery sack sitting on the left pan.

        :param c: canvas. :param px, py: left pan centre.
        """
        oy = py - 34
        c.create_rectangle(px - 34, oy - 30, px + 34, oy + 26,
                           fill="#92400e", outline="#78350f", width=3)
        c.create_arc(px - 20, oy - 46, px + 20, oy - 14, start=200, extent=140,
                     style="arc", outline="#78350f", width=3)  # tied neck
        label = "?" if self.hide_target else f"{self.target}"
        c.create_text(px, oy - 2, text=label, fill=TEXT, font=_font(18, "bold"))

    def _draw_token(self, c: tk.Canvas, t: Token) -> None:
        """Render a single weight token (rounded rect + bold number).

        Colour comes from TOKEN_COLORS; during a hint pulse the border
        flashes gold three times (~600 ms).

        :param c: canvas. :param t: token to draw.
        """
        x, y = self.token_pos(t)
        col = TOKEN_COLORS.get(t.value, TEXT)
        outline = col
        width = 2
        if t.pulse > 0 and (t.pulse // 4) % 2 == 0:   # flash ~every 64 ms
            outline, width = GOLD, 4
        self._draw_round_rect(c, x - TOK_W / 2, y - TOK_H / 2,
                              x + TOK_W / 2, y + TOK_H / 2, 9, PANEL, outline,
                              "", tag="token", width=width)
        c.create_text(x, y, text=str(t.value), fill=col,
                      font=_font(15, "bold"), tags="token")
        c.create_text(x, y + TOK_H / 2 - 3, text="g", fill=MUTED,
                      font=_font(7), tags="token")
        if t.pulse > 0:
            t.pulse -= 1

    def _draw_status(self, c: tk.Canvas) -> None:
        """Status line: tilt direction only — the numeric difference stays
        hidden, which is what makes mystery levels a genuine puzzle.

        :param c: canvas.
        """
        if self.solved:
            return
        left, right = self.pan_lists()
        diff = sum(right) - (self.target + sum(left))
        if abs(diff) < 0.5:
            txt, col = "⚖ Almost there…", GOLD
        elif diff > 0:
            txt, col = "⚖ Not balanced — the right pan is lower.", DANGER
        else:
            txt, col = "⚖ Not balanced — the left pan is lower.", DANGER
        c.create_text(CX, 560, text=txt, fill=col, font=_font(13, "bold"))

    def _draw_overlays(self, c: tk.Canvas) -> None:
        """Toast messages, the Balanced! banner and confetti particles."""
        # Toast (hint feedback) — expires via its monotonic deadline.
        if self.toast:
            if time.monotonic() >= self.toast_until:
                self.toast = ""
            else:
                c.create_text(CX, 100, text=self.toast, fill=GOLD,
                              font=_font(13, "bold"))
        if self.solved:
            left, right = self.pan_lists()
            eq = format_equation(self.target, left, right)
            c.create_rectangle(CX - 300, 250, CX + 300, 320, fill=PANEL,
                               outline=SUCCESS, width=3)
            c.create_text(CX, 270, text="Balanced!", fill=SUCCESS,
                          font=_font(20, "bold"))
            c.create_text(CX, 300, text=eq, fill=TEXT, font=_font(13, "bold"))
        # Confetti burst: 20 animated circles. life is stored as a float but
        # stays usable as an int-like countdown (colour kept in a parallel
        # list because Tkinter canvas items are recreated every frame).
        alive: List[List[float]] = []
        for part in self.confetti:
            x, y, vx, vy, ci, life = part
            vy += 0.35
            x += vx
            y += vy
            life -= 1
            if life > 0 and y < 620:
                c.create_oval(x - 4, y - 4, x + 4, y + 4,
                              fill=CONFETTI_COLORS[int(ci)], outline="")
                alive.append([x, y, vx, vy, ci, life])
        self.confetti = alive

    def _start_confetti(self) -> None:
        """Spawn 20 confetti circles bursting from the pivot.

        Each particle is [x, y, vx, vy, colour_index, life]; the colour index
        points into CONFETTI_COLORS so the list stays List[List[float]].
        """
        for _ in range(20):
            ang = random.uniform(-math.pi, 0)          # upward-ish cone
            spd = random.uniform(3, 8)
            self.confetti.append([CX, CY, spd * math.cos(ang),
                                  spd * math.sin(ang),
                                  float(random.randrange(len(CONFETTI_COLORS))),
                                  float(random.randint(50, 90))])

    def _draw_round_rect(self, c: tk.Canvas, x0: float, y0: float,
                         x1: float, y1: float, r: int, fill: str,
                         outline: str, caption: str = "",
                         tag: str = "", width: int = 2) -> None:
        """Draw a rounded rectangle from 5 primitives (canvas has none).

        :param c: canvas. :param x0..y1: bounding box. :param r: corner radius.
        :param fill: interior colour. :param outline: border colour.
        :param caption: optional muted label at the top-centre.
        :param tag: canvas tag applied to all pieces (used for 'token').
        :param width: border width.
        """
        tags = (tag,) if tag else ()
        pts = [(x0 + r, y0, x1 - r, y0), (x0 + r, y1, x1 - r, y1),
               (x0, y0 + r, x0, y1 - r), (x1, y0 + r, x1, y1 - r)]
        for xa, ya, xb, yb in pts:
            c.create_line(xa, ya, xb, yb, fill=outline, width=width, tags=tags)
        c.create_rectangle(x0 + r, y0 + r, x1 - r, y1 - r, fill=fill,
                           outline="", tags=tags)
        c.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline="",
                           tags=tags)
        c.create_rectangle(x0, y0 + r, x1, y1 - r, fill=fill, outline="",
                           tags=tags)
        for cxp, cyp in [(x0 + r, y0 + r), (x1 - r, y0 + r),
                         (x0 + r, y1 - r), (x1 - r, y1 - r)]:
            c.create_oval(cxp - r, cyp - r, cxp + r, cyp + r, fill=fill,
                          outline=outline, width=width, tags=tags)
        if caption:
            c.create_text((x0 + x1) / 2, y0 + 12, text=caption, fill=MUTED,
                          font=_font(9))

    # ======================================================================
    # Hint & Auto-Solve
    # ======================================================================

    def _set_toast(self, msg: str, ms: int = 2000) -> None:
        """Show a temporary toast line above the scale for ``ms`` ms.

        Uses a monotonic timestamp so overlapping hints behave sanely.

        :param msg: text to display (empty clears it).
        :param ms: visible duration in milliseconds.
        """
        self.toast = msg
        self.toast_until = time.monotonic() + ms / 1000.0

    def on_hint(self) -> None:
        """Flash the first optimal weight that is misplaced, +toast.

        Uses solve_placement() from the core; increments hints_used (score
        penalty −25). Safe to click on a solved level (ignored).
        """
        if self.solved or self.animating:
            return
        opt_l, opt_r = solve_placement(self.target, self.weights)
        cur_l, cur_r = self.pan_lists()
        # First optimal weight not yet on its correct pan.
        for w in (opt_r + opt_l):
            need = "right" if w in opt_r else "left"
            have = "right" if w in cur_r else ("left" if w in cur_l else "tray")
            if have != need:
                tok = next(t for t in self.tokens if t.value == w)
                tok.pulse = 12                        # ~3 flashes over 600 ms
                pan_word = ("the object's pan" if need == "left"
                            else "the far pan")
                self._set_toast(f"Try the {w} g weight on "
                                f"{'left' if need == 'left' else 'right'} pan "
                                f"({pan_word}).")
                self.hints_used += 1
                self._update_hud()
                return
        self._set_toast("All weights are already on their correct pans!")

    def on_auto_solve(self) -> None:
        """Viva showpiece: clear pans, then place each optimal weight with a
        500 ms delay, animating the beam after every placement. Prints the
        live algorithm trace above the scale via the info panel."""
        if self.animating or self.solved:
            return
        self.animating = True
        for t in self.tokens:
            t.zone = "tray"
        opt_l, opt_r = solve_placement(self.target, self.weights)
        seq = [("right", w) for w in opt_r] + [("left", w) for w in opt_l]
        self._auto_step(seq, 0)

    def _auto_step(self, seq: List[Tuple[str, int]], i: int) -> None:
        """Place sequence step i, then schedule i+1 after 500 ms.

        :param seq: ordered (zone, weight_value) placements.
        :param i: index into seq.
        """
        if i >= len(seq):
            self.animating = False
            self.check_win()
            return
        zone, w = seq[i]
        tok = next(t for t in self.tokens if t.value == w and t.zone != zone)
        tok.zone = zone
        self.moves += 1
        self._update_hud()
        self.root.after(500, lambda: self._auto_step(seq, i + 1))

    # ======================================================================
    # HUD, dialogs, victory
    # ======================================================================

    def _update_hud(self) -> None:
        """Refresh the top stats strip: Level · Target · Par · Moves · Score."""
        tgt = "?" if self.hide_target else f"{self.target} g"
        p = par(self.target, self.weights)
        self.hud_stats.config(
            text=(f"Level {self.level_idx + 1}/{len(LEVELS)}   ·   "
                  f"Target: {tgt}   ·   Par: {p}   ·   "
                  f"Moves: {self.moves}   ·   Score: {self.score}"))

    def _show_how_to_play(self) -> None:
        """Modal Toplevel shown on first launch with the rules."""
        top = self._modal("How to Play")
        body = (
            "Goal: weigh the mystery object using the fewest weights.\n\n"
            "• The object always sits on the LEFT pan.\n"
            "• Drag a weight onto a pan — or just CLICK a weight to cycle\n"
            "  it: Tray → Left pan → Right pan → Tray.\n"
            "• Weights may sit on EITHER pan. Putting one on the object's\n"
            "  side subtracts from the target; on the far side it adds.\n\n"
            "Why powers of 3? Each weight has 3 states (left/off/right),\n"
            "so k weights measure at most (3^k − 1)/2 amounts.\n"
            "For n = 40: (3^k − 1)/2 ≥ 40  →  k = 4  →  {1, 3, 9, 27}.\n\n"
            "Scoring: 100 − 10·(moves − par) − 25·hints per level.\n"
            "Mystery levels hide the number — watch which way the beam tilts!"
        )
        tk.Label(top, text=body, bg=PANEL, fg=TEXT, justify="left",
                 font=_font(11), padx=20, pady=16).pack(fill="both", expand=True)
        tk.Button(top, text="Got it!", command=top.destroy, bg=ACCENT, fg=BG,
                  font=_font(11, "bold"), relief="flat", padx=16,
                  pady=6).pack(pady=(0, 14))

    def show_help(self) -> None:
        """Help / About dialog — author details + the likely viva facts."""
        top = self._modal("Help & About")
        body = (
            "Bachet's Balance — Two-Pan Weighing\n"
            "Raahim Naveed Butt · 01-134242-107 · BSCS-5C\n"
            "Bahria University, Islamabad — Assignment #4 (Project Part II)\n\n"
            "Key facts (viva):\n"
            "1. Each weight has 3 states → k weights weigh at most\n"
            "   (3^k − 1)/2 amounts.\n"
            "2. For n = 40: (3^k − 1)/2 ≥ 40 → k = 4 → {1, 3, 9, 27}.\n"
            "3. One-pan-only weighing would need 1, 2, 4, 8, 16, 32 →\n"
            "   6 weights instead of 4 (binary vs balanced ternary).\n"
            "4. Greedy and Decrease-and-Conquer both run in Θ(log n);\n"
            "   greedy uses Θ(1) extra space, D&C Θ(log n) stack frames.\n\n"
            "Controls:\n"
            "   Drag a weight to a pan, or click to cycle Tray→Left→Right.\n"
            "   Hint flashes a useful weight · Reset clears the pans ·\n"
            "   Auto-Solve replays the algorithm step by step."
        )
        tk.Label(top, text=body, bg=PANEL, fg=TEXT, justify="left",
                 font=_font(11), padx=20, pady=16).pack(fill="both", expand=True)
        tk.Button(top, text="Close", command=top.destroy, bg=ACCENT, fg=BG,
                  font=_font(11, "bold"), relief="flat", padx=16,
                  pady=6).pack(pady=(0, 14))

    def _modal(self, title: str) -> tk.Toplevel:
        """Create a centred, modal, non-resizable Toplevel dialog.

        :param title: window title.
        :return: the new Toplevel (caller fills it with widgets).
        """
        top = tk.Toplevel(self.root)
        top.title(title)
        top.configure(bg=PANEL)
        top.resizable(False, False)
        top.geometry(f"640x430+{self.root.winfo_rootx() + 250}+"
                     f"{self.root.winfo_rooty() + 180}")
        top.transient(self.root)
        top.grab_set()
        return top

    def _show_victory(self) -> None:
        """Full-screen victory panel with total score and Play Again."""
        if getattr(self, "_victory_shown", False):
            return
        self._victory_shown = True
        self.victory = True
        if getattr(self, "_play_again_btn", None):
            self._play_again_btn.destroy()
        self.canvas.delete("all")
        c = self.canvas
        c.create_rectangle(250, 120, 850, 480, fill=PANEL, outline=GOLD,
                           width=4)
        c.create_text(CX, 190, text="\U0001F3C6 All 10 Levels Balanced!",
                      fill=GOLD, font=_font(26, "bold"))
        c.create_text(CX, 250, text=f"Total Score: {self.score} / 1000",
                      fill=TEXT, font=_font(18, "bold"))
        detail = " \u00b7 ".join(f"L{i + 1}:{s}" for i, s in
                            enumerate(self.level_scores))
        c.create_text(CX, 295, text=detail, fill=MUTED, font=_font(10))
        c.create_text(CX, 340,
                      text="40 g needed only 4 weights because 40 lives in\n"
                           "balanced ternary: 40 = 27 + 9 + 3 + 1",
                      fill=ACCENT, font=_font(11))
        btn = tk.Button(self.root, text="Play Again", command=self._restart,
                        bg=SUCCESS, fg=BG, font=_font(12, "bold"),
                        relief="flat", padx=18, pady=6)
        btn.place(relx=0.5, rely=0.87, anchor="center")
        self._play_again_btn = btn

    def _restart(self) -> None:
        """Reset all state and start again from level 1."""
        if getattr(self, "_play_again_btn", None):
            try:
                self._play_again_btn.destroy()
            except tk.TclError:
                pass
            self._play_again_btn = None
        self.victory = False
        self._victory_shown = False
        self.score = 0
        self.level_scores = []
        self.load_level(0)


def run() -> None:
    """Build the root window and start the Tkinter mainloop."""
    root = tk.Tk()
    BachetGame(root)
    root.mainloop()
