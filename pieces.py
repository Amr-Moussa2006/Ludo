"""
pieces.py  -  the Ludo pieces (pawns)
========================================
Each pawn is drawn in code (no image files) to match the reference picture:
round head + smooth tapered body + highlight + shadow.

Usage:
    pieces = create_all_pieces()        # dict: color -> 4 pieces
    piece.pos = (x, y)                  # where the pawn's "feet" are, in pixels
    piece.draw(screen)

There is no game system (movement/rules) in here; that lives in another file.
"""
import math
import pygame

PIECE_COLORS = {
    "green":  {"main": (47, 181, 110), "dark": (22, 118, 68),  "light": (130, 220, 170)},
    "yellow": {"main": (251, 191, 45), "dark": (160, 115, 15), "light": (255, 226, 130)},
    "blue":   {"main": (45, 165, 240), "dark": (20, 100, 175), "light": (140, 210, 250)},
    "red":    {"main": (232, 55, 71),  "dark": (150, 25, 42),  "light": (245, 135, 145)},
}

_cache = {}


def get_pawn_surface(color, height):
    """Return a transparent Surface of the pawn at the requested height (cached for speed)."""
    key = (color, height)
    if key in _cache:
        return _cache[key]

    pal = PIECE_COLORS[color]
    S = 4                                   # draw at a larger size, then shrink for smooth edges
    W, H = 100 * S, 150 * S

    def s(v):
        return int(v * S)

    surf = pygame.Surface((W, H), pygame.SRCALPHA)
    ow = max(1, s(2.2))                     # outline thickness

    # shadow under the base
    pygame.draw.ellipse(surf, (0, 0, 0, 42), (s(8), s(136), s(84), s(13)))

    # body (soft bell shape, like the reference picture)
    top, bottom, n = 48, 136, 32
    left, right = [], []
    for k in range(n + 1):
        t = k / n
        y = top + t * (bottom - top)
        # starts narrow under the head and widens gradually
        half = 7 + 38 * (t ** 1.7)
        left.append((s(50 - half), s(y)))
        right.append((s(50 + half), s(y)))

    # bottom arc of the base
    arc = []
    for k in range(0, 21):
        a = math.pi - k * math.pi / 20
        arc.append((s(50 + 45 * math.cos(a)), s(bottom + 6 * math.sin(a))))
    body = left + arc + right[::-1]
    pygame.draw.polygon(surf, pal["main"], body)
    pygame.draw.polygon(surf, pal["dark"], body, ow)

    # body highlight (left side)
    stripe = []
    for k in range(3, n - 2):
        t = k / n
        y = top + t * (bottom - top)
        half = 7 + 38 * (t ** 1.7)
        stripe.append((s(50 - half * 0.78), s(y)))
    inner = []
    for i, (x, y) in enumerate(stripe):
        t = i / max(1, len(stripe) - 1)
        inner.append((x + s(6.5 - 2.8 * t), y))
    if len(stripe) > 2:
        pygame.draw.polygon(surf, pal["light"], stripe + inner[::-1])

    # head (round)
    pygame.draw.circle(surf, pal["main"], (s(50), s(26)), s(23))
    pygame.draw.circle(surf, pal["dark"], (s(50), s(26)), s(23), ow)
    # head highlight
    pygame.draw.ellipse(surf, pal["light"], (s(36), s(13), s(16), s(12)))

    # light collar under the head (smooth transition)
    collar = pygame.Rect(s(30), s(44), s(40), s(14))
    pygame.draw.ellipse(surf, pal["main"], collar)
    pygame.draw.ellipse(surf, pal["dark"], collar, ow)

    w = max(1, int(height * 100 / 150))
    surf = pygame.transform.smoothscale(surf, (w, height))
    _cache[key] = surf
    return surf


class Piece:
    """A single pawn. pos = the point the pawn stands on (middle of its base), in pixels."""

    def __init__(self, color, number, height=48, pos=(0, 0)):
        self.color = color      # "green" / "yellow" / "blue" / "red"
        self.number = number    # 0..3
        self.height = height
        self.pos = pos

    @property
    def image(self):
        return get_pawn_surface(self.color, self.height)

    @property
    def rect(self):
        img = self.image
        x, y = self.pos
        return img.get_rect(topleft=(x - img.get_width() // 2,
                                     y - int(img.get_height() * 138 / 150)))

    def draw(self, surface):
        surface.blit(self.image, self.rect)

    def contains(self, point):
        """Is a point (the mouse, for example) inside the pawn?"""
        return self.rect.collidepoint(point)


def create_all_pieces(height=48):
    """16 pawns: 4 per color, not yet placed anywhere (that is begin.py's job)."""
    return {c: [Piece(c, i, height) for i in range(4)] for c in PIECE_COLORS}
