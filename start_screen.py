"""
start_screen.py  -  start page (game title + START button) and the
"how many players?" step that follows.

handle_event returns None, or ("begin", number_of_human_players) when PLAY is pressed.
The remaining seats (out of 4) are played by the computer.
"""
import math
import pygame

from board import BOARD_SIZE, COLORS
from pieces import Piece

BG = (246, 248, 251)
SHADOW = (206, 212, 222)
TEXT_DARK = (60, 66, 82)
TEXT_MUTED = (130, 138, 155)
LINE = (176, 182, 196)

TURN_ORDER = ("red", "green", "yellow", "blue")      # seat order = turn order
# Which seats (0 red, 1 green, 2 yellow, 3 blue) are human for N human players.
# Everything else is played by the computer. 2 humans sit opposite each other.
HUMAN_SEATS = {1: (0,), 2: (0, 2), 3: (0, 1, 2), 4: (0, 1, 2, 3)}


class Button:
    def __init__(self, rect, text, font, color, hover):
        self.rect = pygame.Rect(rect)
        self.text, self.font = text, font
        self.color, self.hover = color, hover

    def draw(self, surface, mouse):
        over = self.rect.collidepoint(mouse)
        pygame.draw.rect(surface, SHADOW, self.rect.move(0, 6), border_radius=22)
        pygame.draw.rect(surface, self.hover if over else self.color,
                         self.rect.move(0, 2 if over else 0), border_radius=22)
        label = self.font.render(self.text, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=self.rect.move(0, 2 if over else 0).center))

    def clicked(self, event):
        return (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.rect.collidepoint(event.pos))


class StartScreen:
    def __init__(self):
        self.title_font = pygame.font.Font(None, 190)
        self.sub_font = pygame.font.Font(None, 34)
        self.head_font = pygame.font.Font(None, 48)
        self.btn_font = pygame.font.Font(None, 64)
        self.num_font = pygame.font.Font(None, 70)
        self.info_font = pygame.font.Font(None, 32)
        self.label_font = pygame.font.Font(None, 26)
        self.hint_font = pygame.font.Font(None, 26)
        w = BOARD_SIZE
        cx = w // 2

        self.stage = "title"            # "title" -> "select"
        self.num = 1                    # human players
        self.mouse = (-1, -1)

        self.start_btn = Button((cx - 130, 560, 260, 80), "START", self.btn_font,
                                COLORS["green"], (0, 190, 95))
        self.play_btn = Button((cx - 130, 606, 260, 70), "PLAY", self.btn_font,
                               COLORS["green"], (0, 190, 95))
        self.num_rects = [pygame.Rect(cx - 204 + i * 108, 346, 84, 84) for i in range(4)]
        self.back_rect = pygame.Rect(cx - 90, 688, 180, 26)

        self.pawns = [Piece(c, 0, 150) for c in ("green", "yellow", "blue", "red")]
        self.mini = [Piece(c, 0, 84) for c in TURN_ORDER]

    def on_enter(self, *args):
        """Called by main.py every time we come back to this screen."""
        self.stage = "title"
        self.mouse = (-1, -1)

    # ------------------------------------------------------------- events
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos

        if self.stage == "title":
            if self.start_btn.clicked(event):
                self.stage = "select"
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.stage = "select"
            return None

        # ---- stage "select"
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.num_rects):
                if r.collidepoint(event.pos):
                    self.num = i + 1
            if self.play_btn.clicked(event):
                return ("begin", self.num)
            if self.back_rect.collidepoint(event.pos):
                self.stage = "title"
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                self.num = event.key - pygame.K_0
            elif event.key in (pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4):
                self.num = event.key - pygame.K_KP1 + 1
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.num = max(1, self.num - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.num = min(4, self.num + 1)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return ("begin", self.num)
            elif event.key == pygame.K_ESCAPE:
                self.stage = "title"
        return None

    # -------------------------------------------------------------- drawing
    def _corner(self, surface, color, x, y, size=110):
        pygame.draw.rect(surface, COLORS[color], (x, y, size, size), border_radius=18)
        inner = pygame.Rect(x + 18, y + 18, size - 36, size - 36)
        pygame.draw.rect(surface, (255, 255, 255), inner, border_radius=10)
        for dx in (0.3, 0.7):
            for dy in (0.3, 0.7):
                pygame.draw.circle(surface, COLORS[color],
                                   (int(inner.x + dx * inner.w), int(inner.y + dy * inner.h)), 8)

    def _text(self, surface, font, text, color, center):
        img = font.render(text, True, color)
        surface.blit(img, img.get_rect(center=center))

    def draw(self, surface):
        w = BOARD_SIZE
        surface.fill(BG)
        m = 28
        self._corner(surface, "green", m, m)
        self._corner(surface, "yellow", w - m - 110, m)
        self._corner(surface, "red", m, w - m - 110)
        self._corner(surface, "blue", w - m - 110, w - m - 110)

        # title (each letter in its own color)
        letters = list(zip("LUDO", ("green", "yellow", "blue", "red")))
        surfs = [self.title_font.render(ch, True, COLORS[c]) for ch, c in letters]
        shadows = [self.title_font.render(ch, True, SHADOW) for ch, _ in letters]
        gap = 8
        total = sum(s.get_width() for s in surfs) + gap * 3
        x = (w - total) // 2
        for sh, sf in zip(shadows, surfs):
            surface.blit(sh, (x + 5, 150 + 6))
            surface.blit(sf, (x, 150))
            x += sf.get_width() + gap

        if self.stage == "title":
            self._draw_title_stage(surface)
        else:
            self._draw_select_stage(surface)

    def _draw_title_stage(self, surface):
        w = BOARD_SIZE
        self._text(surface, self.sub_font, "THE CLASSIC BOARD GAME", TEXT_DARK, (w // 2, 300))

        # the four pawns with a light bobbing animation
        t = pygame.time.get_ticks() / 1000
        spacing = 120
        x0 = w // 2 - spacing * 1.5
        for i, p in enumerate(self.pawns):
            bob = math.sin(t * 2.5 + i * 0.9) * 6
            p.pos = (int(x0 + i * spacing), int(485 + bob))
            p.draw(surface)

        self.start_btn.draw(surface, self.mouse)
        self._text(surface, self.hint_font, "or press ENTER", TEXT_MUTED, (w // 2, 668))

    def _draw_select_stage(self, surface):
        w = BOARD_SIZE
        t = pygame.time.get_ticks() / 1000
        self._text(surface, self.head_font, "HOW MANY PLAYERS?", TEXT_DARK, (w // 2, 312))

        # 1 2 3 4 buttons
        for i, r in enumerate(self.num_rects):
            n = i + 1
            sel, over = n == self.num, r.collidepoint(self.mouse)
            pygame.draw.rect(surface, SHADOW, r.move(0, 6), border_radius=22)
            body = r.move(0, 2 if over else 0)
            if sel:
                pygame.draw.rect(surface, COLORS["green"], body, border_radius=22)
                col = (255, 255, 255)
            else:
                pygame.draw.rect(surface, (230, 244, 236) if over else (255, 255, 255),
                                 body, border_radius=22)
                pygame.draw.rect(surface, LINE, body, width=3, border_radius=22)
                col = TEXT_DARK
            self._text(surface, self.num_font, str(n), col, body.center)

        n = self.num
        info = (f"{n} PLAYER{'S' if n > 1 else ''} + {4 - n} COMPUTER" if n < 4
                else "4 PLAYERS  (NO COMPUTER)")
        self._text(surface, self.info_font, info, TEXT_DARK, (w // 2, 458))

        # line-up preview: who plays which colour (left to right = turn order)
        spacing = 120
        x0 = w // 2 - spacing * 1.5
        human_no = 0
        humans = HUMAN_SEATS[n]
        for seat, p in enumerate(self.mini):
            human = seat in humans
            bob = math.sin(t * 2.5 + seat * 0.9) * 4 if human else 0
            p.pos = (int(x0 + seat * spacing), int(560 + bob))
            img = p.image
            if not human:
                img = img.copy()
                img.set_alpha(115)
            surface.blit(img, p.rect)
            if human:
                human_no += 1
                label, col = f"PLAYER {human_no}", TEXT_DARK
            else:
                label, col = "CPU", TEXT_MUTED
            self._text(surface, self.label_font, label, col, (p.pos[0], 584))

        self.play_btn.draw(surface, self.mouse)
        back_col = TEXT_DARK if self.back_rect.collidepoint(self.mouse) else TEXT_MUTED
        self._text(surface, self.hint_font, "< BACK  (ESC)", back_col, self.back_rect.center)
