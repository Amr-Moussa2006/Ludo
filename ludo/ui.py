"""tkinter UI for Ludo.

Screens: main menu -> setup (players / AI) -> game.
In game there is a pause menu with Continue, New game (reset board) and Main menu.

All rules live in ``GameController``; this file only draws the state and turns
clicks into controller calls.
"""

from __future__ import annotations

import math
import random
import tkinter as tk
from typing import Callable, Dict, List, Optional, Tuple

from . import layout
from .board import COLORS, HOME, SAFE_TILES, YARD, Move
from .game import Event, EventKind, GameConfig, GameController, Phase

# --- look & feel -----------------------------------------------------------
CELL = 40
BOARD_PX = layout.GRID * CELL
PLAYER_COLORS = {0: "#e53935", 1: "#43a047", 2: "#fdd835", 3: "#1e88e5"}
LIGHT_COLORS = {0: "#ffcdd2", 1: "#c8e6c9", 2: "#fff9c4", 3: "#bbdefb"}
INACTIVE_COLOR = "#b0bec5"
BG = "#263238"
PANEL = "#37474f"
FG = "#eceff1"
ACCENT = "#ffb300"
FONT = ("Helvetica", 12)
FONT_BOLD = ("Helvetica", 12, "bold")

# --- timing (milliseconds) ---------------------------------------------------
AI_DELAY_MS = 700
DICE_FRAMES = 7
DICE_FRAME_MS = 55

DIFFICULTY_RANDOMNESS = {"Easy": 0.5, "Normal": 0.15, "Hard": 0.0}

PIPS = {
    1: [(0.5, 0.5)],
    2: [(0.27, 0.27), (0.73, 0.73)],
    3: [(0.27, 0.27), (0.5, 0.5), (0.73, 0.73)],
    4: [(0.27, 0.27), (0.73, 0.27), (0.27, 0.73), (0.73, 0.73)],
    5: [(0.27, 0.27), (0.73, 0.27), (0.5, 0.5), (0.27, 0.73), (0.73, 0.73)],
    6: [(0.27, 0.25), (0.73, 0.25), (0.27, 0.5), (0.73, 0.5), (0.27, 0.75), (0.73, 0.75)],
}


def make_button(parent: tk.Widget, text: str, command: Callable[[], None], width: int = 18,
                color: str = ACCENT) -> tk.Button:
    return tk.Button(
        parent, text=text, command=command, width=width, font=FONT_BOLD,
        bg=color, fg="#1b1b1b", activebackground="#ffd54f", activeforeground="#1b1b1b",
        relief="flat", bd=0, padx=8, pady=8, cursor="hand2",
        disabledforeground="#78909c",
    )


# ===========================================================================
# App
# ===========================================================================
class LudoApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Ludo")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.screen: Optional[tk.Frame] = None
        self.bind("<Escape>", self._on_escape)
        self.show_main_menu()

    def _switch(self, screen: tk.Frame) -> None:
        if self.screen is not None:
            self.screen.destroy()
        self.screen = screen
        screen.pack()

    def show_main_menu(self) -> None:
        self._switch(MainMenu(self))

    def show_setup(self) -> None:
        self._switch(SetupScreen(self))

    def start_game(self, config: GameConfig) -> None:
        self._switch(GameScreen(self, config))

    def _on_escape(self, _event: tk.Event) -> None:
        if isinstance(self.screen, GameScreen):
            self.screen.toggle_pause()


# ===========================================================================
# Menus
# ===========================================================================
class MainMenu(tk.Frame):
    def __init__(self, app: LudoApp) -> None:
        super().__init__(app, bg=BG, width=520, height=520)
        self.pack_propagate(False)
        tk.Label(self, text="LUDO", font=("Helvetica", 56, "bold"), bg=BG, fg=ACCENT).pack(pady=(90, 4))
        row = tk.Frame(self, bg=BG)
        row.pack(pady=(0, 50))
        for seat in range(4):
            tk.Label(row, text="●", font=("Helvetica", 26), bg=BG, fg=PLAYER_COLORS[seat]).pack(side="left", padx=4)
        make_button(self, "Start Game", app.show_setup).pack(pady=8)
        make_button(self, "Leave", app.destroy, color="#cfd8dc").pack(pady=8)


class SetupScreen(tk.Frame):
    def __init__(self, app: LudoApp) -> None:
        super().__init__(app, bg=BG, width=520, height=520)
        self.app = app
        self.pack_propagate(False)
        self.players_var = tk.IntVar(value=4)
        self.ai_var = tk.IntVar(value=3)
        self.difficulty_var = tk.StringVar(value="Normal")

        tk.Label(self, text="New Game", font=("Helvetica", 30, "bold"), bg=BG, fg=ACCENT).pack(pady=(50, 24))

        self._section("Number of players")
        row = tk.Frame(self, bg=BG)
        row.pack(pady=(0, 14))
        for n in (2, 3, 4):
            self._radio(row, str(n), self.players_var, n, self._players_changed)

        self._section("How many of them are AI")
        self.ai_row = tk.Frame(self, bg=BG)
        self.ai_row.pack(pady=(0, 14))

        self._section("AI difficulty")
        row = tk.Frame(self, bg=BG)
        row.pack(pady=(0, 6))
        for name in DIFFICULTY_RANDOMNESS:
            self._radio(row, name, self.difficulty_var, name, None, width=7)

        self.summary = tk.Label(self, text="", font=FONT, bg=BG, fg="#b0bec5")
        self.summary.pack(pady=(10, 14))

        make_button(self, "Start", self._start).pack(pady=4)
        make_button(self, "Back", app.show_main_menu, color="#cfd8dc").pack(pady=4)
        self._players_changed()

    def _section(self, text: str) -> None:
        tk.Label(self, text=text, font=FONT_BOLD, bg=BG, fg=FG).pack(pady=(0, 6))

    def _radio(self, parent: tk.Widget, text: str, var: tk.Variable, value, command, width: int = 4) -> None:
        tk.Radiobutton(
            parent, text=text, variable=var, value=value, command=command, indicatoron=False,
            width=width, font=FONT_BOLD, bg=PANEL, fg=FG, selectcolor=ACCENT, activebackground="#546e7a",
            activeforeground=FG, relief="flat", bd=0, padx=6, pady=6, cursor="hand2",
        ).pack(side="left", padx=4)

    def _players_changed(self) -> None:
        n = self.players_var.get()
        # at least one human player, so AI can be 0 .. n-1
        if self.ai_var.get() > n - 1:
            self.ai_var.set(n - 1)
        for child in self.ai_row.winfo_children():
            child.destroy()
        for k in range(0, n):
            self._radio(self.ai_row, str(k), self.ai_var, k, self._update_summary)
        self._update_summary()

    def _update_summary(self) -> None:
        n, ai = self.players_var.get(), self.ai_var.get()
        humans = n - ai
        self.summary.config(text=f"{humans} human{'s' if humans != 1 else ''} + {ai} AI")

    def _start(self) -> None:
        config = GameConfig(
            num_players=self.players_var.get(),
            num_ai=self.ai_var.get(),
            ai_randomness=DIFFICULTY_RANDOMNESS[self.difficulty_var.get()],
        )
        self.app.start_game(config)


# ===========================================================================
# Game screen
# ===========================================================================
class GameScreen(tk.Frame):
    def __init__(self, app: LudoApp, config: GameConfig) -> None:
        super().__init__(app, bg=BG)
        self.app = app
        self.config_ = config
        self.controller = GameController(config)

        self.paused = False
        self.rolling = False
        self.shown_roll: Optional[int] = None
        self._job: Optional[str] = None
        self.overlay: Optional[tk.Frame] = None

        self._build_widgets()
        self._draw_board()
        self._log("Game started. Good luck!")
        self._advance()

    # ---- construction -------------------------------------------------
    def _build_widgets(self) -> None:
        self.canvas = tk.Canvas(self, width=BOARD_PX, height=BOARD_PX, bg="#ffffff", highlightthickness=0)
        self.canvas.grid(row=0, column=0, padx=(12, 6), pady=12)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Motion>", self._on_canvas_motion)

        side = tk.Frame(self, bg=PANEL, width=250, height=BOARD_PX)
        side.grid(row=0, column=1, padx=(6, 12), pady=12, sticky="ns")
        side.pack_propagate(False)

        self.turn_label = tk.Label(side, text="", font=("Helvetica", 15, "bold"), bg=PANEL, fg=FG,
                                   justify="center", wraplength=226)
        self.turn_label.pack(pady=(16, 4), fill="x")
        self.hint_label = tk.Label(side, text="", font=FONT, bg=PANEL, fg="#b0bec5", wraplength=226)
        self.hint_label.pack(pady=(0, 10))

        self.dice_canvas = tk.Canvas(side, width=92, height=92, bg=PANEL, highlightthickness=0)
        self.dice_canvas.pack(pady=4)
        self.dice_canvas.bind("<Button-1>", lambda _e: self._on_roll_click())

        self.roll_btn = make_button(side, "Roll Dice", self._on_roll_click, width=16)
        self.roll_btn.pack(pady=8)

        self.log_text = tk.Text(side, height=12, width=28, bg="#263238", fg=FG, font=("Helvetica", 10),
                                relief="flat", state="disabled", wrap="word")
        self.log_text.pack(padx=10, pady=(6, 8), fill="both", expand=True)
        for seat, color in PLAYER_COLORS.items():
            self.log_text.tag_config(f"p{seat}", foreground=color if seat != 2 else "#fdd835")

        make_button(side, "Pause", self.toggle_pause, width=16, color="#cfd8dc").pack(pady=(0, 14))

    def _draw_board(self) -> None:
        c, S = self.canvas, CELL
        active = set(self.config_.seats)

        # yards
        for seat, (ox, oy) in layout.YARD_ORIGIN.items():
            color = PLAYER_COLORS[seat] if seat in active else INACTIVE_COLOR
            c.create_rectangle(ox * S, oy * S, (ox + 6) * S, (oy + 6) * S, fill=color, outline="#222", width=2)
            c.create_rectangle((ox + 1) * S, (oy + 1) * S, (ox + 5) * S, (oy + 5) * S, fill="#ffffff", outline="")
            for sx, sy in layout.YARD_SLOTS[seat]:
                r = 0.42 * S
                c.create_oval(sx * S - r, sy * S - r, sx * S + r, sy * S + r,
                              fill=LIGHT_COLORS[seat] if seat in active else "#eceff1", outline="")

        # outer track
        for tile, (col, row) in enumerate(layout.TRACK):
            fill = "#ffffff"
            if tile % 13 == 0:
                seat = tile // 13
                fill = PLAYER_COLORS[seat] if seat in active else INACTIVE_COLOR
            c.create_rectangle(col * S, row * S, (col + 1) * S, (row + 1) * S, fill=fill, outline="#555")
            if tile in SAFE_TILES and tile % 13 != 0:
                c.create_text((col + 0.5) * S, (row + 0.5) * S, text="★", font=("Helvetica", 18), fill="#757575")

        # home columns
        for seat, cells in layout.HOME_COLUMN.items():
            color = PLAYER_COLORS[seat] if seat in active else INACTIVE_COLOR
            for col, row in cells:
                c.create_rectangle(col * S, row * S, (col + 1) * S, (row + 1) * S, fill=color, outline="#555")

        # centre triangles
        for seat, pts in layout.CENTER_TRIANGLES.items():
            color = PLAYER_COLORS[seat] if seat in active else INACTIVE_COLOR
            flat = [v * S for p in pts for v in p]
            c.create_polygon(flat, fill=color, outline="#555")

    # ---- positions ----------------------------------------------------
    def _piece_pixels(self) -> Dict[Tuple[int, int], Tuple[float, float, float]]:
        """(player, piece) -> (x, y, radius) in pixels, with stacked pieces fanned out."""
        state = self.controller.state
        base: Dict[Tuple[int, int], Tuple[float, float, int]] = {}
        groups: Dict[Tuple[float, float], List[Tuple[int, int]]] = {}
        for p in state.players:
            for i, prog in enumerate(state.pieces[p]):
                gx, gy = layout.piece_position(p, i, prog)
                base[(p, i)] = (gx, gy, prog)
                if prog != YARD and prog != HOME:
                    groups.setdefault((round(gx, 3), round(gy, 3)), []).append((p, i))

        out: Dict[Tuple[int, int], Tuple[float, float, float]] = {}
        for key, (gx, gy, prog) in base.items():
            radius = 0.33
            if prog == HOME:
                radius = 0.17
            group = groups.get((round(gx, 3), round(gy, 3)))
            if group and len(group) > 1:
                k = group.index(key)
                angle = 2 * math.pi * k / len(group) + math.pi / 4
                gx += 0.2 * math.cos(angle)
                gy += 0.2 * math.sin(angle)
                radius = 0.24
            out[key] = (gx * CELL, gy * CELL, radius * CELL)
        return out

    # ---- drawing ------------------------------------------------------
    def _refresh(self) -> None:
        ctrl = self.controller
        # turn label
        if ctrl.game_over:
            self.turn_label.config(text=f"{self._name(ctrl.winner)} wins!", fg=PLAYER_COLORS[ctrl.winner])
            self.hint_label.config(text="")
        else:
            p = ctrl.current_player
            self.turn_label.config(text=f"{self._name(p)}'s turn", fg=PLAYER_COLORS[p])
            if self.paused:
                hint = "Paused"
            elif ctrl.is_ai_turn:
                hint = "AI is playing..."
            elif ctrl.phase is Phase.AWAIT_ROLL:
                hint = "Roll the dice"
            else:
                hint = "Click a highlighted piece to move it"
            self.hint_label.config(text=hint)

        can_roll = (not self.paused and not self.rolling and ctrl.is_human_turn
                    and ctrl.phase is Phase.AWAIT_ROLL)
        self.roll_btn.config(state="normal" if can_roll else "disabled")

        self._draw_dynamic()
        self._draw_dice()

    def _draw_dynamic(self) -> None:
        c, S = self.canvas, CELL
        c.delete("dyn")
        ctrl = self.controller
        pix = self._piece_pixels()

        # highlight the current player's yard
        if not ctrl.game_over:
            ox, oy = layout.YARD_ORIGIN[ctrl.current_player]
            c.create_rectangle(ox * S + 3, oy * S + 3, (ox + 6) * S - 3, (oy + 6) * S - 3,
                               outline="#ffffff", width=4, dash=(8, 6), tags="dyn")

        movable: Dict[int, Move] = {}
        if ctrl.phase is Phase.AWAIT_MOVE and ctrl.is_human_turn and not self.paused:
            movable = {m.piece: m for m in ctrl.valid_moves}
            # destination markers
            for m in ctrl.valid_moves:
                gx, gy = layout.piece_position(m.player, m.piece, m.to_progress)
                r = 0.38 * S
                c.create_oval(gx * S - r, gy * S - r, gx * S + r, gy * S + r,
                              outline="#212121", width=3, dash=(4, 3), tags="dyn")

        # pieces (movable ones last so they sit on top)
        order = sorted(pix.items(), key=lambda kv: (kv[0][0] == ctrl.current_player and kv[0][1] in movable))
        for (p, i), (x, y, r) in order:
            is_movable = p == ctrl.current_player and i in movable
            c.create_oval(x - r, y - r, x + r, y + r, fill=PLAYER_COLORS[p],
                          outline="#212121", width=2, tags="dyn")
            c.create_oval(x - r * 0.45, y - r * 0.55, x + r * 0.15, y - r * 0.05,
                          fill="#ffffff", outline="", stipple="gray50", tags="dyn")
            if is_movable:
                c.create_oval(x - r - 4, y - r - 4, x + r + 4, y + r + 4,
                              outline=ACCENT, width=4, tags="dyn")

    def _draw_dice(self) -> None:
        d = self.dice_canvas
        d.delete("all")
        d.create_rectangle(6, 6, 86, 86, fill="#fafafa", outline="#212121", width=3)
        if self.shown_roll:
            for fx, fy in PIPS[self.shown_roll]:
                x, y = 6 + fx * 80, 6 + fy * 80
                d.create_oval(x - 7, y - 7, x + 7, y + 7, fill="#212121", outline="")

    def _log(self, text: str, player: Optional[int] = None) -> None:
        t = self.log_text
        t.config(state="normal")
        t.insert("end", text + "\n", f"p{player}" if player is not None else ())
        t.see("end")
        t.config(state="disabled")

    def _clear_log(self) -> None:
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")

    # ---- naming / messages ---------------------------------------------
    def _name(self, player: int) -> str:
        name = COLORS[player].title()
        return f"{name} (AI)" if player in self.config_.ai_seats else name

    def _describe(self, e: Event) -> Optional[str]:
        n = self._name(e.player)
        if e.kind is EventKind.ROLL:
            return f"{n} rolled {e.roll}"
        if e.kind is EventKind.MOVE:
            m = e.move
            if m.reaches_home:
                text = f"{n} gets a piece home!"
            elif m.leaves_yard:
                text = f"{n} brings a piece out"
            elif m.enters_home_column:
                text = f"{n} enters the home column"
            else:
                text = f"{n} moves {m.distance_gained}"
            if e.captured:
                victims = sorted({self._name(cp) for cp, _ in e.captured})
                text += f" and captures {', '.join(victims)}!"
            return text
        if e.kind is EventKind.NO_MOVES:
            return f"{n} has no valid move"
        if e.kind is EventKind.THREE_SIXES:
            return f"{n} rolled three 6s in a row, turn lost"
        if e.kind is EventKind.EXTRA_TURN:
            return f"{n} rolls again"
        if e.kind is EventKind.WIN:
            return f"{n} wins the game!"
        return None  # TURN_CHANGE

    def _handle_events(self, events: List[Event]) -> None:
        for e in events:
            if e.kind is EventKind.ROLL:
                self.shown_roll = e.roll
            text = self._describe(e)
            if text:
                self._log(text, e.player)

    # ---- flow ---------------------------------------------------------
    def _cancel_job(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _advance(self) -> None:
        """Redraw, then schedule whatever should happen next."""
        self._cancel_job()
        self._refresh()
        ctrl = self.controller
        if ctrl.game_over:
            self._show_winner()
            return
        if self.paused:
            return
        if ctrl.is_ai_turn:
            self._job = self.after(AI_DELAY_MS, self._ai_tick)

    def _animate_dice(self, done: Callable[[], None], frames: int = DICE_FRAMES) -> None:
        self._job = None
        if self.paused:
            return
        self.rolling = True
        if frames <= 0:
            self.rolling = False
            done()
            return
        self.shown_roll = random.randint(1, 6)
        self._draw_dice()
        self._job = self.after(DICE_FRAME_MS, lambda: self._animate_dice(done, frames - 1))

    def _ai_tick(self) -> None:
        self._job = None
        ctrl = self.controller
        if self.paused or not ctrl.is_ai_turn:
            return
        if ctrl.phase is Phase.AWAIT_ROLL:
            self._animate_dice(self._ai_do_step)
        else:
            self._ai_do_step()

    def _ai_do_step(self) -> None:
        if self.paused or not self.controller.is_ai_turn:
            return
        self._handle_events(self.controller.ai_step())
        self._advance()

    def _on_roll_click(self) -> None:
        ctrl = self.controller
        if (self.paused or self.rolling or not ctrl.is_human_turn
                or ctrl.phase is not Phase.AWAIT_ROLL):
            return
        self.roll_btn.config(state="disabled")
        self._animate_dice(self._human_roll)

    def _human_roll(self) -> None:
        if self.paused:
            return
        self._handle_events(self.controller.roll())
        self._advance()

    def _find_move_at(self, x: float, y: float) -> Optional[Move]:
        ctrl = self.controller
        if (self.paused or ctrl.phase is not Phase.AWAIT_MOVE or not ctrl.is_human_turn):
            return None
        pix = self._piece_pixels()
        best, best_d = None, None
        for m in ctrl.valid_moves:
            px, py, r = pix[(m.player, m.piece)]
            d = math.hypot(px - x, py - y)
            if d <= r + 6 and (best_d is None or d < best_d):
                best, best_d = m, d
        return best

    def _on_canvas_click(self, event: tk.Event) -> None:
        move = self._find_move_at(event.x, event.y)
        if move is not None:
            self._handle_events(self.controller.play_move(move))
            self._advance()

    def _on_canvas_motion(self, event: tk.Event) -> None:
        self.canvas.config(cursor="hand2" if self._find_move_at(event.x, event.y) else "")

    # ---- pause / overlays -----------------------------------------------
    def toggle_pause(self) -> None:
        if self.controller.game_over:
            return
        if self.paused:
            self._resume()
        else:
            self._pause()

    def _pause(self) -> None:
        self.paused = True
        self.rolling = False
        self._cancel_job()
        self.shown_roll = self.controller.last_roll
        self._refresh()
        self._show_overlay("Paused", [
            ("Continue", self._resume),
            ("New game / reset board", self._new_game),
            ("Main menu", self._leave),
        ])

    def _resume(self) -> None:
        self._hide_overlay()
        self.paused = False
        self._advance()

    def _new_game(self) -> None:
        self._hide_overlay()
        self._cancel_job()
        self.paused = False
        self.rolling = False
        self.shown_roll = None
        self.controller.reset()
        self._clear_log()
        self._log("New game started.")
        self._advance()

    def _leave(self) -> None:
        self._cancel_job()
        self.app.show_main_menu()

    def _show_winner(self) -> None:
        if self.overlay is not None:
            return
        winner = self.controller.winner
        self._show_overlay(f"{self._name(winner)} wins!", [
            ("Play again", self._new_game),
            ("Main menu", self._leave),
        ], title_color=PLAYER_COLORS[winner])

    def _show_overlay(self, title: str, buttons: List[Tuple[str, Callable[[], None]]],
                      title_color: str = ACCENT) -> None:
        self._hide_overlay()
        box = tk.Frame(self, bg=PANEL, bd=0, highlightthickness=3, highlightbackground=ACCENT)
        tk.Label(box, text=title, font=("Helvetica", 24, "bold"), bg=PANEL, fg=title_color).pack(padx=40, pady=(24, 14))
        for text, cmd in buttons:
            make_button(box, text, cmd, width=22).pack(padx=40, pady=6)
        tk.Frame(box, bg=PANEL, height=14).pack()
        box.place(x=12 + BOARD_PX // 2, y=12 + BOARD_PX // 2, anchor="center")
        box.lift()
        self.overlay = box

    def _hide_overlay(self) -> None:
        if self.overlay is not None:
            self.overlay.destroy()
            self.overlay = None

    def destroy(self) -> None:
        self._cancel_job()
        super().destroy()


def main() -> None:
    LudoApp().mainloop()


if __name__ == "__main__":
    main()
