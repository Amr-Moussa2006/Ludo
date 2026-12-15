"""Board state and move generation for Ludo.

No UI or rendering code lives here. Everything is plain data + rules.

Coordinate system
-----------------
Each piece stores a single integer called its *progress*:

    YARD (-1)        -> still in the yard, not on the board
    0 .. 50          -> on the shared 52-tile outer track (0 = the player's start tile)
    51 .. 55         -> in the player's private home column
    HOME (56)        -> finished

A piece must reach HOME with an exact roll (overshooting is not allowed).

The outer track has 52 tiles. Each player's start tile is offset around the
track by 13 tiles per seat, so the absolute tile of a piece is
``(START_OFFSETS[player] + progress) % 52`` while progress <= 50.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
TRACK_LENGTH = 52
PIECES_PER_PLAYER = 4

YARD = -1
LAST_TRACK_PROGRESS = 50      # last progress value that is on the shared track
HOME_COLUMN_START = 51        # first private home-column square
HOME = 56                     # finished (exact roll required)
ENTRY_ROLL = 6                # roll needed to leave the yard
BONUS_ROLL = 6                # roll that grants an extra turn
MAX_CONSECUTIVE_SIXES = 3     # optional rule, used by the game loop

COLORS = ("red", "green", "yellow", "blue")
START_OFFSETS: Dict[int, int] = {0: 0, 1: 13, 2: 26, 3: 39}

# Start tiles plus the "star" tiles 8 steps after each start.
SAFE_TILES = frozenset({0, 8, 13, 21, 26, 34, 39, 47})

# Which seats are used for a given number of players (2 players sit opposite).
SEATS_FOR_PLAYER_COUNT: Dict[int, Tuple[int, ...]] = {
    2: (0, 2),
    3: (0, 1, 2),
    4: (0, 1, 2, 3),
}


# --------------------------------------------------------------------------
# Move
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Move:
    """One legal move, with the metadata the AI uses to score it."""

    player: int
    piece: int                      # index 0..3 of the piece being moved
    roll: int
    from_progress: int
    to_progress: int

    # --- metadata ---
    captures: Tuple[Tuple[int, int], ...] = ()   # (player, piece) pairs sent back to yard
    lands_on_safe: bool = False     # destination is a safe tile (or home column / home)
    from_safe: bool = False         # piece currently sits on a safe tile
    enters_home_column: bool = False  # moves from the track into the home column
    reaches_home: bool = False      # finishes the piece
    leaves_yard: bool = False
    distance_gained: int = 0        # steps actually travelled (0 when leaving the yard)
    to_tile: Optional[int] = None   # absolute track tile of the destination (None if off-track)
    from_tile: Optional[int] = None

    @property
    def is_capture(self) -> bool:
        return bool(self.captures)

    @property
    def grants_extra_turn(self) -> bool:
        """True if this roll earns a bonus roll (6, or a capture/finish if you add those rules)."""
        return self.roll == BONUS_ROLL


# --------------------------------------------------------------------------
# Board state
# --------------------------------------------------------------------------
class BoardState:
    """Tracks where every piece is and generates legal moves."""

    def __init__(self, players: Sequence[int] = (0, 1, 2, 3)):
        players = tuple(players)
        if not 2 <= len(players) <= 4:
            raise ValueError("Ludo needs 2-4 players")
        if len(set(players)) != len(players) or any(p not in START_OFFSETS for p in players):
            raise ValueError("players must be distinct seats in 0..3")
        self.players: Tuple[int, ...] = players
        self.pieces: Dict[int, List[int]] = {}
        self.reset()

    # ---- construction helpers ----
    @classmethod
    def for_player_count(cls, n: int) -> "BoardState":
        if n not in SEATS_FOR_PLAYER_COUNT:
            raise ValueError("player count must be 2, 3 or 4")
        return cls(SEATS_FOR_PLAYER_COUNT[n])

    def reset(self) -> None:
        """Put every piece back in its yard (used for 'new game / reset board')."""
        self.pieces = {p: [YARD] * PIECES_PER_PLAYER for p in self.players}

    def copy(self) -> "BoardState":
        clone = BoardState.__new__(BoardState)
        clone.players = self.players
        clone.pieces = {p: list(v) for p, v in self.pieces.items()}
        return clone

    # ---- position helpers ----
    @staticmethod
    def abs_tile(player: int, progress: int) -> Optional[int]:
        """Absolute track tile (0..51) for a progress value, or None if off the shared track."""
        if progress < 0 or progress > LAST_TRACK_PROGRESS:
            return None
        return (START_OFFSETS[player] + progress) % TRACK_LENGTH

    def tile_of(self, player: int, piece: int) -> Optional[int]:
        return self.abs_tile(player, self.pieces[player][piece])

    def pieces_on_tile(self, tile: int, exclude_player: Optional[int] = None) -> List[Tuple[int, int]]:
        """All (player, piece) pairs standing on an absolute track tile."""
        found = []
        for p in self.players:
            if p == exclude_player:
                continue
            for i, prog in enumerate(self.pieces[p]):
                if self.abs_tile(p, prog) == tile:
                    found.append((p, i))
        return found

    def opponent_tiles(self, player: int) -> List[int]:
        """Absolute track tiles occupied by opponents (with repeats for stacks)."""
        tiles = []
        for p in self.players:
            if p == player:
                continue
            for prog in self.pieces[p]:
                t = self.abs_tile(p, prog)
                if t is not None:
                    tiles.append(t)
        return tiles

    # ---- win / progress ----
    def pieces_home(self, player: int) -> int:
        return sum(1 for prog in self.pieces[player] if prog == HOME)

    def has_won(self, player: int) -> bool:
        return self.pieces_home(player) == PIECES_PER_PLAYER

    def winner(self) -> Optional[int]:
        for p in self.players:
            if self.has_won(p):
                return p
        return None

    # ---- move generation ----
    def get_valid_moves(self, player: int, roll: int) -> List[Move]:
        """Return every legal move for ``player`` with dice value ``roll``.

        An empty list means the player has no valid move and must skip.
        """
        if player not in self.pieces:
            raise ValueError(f"player {player} is not in this game")
        if not 1 <= roll <= 6:
            raise ValueError("roll must be 1..6")

        moves: List[Move] = []
        for idx, prog in enumerate(self.pieces[player]):
            if prog == HOME:
                continue

            if prog == YARD:
                if roll != ENTRY_ROLL:
                    continue
                to = 0
                leaves_yard = True
            else:
                to = prog + roll
                if to > HOME:           # exact roll needed to finish
                    continue
                leaves_yard = False

            from_tile = self.abs_tile(player, prog)
            to_tile = self.abs_tile(player, to)
            on_track = to_tile is not None

            captures: Tuple[Tuple[int, int], ...] = ()
            if on_track and to_tile not in SAFE_TILES:
                captures = tuple(self.pieces_on_tile(to_tile, exclude_player=player))

            moves.append(Move(
                player=player,
                piece=idx,
                roll=roll,
                from_progress=prog,
                to_progress=to,
                captures=captures,
                # home column and home can never be attacked, so count them as safe
                lands_on_safe=(not on_track) or (to_tile in SAFE_TILES),
                from_safe=(from_tile is not None and from_tile in SAFE_TILES),
                enters_home_column=(prog <= LAST_TRACK_PROGRESS and prog != YARD
                                    and to >= HOME_COLUMN_START),
                reaches_home=(to == HOME),
                leaves_yard=leaves_yard,
                distance_gained=0 if leaves_yard else roll,
                to_tile=to_tile,
                from_tile=from_tile,
            ))
        return moves

    # ---- applying a move ----
    def apply_move(self, move: Move) -> List[Tuple[int, int]]:
        """Apply a move produced by ``get_valid_moves``.

        Captured pieces go back to the yard. Returns the list of captured
        (player, piece) pairs.
        """
        current = self.pieces[move.player][move.piece]
        if current != move.from_progress:
            raise ValueError("stale move: piece is no longer at move.from_progress")
        self.pieces[move.player][move.piece] = move.to_progress
        for cp, ci in move.captures:
            self.pieces[cp][ci] = YARD
        return list(move.captures)

    # ---- debugging ----
    def __repr__(self) -> str:
        parts = []
        for p in self.players:
            parts.append(f"{COLORS[p]}={self.pieces[p]}")
        return "BoardState(" + ", ".join(parts) + ")"
