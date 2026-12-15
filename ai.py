"""AI move selection for Ludo.

Takes the list of valid moves (from ``BoardState.get_valid_moves``) and picks
one. Each move carries metadata (capture, safe square, home entry, leaving the
yard, distance gained) that is scored heuristically.

If a ``BoardState`` is also passed in, the AI additionally considers danger:
whether the destination tile can be hit by an opponent on their next roll, and
whether the move rescues a piece that is currently under threat.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from board_state import (
    BoardState,
    HOME,
    SAFE_TILES,
    TRACK_LENGTH,
    Move,
)


@dataclass(frozen=True)
class AIWeights:
    """Tunable heuristic weights. Higher score = better move."""

    reach_home: float = 100.0
    capture: float = 80.0
    capture_progress_bonus: float = 0.5   # per step of progress the captured piece loses
    leave_yard: float = 60.0
    enter_home_column: float = 40.0
    land_on_safe: float = 25.0
    leave_safe_penalty: float = 10.0      # leaving a safe tile without a good reason
    distance: float = 1.0                 # per step moved
    advanced_piece: float = 0.2           # prefer pushing pieces that are further along
    danger_penalty: float = 35.0          # per opponent that can hit the destination
    escape_bonus: float = 20.0            # moving a piece that is currently threatened


DEFAULT_WEIGHTS = AIWeights()


def threat_count(state: BoardState, player: int, tile: Optional[int]) -> int:
    """How many opponent pieces could land on ``tile`` with a single roll of 1-6.

    Safe tiles and off-track squares (home column) can't be attacked, so they
    return 0. This is an approximation: it ignores whether the opponent's piece
    is about to turn into its home column.
    """
    if tile is None or tile in SAFE_TILES:
        return 0
    count = 0
    for opp_tile in state.opponent_tiles(player):
        if 1 <= (tile - opp_tile) % TRACK_LENGTH <= 6:
            count += 1
    return count


def score_move(
    move: Move,
    state: Optional[BoardState] = None,
    weights: AIWeights = DEFAULT_WEIGHTS,
) -> float:
    """Heuristic score for a single move."""
    w = weights
    score = 0.0

    if move.reaches_home:
        score += w.reach_home

    if move.is_capture:
        score += w.capture * len(move.captures)
        if state is not None:
            # Capturing a piece that was far along hurts the opponent more.
            for cp, ci in move.captures:
                score += w.capture_progress_bonus * max(state.pieces[cp][ci], 0)

    if move.leaves_yard:
        score += w.leave_yard

    if move.enters_home_column:
        score += w.enter_home_column

    if move.lands_on_safe and not move.reaches_home:
        score += w.land_on_safe

    if move.from_safe and not move.lands_on_safe:
        score -= w.leave_safe_penalty

    score += w.distance * move.distance_gained
    score += w.advanced_piece * max(move.to_progress, 0)

    if state is not None:
        # Risk at the destination (a capture clears the tile, so it can't be hit by the victim).
        if not move.lands_on_safe:
            score -= w.danger_penalty * threat_count(state, move.player, move.to_tile)
        # Bonus for rescuing a piece that is currently in danger.
        if move.from_tile is not None and not move.from_safe:
            if threat_count(state, move.player, move.from_tile) > 0:
                score += w.escape_bonus

    return score


def rank_moves(
    moves: Sequence[Move],
    state: Optional[BoardState] = None,
    weights: AIWeights = DEFAULT_WEIGHTS,
) -> List[Tuple[float, Move]]:
    """All moves with their scores, best first."""
    scored = [(score_move(m, state, weights), m) for m in moves]
    scored.sort(key=lambda sm: sm[0], reverse=True)
    return scored


def choose_move(
    moves: Sequence[Move],
    state: Optional[BoardState] = None,
    weights: AIWeights = DEFAULT_WEIGHTS,
    rng: Optional[random.Random] = None,
    randomness: float = 0.0,
) -> Optional[Move]:
    """Pick the best move for an AI-controlled player.

    moves      -- list from ``BoardState.get_valid_moves``
    state      -- optional board state, enables danger-aware scoring
    weights    -- heuristic weights, tweak for different "personalities"
    rng        -- random source (pass a seeded Random for reproducible games)
    randomness -- 0.0 = always best move (hard); 1.0 = always random (easy).
                  Values in between pick randomly with that probability.

    Returns None when there are no valid moves (the game loop should skip the turn).
    """
    if not moves:
        return None
    rng = rng or random
    if randomness > 0 and rng.random() < randomness:
        return rng.choice(list(moves))

    ranked = rank_moves(moves, state, weights)
    best_score = ranked[0][0]
    # Break exact ties randomly so the AI isn't perfectly predictable.
    best = [m for s, m in ranked if s == best_score]
    return rng.choice(best)
