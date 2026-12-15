"""
dice.py  -  the rolling dice (pure drawing + a tiny animation state machine)

    dice = Dice()
    dice.roll()              # start rolling, the result is already decided
    landed = dice.update(dt) # True on the frame the dice stops
    dice.value               # None = not rolled yet, else 1..6
    dice.draw(surface, center, color)
"""
import math
import random
import pygame

from board import COLORS
from pieces import PIECE_COLORS

PIP = (60, 66, 82)
SIZE = 58

_PIPS = {
    1: [(.5, .5)],
    2: [(.27, .27), (.73, .73)],
    3: [(.27, .27), (.5, .5), (.73, .73)],
    4: [(.27, .27), (.73, .27), (.27, .73), (.73, .73)],
    5: [(.27, .27), (.73, .27), (.5, .5), (.27, .73), (.73, .73)],
    6: [(.27, .22), (.73, .22), (.27, .5), (.73, .5), (.27, .78), (.73, .78)],
}

_cache = {}


def _face(color, value):
    """Dice face (value 0 = a '?' face) for a colour, cached."""
    key = (color, value)
    if key in _cache:
        return _cache[key]
    S = 4
    big = SIZE * S
    surf = pygame.Surface((big, big), pygame.SRCALPHA)
    r = int(big * 0.2)
    lip = int(big * 0.06)
    # bottom edge gives it a little 3D thickness
    pygame.draw.rect(surf, (196, 202, 214), (0, lip, big, big - lip), border_radius=r)
    body = pygame.Rect(0, 0, big, big - lip)
    pygame.draw.rect(surf, (255, 255, 255), body, border_radius=r)
    pygame.draw.rect(surf, COLORS[color], body, width=int(big * 0.055), border_radius=r)
    if value:
        for px, py in _PIPS[value]:
            pygame.draw.circle(surf, PIP, (int(px * big), int(py * (big - lip))), int(big * 0.085))
    else:
        font = pygame.font.Font(None, int(big * 0.8))
        q = font.render("?", True, PIECE_COLORS[color]["dark"])
        surf.blit(q, q.get_rect(center=body.center))
    out = pygame.transform.smoothscale(surf, (SIZE, SIZE))
    _cache[key] = out
    return out


class Dice:
    ROLL_TIME = 0.85
    LAND_TIME = 0.25

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.reset()

    def reset(self):
        """Back to the '?' face (start of a new turn)."""
        self.value = None
        self.rolling = False
        self.t = 0.0
        self.final = 1
        self.shown = 1
        self.swap = 0.0
        self.land_t = self.LAND_TIME

    def roll(self):
        self.final = self.rng.randint(1, 6)
        self.value = None
        self.rolling = True
        self.t = 0.0
        self.swap = 0.0
        self.land_t = self.LAND_TIME

    def update(self, dt):
        """Advance the animation. Returns True on the frame the dice lands."""
        if not self.rolling:
            if self.value is not None and self.land_t < self.LAND_TIME:
                self.land_t += dt
            return False
        self.t += dt
        if self.t >= self.ROLL_TIME:
            self.rolling = False
            self.value = self.final
            self.shown = self.final
            self.land_t = 0.0
            return True
        self.swap -= dt
        if self.swap <= 0:
            u = self.t / self.ROLL_TIME
            self.swap = 0.045 + 0.13 * u * u            # faces change slower and slower
            new = self.rng.randint(1, 6)
            while new == self.shown:
                new = self.rng.randint(1, 6)
            self.shown = new
        return False

    def rect(self, center):
        r = pygame.Rect(0, 0, SIZE + 24, SIZE + 24)
        r.center = center
        return r

    def draw(self, surface, center, color, t=0.0, highlight=False):
        cx, cy = center
        angle, scale, dy = 0.0, 1.0, 0.0
        if self.rolling:
            u = self.t / self.ROLL_TIME
            angle = 720 * (1 - (1 - u) ** 3)            # spins, slowing to a stop (ends upright)
            dy = -abs(math.sin(u * math.pi * 3)) * 16 * (1 - u)
            scale = 1.0 + 0.10 * math.sin(u * math.pi)
            face = _face(color, self.shown)
        elif self.value is None:
            dy = math.sin(t * 3.2) * 3                  # idle bobbing
            face = _face(color, 0)
        else:
            pop = max(0.0, 1 - self.land_t / self.LAND_TIME)
            scale = 1.0 + 0.22 * pop
            face = _face(color, self.value)

        # soft shadow on the ground
        sh_w = int(SIZE * 0.95 * (1 + dy / 90))
        sh = pygame.Surface((sh_w, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 50), sh.get_rect())
        surface.blit(sh, sh.get_rect(center=(cx, cy + SIZE // 2 + 8)))

        if highlight:                                    # "roll me" pulse
            pulse = 0.5 + 0.5 * math.sin(t * 5)
            ring = pygame.Surface((SIZE + 40, SIZE + 40), pygame.SRCALPHA)
            pygame.draw.rect(ring, (*COLORS[color], int(70 + 130 * pulse)),
                             ring.get_rect().inflate(-6 - 6 * pulse, -6 - 6 * pulse),
                             width=4, border_radius=18)
            surface.blit(ring, ring.get_rect(center=(cx, cy)))

        img = pygame.transform.rotozoom(face, angle, scale) if (angle or scale != 1.0) else face
        surface.blit(img, img.get_rect(center=(cx, int(cy + dy))))
