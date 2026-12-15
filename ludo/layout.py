"""Board geometry: maps game positions to cells on a 15x15 grid.

Pure data, no tkinter. Positions are returned in grid units where (col + 0.5,
row + 0.5) is the centre of a cell, so any renderer can multiply by its cell
size.

Seats go clockwise: 0 = red (top-left), 1 = green (top-right),
2 = yellow (bottom-right), 3 = blue (bottom-left).
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from .board import HOME, LAST_TRACK_PROGRESS, START_OFFSETS, TRACK_LENGTH, YARD

GRID = 15
Cell = Tuple[int, int]            # (col, row)


def _build_track() -> List[Cell]:
    t: List[Cell] = []
    t += [(c, 6) for c in range(1, 6)]          # 0-4    red start is tile 0
    t += [(6, r) for r in range(5, -1, -1)]     # 5-10
    t += [(7, 0), (8, 0)]                       # 11-12
    t += [(8, r) for r in range(1, 6)]          # 13-17  green start is tile 13
    t += [(c, 6) for c in range(9, 15)]         # 18-23
    t += [(14, 7), (14, 8)]                     # 24-25
    t += [(c, 8) for c in range(13, 8, -1)]     # 26-30  yellow start is tile 26
    t += [(8, r) for r in range(9, 15)]         # 31-36
    t += [(7, 14), (6, 14)]                     # 37-38
    t += [(6, r) for r in range(13, 8, -1)]     # 39-43  blue start is tile 39
    t += [(c, 8) for c in range(5, -1, -1)]     # 44-49
    t += [(0, 7), (0, 6)]                       # 50-51
    assert len(t) == TRACK_LENGTH
    return t


TRACK: List[Cell] = _build_track()

# Private home columns (progress 51..55), walking towards the centre.
HOME_COLUMN: Dict[int, List[Cell]] = {
    0: [(c, 7) for c in range(1, 6)],
    1: [(7, r) for r in range(1, 6)],
    2: [(c, 7) for c in range(13, 8, -1)],
    3: [(7, r) for r in range(13, 8, -1)],
}

# Top-left cell of each 6x6 yard block.
YARD_ORIGIN: Dict[int, Cell] = {0: (0, 0), 1: (9, 0), 2: (9, 9), 3: (0, 9)}

YARD_SLOTS: Dict[int, List[Tuple[float, float]]] = {
    seat: [(ox + 2, oy + 2), (ox + 4, oy + 2), (ox + 2, oy + 4), (ox + 4, oy + 4)]
    for seat, (ox, oy) in YARD_ORIGIN.items()
}

# The centre 3x3 is split into four triangles, one per colour.
CENTER_TRIANGLES: Dict[int, List[Tuple[float, float]]] = {
    0: [(6, 6), (6, 9), (7.5, 7.5)],
    1: [(6, 6), (9, 6), (7.5, 7.5)],
    2: [(9, 6), (9, 9), (7.5, 7.5)],
    3: [(6, 9), (9, 9), (7.5, 7.5)],
}


def _home_spot(player: int, piece: int) -> Tuple[float, float]:
    k = (piece - 1.5) * 0.2
    if player == 0:
        return (6.55, 7.5 + k)
    if player == 1:
        return (7.5 + k, 6.55)
    if player == 2:
        return (8.45, 7.5 + k)
    return (7.5 + k, 8.45)


def piece_position(player: int, piece: int, progress: int) -> Tuple[float, float]:
    """Grid position (float units) of a piece given its progress value."""
    if progress == YARD:
        return YARD_SLOTS[player][piece]
    if progress == HOME:
        return _home_spot(player, piece)
    if progress <= LAST_TRACK_PROGRESS:
        col, row = TRACK[(START_OFFSETS[player] + progress) % TRACK_LENGTH]
    else:
        col, row = HOME_COLUMN[player][progress - LAST_TRACK_PROGRESS - 1]
    return (col + 0.5, row + 0.5)
