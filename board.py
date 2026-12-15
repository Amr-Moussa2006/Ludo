"""
board.py  -  board DRAWING and geometry (pygame). No game rules in here.

The rules live in board_state.py. This file only answers "where is it on screen?".

Layout (15 x 15 cells, clockwise):
    top-left = GREEN, top-right = YELLOW, bottom-right = BLUE, bottom-left = RED

Seat order matches board_state.COLORS = ("red", "green", "yellow", "blue"):
    seat 0 red    (starts bottom-left)    absolute tile 0
    seat 1 green  (starts top-left)       absolute tile 13
    seat 2 yellow (starts top-right)      absolute tile 26
    seat 3 blue   (starts bottom-right)   absolute tile 39
Pieces travel clockwise, so absolute tile numbers increase clockwise.

"Point" = a position in cell units (floats allowed). point_to_pixel() converts it
to screen pixels. Cell (c, r) has its centre at point (c + 0.5, r + 0.5).

Helpers for the future game UI:
    tile_to_point(tile)                      absolute track tile (0..51) -> point
    progress_to_point(seat, progress, i)     any piece progress (-1..56) -> point
"""
import math
import pygame

# --------------------------------------------------------------------------
# Size
# --------------------------------------------------------------------------
GRID = 15
CELL = 48
BOARD_SIZE = GRID * CELL            # 720

# --------------------------------------------------------------------------
# Colors
# --------------------------------------------------------------------------
COLORS = {
    "green":  (0, 166, 81),
    "yellow": (250, 190, 40),
    "blue":   (45, 140, 240),
    "red":    (232, 55, 71),
}
LIGHT = {
    "green":  (190, 232, 205),
    "yellow": (253, 234, 178),
    "blue":   (190, 220, 250),
    "red":    (248, 196, 201),
}
BOARD_BG = (255, 255, 255)
GRID_LINE = (176, 182, 196)
STAR_GREY = (170, 176, 190)
OUTLINE = (70, 76, 92)

SEAT_COLORS = ("red", "green", "yellow", "blue")       # same order as board_state.COLORS
SAFE_TILES = (0, 8, 13, 21, 26, 34, 39, 47)            # same as board_state.SAFE_TILES
SEAT_SPACING = 13
FINISHED = 56

# Seat -> number of clockwise quarter-turns from the top-left layout below.
# green (TL) = 0, yellow (TR) = 1, blue (BR) = 2, red (BL) = 3
SEAT_ROT = {0: 3, 1: 0, 2: 1, 3: 2}
COLOR_ROT = {c: SEAT_ROT[i] for i, c in enumerate(SEAT_COLORS)}


def rot_point(x, y, k):
    """Rotate a point k quarter-turns clockwise around the board centre."""
    for _ in range(k % 4):
        x, y = GRID - y, x
    return x, y


# --------------------------------------------------------------------------
# Track geometry. _TL_TRACK[0] is the green start cell; it runs clockwise.
# (The corners of each arm are diagonal steps, like a real Ludo board.)
# --------------------------------------------------------------------------
def _build_track():
    t = []
    t += [(c, 6) for c in range(1, 6)]
    t += [(6, r) for r in range(5, -1, -1)]
    t += [(7, 0), (8, 0)]
    t += [(8, r) for r in range(1, 6)]
    t += [(c, 6) for c in range(9, 15)]
    t += [(14, 7), (14, 8)]
    t += [(c, 8) for c in range(13, 8, -1)]
    t += [(8, r) for r in range(9, 15)]
    t += [(7, 14), (6, 14)]
    t += [(6, r) for r in range(13, 8, -1)]
    t += [(c, 8) for c in range(5, -1, -1)]
    t += [(0, 7), (0, 6)]
    assert len(t) == 52
    return t


_TL_TRACK = _build_track()
# Absolute tile 0 is RED's start (bottom-left) = index 39 of the list above.
TRACK_CELLS = [_TL_TRACK[(tile + 39) % 52] for tile in range(52)]

# Yard circle centres for the top-left yard (before rotation)
_TL_YARD_SLOTS = [(2, 2), (4, 2), (2, 4), (4, 4)]
YARD_SLOTS = {c: [rot_point(x, y, COLOR_ROT[c]) for x, y in _TL_YARD_SLOTS] for c in COLORS}


# --------------------------------------------------------------------------
# Conversions
# --------------------------------------------------------------------------
def point_to_pixel(x, y):
    return int(round(x * CELL)), int(round(y * CELL))


def pixel_to_cell(px, py):
    """Pixel -> (column, row) of the cell under it."""
    return int(px // CELL), int(py // CELL)


def cell_rect(c, r):
    return pygame.Rect(c * CELL, r * CELL, CELL, CELL)


def yard_rect(color):
    """Pixel rectangle of a colour's whole yard (6 x 6 cells)."""
    k = COLOR_ROT[color]
    (x0, y0), (x1, y1) = rot_point(0, 0, k), rot_point(6, 6, k)
    return pygame.Rect(round(min(x0, x1) * CELL), round(min(y0, y1) * CELL),
                       6 * CELL, 6 * CELL)


def tile_to_point(tile):
    c, r = TRACK_CELLS[tile % 52]
    return c + 0.5, r + 0.5


def home_column_point(seat, step):
    """step 1..5 = the five private home-column squares of a seat."""
    return rot_point(step + 0.5, 7.5, SEAT_ROT[seat])


def progress_to_point(seat, progress, piece_index=0):
    """Where a piece with this progress value stands (in points).

    -1 yard | 0..50 shared track | 51..55 home column | 56 finished
    """
    if progress < 0:
        return YARD_SLOTS[SEAT_COLORS[seat]][piece_index]
    if progress <= 50:
        return tile_to_point(seat * SEAT_SPACING + progress)
    if progress < FINISHED:
        return home_column_point(seat, progress - 50)
    # finished: sits in that colour's triangle in the centre, spread a little per piece
    return rot_point(6.55, 7.5 + (piece_index - 1.5) * 0.2, SEAT_ROT[seat])


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------
def _norm_rect(p0, p1):
    (x0, y0), (x1, y1) = p0, p1
    return pygame.Rect(round(min(x0, x1) * CELL), round(min(y0, y1) * CELL),
                       round(abs(x1 - x0) * CELL), round(abs(y1 - y0) * CELL))


def _star(surface, center, r_out, color):
    cx, cy = center
    r_in = r_out * 0.45
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        r = r_out if k % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pygame.draw.polygon(surface, color, pts)


def draw_board(surface):
    surface.fill(BOARD_BG)

    # yards
    for color in COLORS:
        k = COLOR_ROT[color]
        outer = _norm_rect(rot_point(0, 0, k), rot_point(6, 6, k))
        inner = _norm_rect(rot_point(1, 1, k), rot_point(5, 5, k))
        pygame.draw.rect(surface, COLORS[color], outer, border_radius=16)
        pygame.draw.rect(surface, (255, 255, 255), inner, border_radius=12)
        for slot in YARD_SLOTS[color]:
            cx, cy = point_to_pixel(*slot)
            pygame.draw.circle(surface, LIGHT[color], (cx, cy), int(CELL * 0.46))
            pygame.draw.circle(surface, COLORS[color], (cx, cy), int(CELL * 0.46), 3)

    # shared track
    start_tiles = {SEAT_SPACING * s: SEAT_COLORS[s] for s in range(4)}
    for tile, (c, r) in enumerate(TRACK_CELLS):
        rect = cell_rect(c, r)
        pygame.draw.rect(surface, COLORS[start_tiles[tile]] if tile in start_tiles else (255, 255, 255), rect)
        pygame.draw.rect(surface, GRID_LINE, rect, 1)
        if tile in SAFE_TILES:
            _star(surface, rect.center, CELL * 0.33,
                  (255, 255, 255) if tile in start_tiles else STAR_GREY)

    # home columns
    for seat, color in enumerate(SEAT_COLORS):
        for step in range(1, 6):
            x, y = home_column_point(seat, step)
            rect = pygame.Rect(round((x - .5) * CELL), round((y - .5) * CELL), CELL, CELL)
            pygame.draw.rect(surface, COLORS[color], rect)
            pygame.draw.rect(surface, GRID_LINE, rect, 1)

    # centre: four triangles meeting in the middle
    centre = (7.5 * CELL, 7.5 * CELL)
    for seat, color in enumerate(SEAT_COLORS):
        k = SEAT_ROT[seat]
        a, b = rot_point(6, 6, k), rot_point(6, 9, k)
        pts = [point_to_pixel(*a), point_to_pixel(*b), centre]
        pygame.draw.polygon(surface, COLORS[color], pts)
        pygame.draw.polygon(surface, (255, 255, 255), pts, 2)
