"""
begin.py  -  the play screen: board, pieces, dice, turns, AI and the pause menu.

* The game is always 4 seats. The human players (chosen on the start screen)
  take the first seats, the computer plays the rest (see HUMAN_SEATS).
* The dice sits in the yard of the player whose turn it is. That yard is also
  highlighted and shows "PLAYER 1'S TURN" plus a hint ("TAP DICE TO ROLL", ...).
* ESC / P / the pause button (top-right) opens the pause menu:
  RESUME, RESTART, END.
"""
import math
import random
import pygame

from ai import choose_move
from board import (BOARD_SIZE, CELL, COLORS, LIGHT, SEAT_COLORS, SEAT_ROT, draw_board,
                   point_to_pixel, progress_to_point, rot_point, yard_rect)
from board_state import BoardState, HOME, YARD, MAX_CONSECUTIVE_SIXES
from dice import Dice
from menu import Menu
from pieces import PIECE_COLORS, create_all_pieces
from start_screen import HUMAN_SEATS, TEXT_DARK, TEXT_MUTED

# ---------------------------------------------------------------- tuning
AI_RANDOMNESS = 0.10        # 0 = always the best move, 1 = always random
AI_ROLL_DELAY = 0.8         # seconds before the computer rolls
AI_MOVE_DELAY = 0.55        # "thinking" time after the computer's roll
AUTO_MOVE_DELAY = 0.45      # a human with only one possible move is moved automatically
SKIP_DELAY = 1.1            # how long "NO MOVES" stays on screen
SETTLE_DELAY = 0.25
STEP_TIME = 0.13            # seconds per square while a piece walks

PIECE_H = int(CELL * 0.95)
STACK_H = int(CELL * 0.78)  # pieces sharing a square are drawn smaller
HOME_H = int(CELL * 0.62)   # finished pieces
FEET = int(CELL * 0.22)
STACK_STEP = 12

PAUSE_CENTER = (BOARD_SIZE - 24, 24)
PAUSE_R = 17

GREEN, GREEN_H = COLORS["green"], (0, 190, 95)
BLUE, BLUE_H = COLORS["blue"], (80, 165, 250)
RED, RED_H = COLORS["red"], (245, 95, 108)


# ---------------------------------------------------------------- helpers
class PathAnim:
    """A piece travelling through a list of points (with a little hop per step)."""

    def __init__(self, pts, step, hop):
        self.pts = [tuple(p) for p in pts]
        self.step, self.hop = step, hop
        self.total = step * (len(self.pts) - 1)
        self.t = 0.0

    @property
    def done(self):
        return self.t >= self.total

    def update(self, dt):
        self.t += dt

    def pos(self):
        if len(self.pts) == 1:
            return self.pts[0]
        i = min(int(self.t / self.step), len(self.pts) - 2)
        f = min(1.0, (self.t - i * self.step) / self.step)
        if len(self.pts) == 2:
            f = f * f * (3 - 2 * f)                  # ease single long jumps
        (x0, y0), (x1, y1) = self.pts[i], self.pts[i + 1]
        return (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f - math.sin(math.pi * f) * self.hop)


def finished_point(seat, idx):
    """Where a finished piece rests inside its colour's centre triangle."""
    return rot_point(6.62, 7.5 + (idx - 1.5) * 0.3, SEAT_ROT[seat])


# ---------------------------------------------------------------- screen
class BeginScreen:
    def __init__(self):
        self.board_surface = pygame.Surface((BOARD_SIZE, BOARD_SIZE))
        draw_board(self.board_surface)

        self.name_font = pygame.font.Font(None, 25)
        self.hint_font = pygame.font.Font(None, 22)

        self.rng = random.Random()
        self.num_humans = 1
        self.mouse = (-1, -1)

        self.pause_menu = Menu("PAUSED", [
            ("RESUME", "resume", GREEN, GREEN_H),
            ("RESTART", "restart", BLUE, BLUE_H),
            ("END", "end", RED, RED_H),
        ], esc_action="resume")
        self.win_menu = Menu("WINNER", [
            ("PLAY AGAIN", "restart", GREEN, GREEN_H),
            ("END", "end", RED, RED_H),
        ])
        self.new_game(1)

    # ------------------------------------------------------------ setup
    def on_enter(self, num_humans=1):
        """Called by main.py when the player presses PLAY on the start screen."""
        self.new_game(num_humans)

    def new_game(self, num_humans=None):
        if num_humans is not None:
            self.num_humans = max(1, min(4, int(num_humans)))
        self.humans = set(HUMAN_SEATS[self.num_humans])
        self.state = BoardState.for_player_count(4)
        self.order = list(self.state.players)
        self.names, n = {}, 0
        for seat in self.order:
            if seat in self.humans:
                n += 1
                self.names[seat] = f"PLAYER {n}"
            else:
                self.names[seat] = "CPU"

        self.pieces = create_all_pieces(height=PIECE_H)
        self.dice = Dice(self.rng)
        self.pos = {}            # (seat, idx) -> [x, y] pixels where it is drawn right now
        self.heights = {}
        self.anims = {}          # (seat, idx) -> PathAnim
        self.effects = []        # capture bursts
        self.mover_key = None
        self.chosen = None
        self.moves = []
        self.movable = set()
        self.sixes = 0
        self.bonus = False
        self.winner = None
        self.paused = False
        self.skip_msg = ""
        self.anim_t = 0.0
        self.turn_i = 0
        self._begin_turn()
        self._update_positions(0.0, snap=True)
        self._sync_pieces()

    @property
    def seat(self):
        return self.order[self.turn_i]

    @property
    def color(self):
        return SEAT_COLORS[self.seat]

    # ------------------------------------------------------------ turn flow
    def _begin_turn(self, bonus=False):
        self.dice.reset()
        self.bonus = bonus
        self.phase = "WAIT_ROLL"
        self.timer = AI_ROLL_DELAY
        self.movable = set()

    def _next_turn(self):
        self.turn_i = (self.turn_i + 1) % len(self.order)
        self.sixes = 0
        self._begin_turn()

    def _start_roll(self):
        self.bonus = False
        self.dice.roll()
        self.phase = "ROLLING"

    def _after_roll(self):
        v = self.dice.value
        self.sixes = self.sixes + 1 if v == 6 else 0
        if self.sixes >= MAX_CONSECUTIVE_SIXES:
            self.sixes = 0
            self._skip("THREE 6s! SKIP")
            return
        self.moves = self.state.get_valid_moves(self.seat, v)
        if not self.moves:
            self._skip("NO MOVES")
            return

        if self.seat in self.humans:
            distinct = {m.from_progress for m in self.moves}
            if len(distinct) == 1:                       # only one thing to do: just do it
                self.chosen = self.moves[0]
                self.phase, self.timer = "AUTO", AUTO_MOVE_DELAY
            else:
                self.movable = {m.piece for m in self.moves}
                self.phase = "CHOOSE"
        else:
            self.chosen = choose_move(self.moves, self.state, rng=self.rng,
                                      randomness=AI_RANDOMNESS)
            self.phase, self.timer = "AI_THINK", AI_MOVE_DELAY

    def _skip(self, msg):
        self.skip_msg = msg
        self.phase, self.timer = "SKIP", SKIP_DELAY

    def _start_move(self, move):
        self.chosen = move
        self.movable = set()
        seat, idx = move.player, move.piece
        key = (seat, idx)
        cur = tuple(self.pos[key])
        if move.leaves_yard:
            pts = [cur, self._prog_xy(seat, idx, 0)]
            anim = PathAnim(pts, 0.40, 28)
        else:
            pts = [cur] + [self._prog_xy(seat, idx, g)
                           for g in range(move.from_progress + 1, move.to_progress + 1)]
            anim = PathAnim(pts, STEP_TIME, 9)
        self.anims[key] = anim
        self.mover_key = key
        self.phase = "MOVING"

    def _finish_move(self):
        m = self.chosen
        captured = self.state.apply_move(m)
        self.anims.pop(self.mover_key, None)
        self.mover_key = None
        for cp, ci in captured:                           # send captured pieces home
            start = tuple(self.pos[(cp, ci)])
            self.anims[(cp, ci)] = PathAnim([start, self._prog_xy(cp, ci, YARD)], 0.6, 46)
            self.effects.append({"x": start[0], "y": start[1] - 16, "t": 0.0,
                                 "color": COLORS[SEAT_COLORS[cp]]})
        self.phase, self.timer = "SETTLE", SETTLE_DELAY

    def _end_of_move(self):
        if self.state.has_won(self.seat):
            self._win()
        elif self.chosen.grants_extra_turn:               # rolled a 6: roll again
            self._begin_turn(bonus=True)
        else:
            self._next_turn()

    def _win(self):
        self.phase = "WIN"
        self.winner = self.seat
        c = self.color
        self.win_menu.set_title(f"{self.names[self.seat]} WINS!", PIECE_COLORS[c]["dark"],
                                c.upper() if self.seat in self.humans else f"{c.upper()} CPU")
        self.win_menu.open()

    # ------------------------------------------------------------ positions
    def _prog_xy(self, seat, idx, prog):
        if prog == HOME:
            x, y = point_to_pixel(*finished_point(seat, idx))
            return (x, y + int(CELL * 0.15))
        x, y = point_to_pixel(*progress_to_point(seat, prog, idx))
        return (x, y + FEET)

    def _targets(self):
        """Resting pixel position for every piece (pieces sharing a square are fanned out)."""
        out, groups = {}, {}
        self.heights = {}
        for seat in self.order:
            for i, prog in enumerate(self.state.pieces[seat]):
                key = (seat, i)
                xy = self._prog_xy(seat, i, prog)
                out[key] = xy
                if key in self.anims:
                    self.heights[key] = PIECE_H
                    continue
                self.heights[key] = HOME_H if prog == HOME else PIECE_H
                groups.setdefault(xy, []).append(key)
        for xy, keys in groups.items():
            n = len(keys)
            if n > 1:
                for j, key in enumerate(sorted(keys)):
                    out[key] = (xy[0] + (j - (n - 1) / 2) * STACK_STEP, xy[1])
                    self.heights[key] = STACK_H
        return out

    def _update_positions(self, dt, snap=False):
        targets = self._targets()
        for key in list(self.anims):
            a = self.anims[key]
            a.update(dt)
            self.pos[key] = list(a.pos())
            if a.done and key != self.mover_key:
                del self.anims[key]
        k = min(1.0, dt * 16)
        for key, tgt in targets.items():
            if key in self.anims:
                continue
            cur = self.pos.get(key)
            if cur is None or snap:
                self.pos[key] = [float(tgt[0]), float(tgt[1])]
            else:
                cur[0] += (tgt[0] - cur[0]) * k
                cur[1] += (tgt[1] - cur[1]) * k

    def _sync_pieces(self):
        for (seat, i), (x, y) in self.pos.items():
            p = self.pieces[SEAT_COLORS[seat]][i]
            p.height = self.heights.get((seat, i), PIECE_H)
            p.pos = (int(x), int(y))

    def _piece_at(self, point):
        """The movable piece of the current player under `point` (front-most), or None."""
        best = None
        for idx in self.movable:
            p = self.pieces[self.color][idx]
            if p.rect.inflate(10, 10).collidepoint(point):
                if best is None or p.pos[1] > self.pieces[self.color][best].pos[1]:
                    best = idx
        return best

    # ------------------------------------------------------------ events
    def _human_can_roll(self):
        return self.phase == "WAIT_ROLL" and self.seat in self.humans

    def _pause_hit(self, pos):
        return math.hypot(pos[0] - PAUSE_CENTER[0], pos[1] - PAUSE_CENTER[1]) <= PAUSE_R + 4

    def _menu_action(self, action):
        if action == "resume":
            self.paused = False
        elif action == "restart":
            self.new_game()
        elif action == "end":
            return "start"
        return None

    def _open_pause(self):
        self.paused = True
        self.pause_menu.open()

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos

        if self.phase == "WIN":
            return self._menu_action(self.win_menu.handle_event(event))
        if self.paused:
            return self._menu_action(self.pause_menu.handle_event(event))

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_p):
                self._open_pause()
            elif event.key in (pygame.K_SPACE, pygame.K_RETURN) and self._human_can_roll():
                self._start_roll()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._pause_hit(event.pos):
                self._open_pause()
            elif self._human_can_roll():
                if self.dice.rect(yard_rect(self.color).center).collidepoint(event.pos):
                    self._start_roll()
            elif self.phase == "CHOOSE":
                idx = self._piece_at(event.pos)
                if idx is not None:
                    self._start_move(next(m for m in self.moves if m.piece == idx))
        return None

    # ------------------------------------------------------------ update
    def update(self, dt):
        dt = min(dt, 0.05)
        if self.paused:
            return
        self.anim_t += dt
        self.timer -= dt
        landed = self.dice.update(dt)

        for e in self.effects:
            e["t"] += dt
        self.effects = [e for e in self.effects if e["t"] < 0.5]

        p = self.phase
        if p == "WAIT_ROLL":
            if self.seat not in self.humans and self.timer <= 0:
                self._start_roll()
        elif p == "ROLLING":
            if landed:
                self._after_roll()
        elif p in ("AI_THINK", "AUTO"):
            if self.timer <= 0:
                self._start_move(self.chosen)
        elif p == "SKIP":
            if self.timer <= 0:
                self._next_turn()
        elif p == "MOVING":
            a = self.anims.get(self.mover_key)
            if a is None or a.done:
                self._finish_move()
        elif p == "SETTLE":
            if not self.anims and self.timer <= 0:
                self._end_of_move()

        self._update_positions(dt)
        self._sync_pieces()

    # ------------------------------------------------------------ drawing
    def _hint(self):
        human = self.seat in self.humans
        p = self.phase
        if p == "WAIT_ROLL":
            if human:
                return "ROLL AGAIN!" if self.bonus else "TAP DICE TO ROLL"
            return "THINKING..."
        if p == "ROLLING":
            return "ROLLING..."
        if p == "CHOOSE":
            return "PICK A PIECE"
        if p == "AI_THINK":
            return "THINKING..."
        if p == "SKIP":
            return self.skip_msg
        return ""

    def _text(self, surface, font, text, color, center):
        img = font.render(text, True, color)
        surface.blit(img, img.get_rect(center=center))

    def _draw_yards(self, surface):
        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 4)
        for seat in self.order:
            color = SEAT_COLORS[seat]
            r = yard_rect(color)
            cx, cy = r.center
            active = seat == self.seat and self.winner is None
            top, bottom = (cx, cy - int(1.73 * CELL)), (cx, cy + int(1.73 * CELL))
            dark = PIECE_COLORS[color]["dark"]

            if active:
                inner = pygame.Rect(0, 0, 4 * CELL, 4 * CELL)
                inner.center = r.center
                tint = pygame.Surface(inner.size, pygame.SRCALPHA)
                pygame.draw.rect(tint, (*LIGHT[color], int(70 + 60 * pulse)),
                                 tint.get_rect(), border_radius=12)
                surface.blit(tint, inner)
                glow = pygame.Surface(r.size, pygame.SRCALPHA)
                pygame.draw.rect(glow, (255, 255, 255, int(120 + 135 * pulse)),
                                 glow.get_rect().inflate(-14, -14), width=4, border_radius=14)
                surface.blit(glow, r)
                label = f"{self.names[seat]}'S TURN"
                self._text(surface, self.name_font, label, dark, top)
                self._text(surface, self.hint_font, self._hint(), dark, bottom)
            else:
                self._text(surface, self.name_font, self.names[seat], TEXT_MUTED, top)

    def _draw_pieces(self, surface):
        keys = list(self.pos)
        still = sorted((k for k in keys if k not in self.anims),
                       key=lambda k: (self.pos[k][1], self.pos[k][0]))
        flying = sorted((k for k in keys if k in self.anims), key=lambda k: self.pos[k][1])
        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 6)
        movable_pieces = ([self.pieces[self.color][i] for i in self.movable]
                          if self.phase == "CHOOSE" else [])
        hover = self._piece_at(self.mouse) if self.phase == "CHOOSE" else None

        # rings under movable pieces
        for p in movable_pieces:
            rect = pygame.Rect(0, 0, int(44 + 6 * pulse), 16)
            rect.center = (p.pos[0], p.pos[1] - 2)
            pygame.draw.ellipse(surface, (255, 255, 255), rect.inflate(6, 6), 3)
            pygame.draw.ellipse(surface, COLORS[self.color], rect, 3)

        for k in still + flying:
            self.pieces[SEAT_COLORS[k[0]]][k[1]].draw(surface)

        # bouncing arrows above movable pieces + destination preview on hover
        for p in movable_pieces:
            bounce = math.sin(self.anim_t * 7) * 4
            x, y = p.rect.centerx, p.rect.top - 6 + bounce
            tri = [(x - 9, y - 14), (x + 9, y - 14), (x, y)]
            pygame.draw.polygon(surface, COLORS[self.color], tri)
            pygame.draw.polygon(surface, (70, 76, 92), tri, 2)
        if hover is not None:
            m = next(m for m in self.moves if m.piece == hover)
            pt = (finished_point(m.player, hover) if m.to_progress == HOME
                  else progress_to_point(m.player, m.to_progress, hover))
            dx, dy = point_to_pixel(*pt)
            ghost = pygame.Surface((46, 46), pygame.SRCALPHA)
            pygame.draw.circle(ghost, (*COLORS[self.color], 90), (23, 23), 20)
            pygame.draw.circle(ghost, (*COLORS[self.color], 255), (23, 23), 20, 3)
            surface.blit(ghost, ghost.get_rect(center=(dx, dy)))

    def _draw_effects(self, surface):
        for e in self.effects:
            u = e["t"] / 0.5
            r = int(10 + 38 * u)
            s = pygame.Surface((r * 2 + 8, r * 2 + 8), pygame.SRCALPHA)
            pygame.draw.circle(s, (*e["color"], int(255 * (1 - u))), (r + 4, r + 4), r, 5)
            surface.blit(s, s.get_rect(center=(int(e["x"]), int(e["y"]))))

    def _draw_pause_button(self, surface):
        over = self._pause_hit(self.mouse) and not self.paused
        cx, cy = PAUSE_CENTER
        pygame.draw.circle(surface, (40, 44, 58), (cx, cy + 2), PAUSE_R)
        pygame.draw.circle(surface, (96, 104, 126) if over else TEXT_DARK, (cx, cy), PAUSE_R)
        for dx in (-4, 4):
            pygame.draw.rect(surface, (255, 255, 255), (cx + dx - 2, cy - 7, 4, 14),
                             border_radius=2)

    def draw(self, surface):
        surface.blit(self.board_surface, (0, 0))
        self._draw_yards(surface)
        if self.winner is None:
            c = self.color
            self.dice.draw(surface, yard_rect(c).center, c, t=self.anim_t,
                           highlight=self._human_can_roll() and not self.paused)
        self._draw_pieces(surface)
        self._draw_effects(surface)
        self._draw_pause_button(surface)
        if self.phase == "WIN":
            self.win_menu.draw(surface)
        elif self.paused:
            self.pause_menu.draw(surface)
