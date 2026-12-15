"""
menu.py  -  a dimmed overlay with a title and a vertical stack of buttons.
Used for the PAUSE menu and the GAME OVER menu.

handle_event(event) returns the action string of the chosen button (or None).
Mouse, UP/DOWN + ENTER/SPACE, and an optional ESC action are supported.
"""
import pygame

from board import BOARD_SIZE
from start_screen import Button, SHADOW, TEXT_DARK

BTN_W, BTN_H, GAP = 290, 64, 16
PANEL_W = 400


def _fit_font(text, max_w, start=76):
    size = start
    while size > 20:
        font = pygame.font.Font(None, size)
        if font.size(text)[0] <= max_w:
            return font
        size -= 4
    return pygame.font.Font(None, 20)


class Menu:
    def __init__(self, title, items, esc_action=None, title_color=TEXT_DARK, subtitle=None):
        """items = [(label, action, color, hover_color), ...]"""
        self.title, self.title_color, self.subtitle = title, title_color, subtitle
        self.esc_action = esc_action
        self.actions = [it[1] for it in items]
        self.btn_font = pygame.font.Font(None, 50)
        self.sub_font = pygame.font.Font(None, 34)
        self.focus = 0
        self.mouse = (-1, -1)

        head = 130
        h = head + len(items) * BTN_H + (len(items) - 1) * GAP + 40
        self.panel = pygame.Rect(0, 0, PANEL_W, h)
        self.panel.center = (BOARD_SIZE // 2, BOARD_SIZE // 2)
        self.buttons = []
        y = self.panel.y + head
        for label, _action, color, hover in items:
            self.buttons.append(Button((self.panel.centerx - BTN_W // 2, y, BTN_W, BTN_H),
                                       label, self.btn_font, color, hover))
            y += BTN_H + GAP

    def set_title(self, title, color=TEXT_DARK, subtitle=None):
        self.title, self.title_color, self.subtitle = title, color, subtitle

    def open(self):
        self.focus = 0

    # ------------------------------------------------------------- events
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos
            for i, b in enumerate(self.buttons):
                if b.rect.collidepoint(event.pos):
                    self.focus = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for b, action in zip(self.buttons, self.actions):
                if b.clicked(event):
                    return action
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.focus = (self.focus - 1) % len(self.buttons)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.focus = (self.focus + 1) % len(self.buttons)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.actions[self.focus]
            elif event.key == pygame.K_ESCAPE:
                return self.esc_action
        return None

    # -------------------------------------------------------------- drawing
    def draw(self, surface):
        dim = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
        dim.fill((24, 28, 42, 160))
        surface.blit(dim, (0, 0))

        pygame.draw.rect(surface, SHADOW, self.panel.move(0, 8), border_radius=30)
        pygame.draw.rect(surface, (255, 255, 255), self.panel, border_radius=30)

        font = _fit_font(self.title, PANEL_W - 50)
        t = font.render(self.title, True, self.title_color)
        ty = self.panel.y + (52 if self.subtitle else 62)
        surface.blit(t, t.get_rect(center=(self.panel.centerx, ty)))
        if self.subtitle:
            s = self.sub_font.render(self.subtitle, True, (130, 138, 155))
            surface.blit(s, s.get_rect(center=(self.panel.centerx, self.panel.y + 96)))

        for i, b in enumerate(self.buttons):
            b.draw(surface, b.rect.center if i == self.focus else (-1, -1))
