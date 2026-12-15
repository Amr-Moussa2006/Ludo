"""Game loop controller for Ludo.

Keeps track of whose turn it is, rolls the dice, asks the board for valid
moves, calls the AI for AI-controlled players, skips the turn when there are
no valid moves, handles the bonus roll on a 6 (and the optional "three 6s in a
row ends the turn" rule) and detects the winner.

There is no UI or rendering code here. A UI drives the controller like this:

    ctrl = GameController(GameConfig(num_players=4, num_ai=3))

    if ctrl.is_ai_turn:
        events = ctrl.ai_step()          # rolls, or plays the chosen move
    elif ctrl.phase is Phase.AWAIT_ROLL:
        events = ctrl.roll()             # human pressed "Roll"
    elif ctrl.phase is Phase.AWAIT_MOVE:
        events = ctrl.play_move(move)    # human picked one of ctrl.valid_moves

Every call returns a list of ``Event`` objects describing what happened, so a
UI can show messages or animate without inspecting the state itself.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Tuple

from .ai import choose_move
from .board import (
    BONUS_ROLL,
    MAX_CONSECUTIVE_SIXES,
    SEATS_FOR_PLAYER_COUNT,
    BoardState,
    Move,
)


class Phase(Enum):
    AWAIT_ROLL = "await_roll"    # current player must roll
    AWAIT_MOVE = "await_move"    # current player must pick one of valid_moves
    GAME_OVER = "game_over"


class EventKind(Enum):
    ROLL = "roll"
    MOVE = "move"
    NO_MOVES = "no_moves"            # turn skipped, nothing could move
    THREE_SIXES = "three_sixes"      # third 6 in a row, turn lost
    EXTRA_TURN = "extra_turn"        # bonus roll after a 6
    TURN_CHANGE = "turn_change"      # player is the new current player
    WIN = "win"


@dataclass(frozen=True)
class Event:
    kind: EventKind
    player: int
    roll: Optional[int] = None
    move: Optional[Move] = None
    captured: Tuple[Tuple[int, int], ...] = ()   # (player, piece) pairs sent to the yard


@dataclass(frozen=True)
class GameConfig:
    num_players: int = 4            # 2-4
    num_ai: int = 3                 # how many of them are AI (the last seats)
    ai_randomness: float = 0.0      # 0 = always best move, 1 = random (see ai.choose_move)
    three_sixes_rule: bool = True   # three 6s in a row ends the turn
    first_roll_six_chance: float = 0.5   # each player's very first roll: this chance of a 6,
                                         # otherwise a uniform 1-5. Use 1/6 for a fair die.
    seed: Optional[int] = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.first_roll_six_chance <= 1.0:
            raise ValueError("first_roll_six_chance must be between 0 and 1")
        if self.num_players not in SEATS_FOR_PLAYER_COUNT:
            raise ValueError("num_players must be 2, 3 or 4")
        if not 0 <= self.num_ai <= self.num_players:
            raise ValueError("num_ai must be between 0 and num_players")

    @property
    def seats(self) -> Tuple[int, ...]:
        return SEATS_FOR_PLAYER_COUNT[self.num_players]

    @property
    def ai_seats(self) -> Tuple[int, ...]:
        n_human = self.num_players - self.num_ai
        return self.seats[n_human:]

    @property
    def human_seats(self) -> Tuple[int, ...]:
        return self.seats[: self.num_players - self.num_ai]


class GameError(RuntimeError):
    """Raised when an action doesn't fit the current phase."""


class GameController:
    def __init__(self, config: Optional[GameConfig] = None, rng: Optional[random.Random] = None):
        self.config = config or GameConfig()
        self.rng = rng or random.Random(self.config.seed)
        self.state = BoardState(self.config.seats)
        self.reset()

    # ------------------------------------------------------------------
    # setup / queries
    # ------------------------------------------------------------------
    def reset(self) -> None:
        """Start a fresh game with the same settings (used by 'new game / reset board')."""
        self.state.reset()
        self.has_rolled: set = set()      # players who already made their first roll
        self.turn_index = 0
        self.consecutive_sixes = 0
        self.phase = Phase.AWAIT_ROLL
        self.last_roll: Optional[int] = None
        self.valid_moves: List[Move] = []
        self.winner: Optional[int] = None

    @property
    def current_player(self) -> int:
        return self.config.seats[self.turn_index]

    @property
    def is_ai_turn(self) -> bool:
        return self.phase is not Phase.GAME_OVER and self.current_player in self.config.ai_seats

    @property
    def is_human_turn(self) -> bool:
        return self.phase is not Phase.GAME_OVER and not self.is_ai_turn

    @property
    def game_over(self) -> bool:
        return self.phase is Phase.GAME_OVER

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def roll(self, value: Optional[int] = None) -> List[Event]:
        """Roll the dice for the current player.

        ``value`` forces the roll (handy for tests). If the roll leaves no valid
        move, the turn is skipped automatically.
        """
        if self.phase is not Phase.AWAIT_ROLL:
            raise GameError(f"cannot roll during phase {self.phase.name}")
        player = self.current_player
        roll = value if value is not None else self._random_roll(player)
        if not 1 <= roll <= 6:
            raise ValueError("roll must be 1..6")
        self.has_rolled.add(player)

        self.last_roll = roll
        events = [Event(EventKind.ROLL, player, roll=roll)]

        self.consecutive_sixes = self.consecutive_sixes + 1 if roll == BONUS_ROLL else 0
        if self.config.three_sixes_rule and self.consecutive_sixes >= MAX_CONSECUTIVE_SIXES:
            events.append(Event(EventKind.THREE_SIXES, player, roll=roll))
            events += self._end_turn()
            return events

        moves = self.state.get_valid_moves(player, roll)
        if not moves:
            events.append(Event(EventKind.NO_MOVES, player, roll=roll))
            events += self._end_turn()
            return events

        self.valid_moves = moves
        self.phase = Phase.AWAIT_MOVE
        return events

    def play_move(self, move: Move) -> List[Event]:
        """Apply one of ``self.valid_moves`` for the current player."""
        if self.phase is not Phase.AWAIT_MOVE:
            raise GameError(f"cannot move during phase {self.phase.name}")
        if move not in self.valid_moves:
            raise GameError("that move is not one of the valid moves")

        player = self.current_player
        captured = self.state.apply_move(move)
        events = [Event(EventKind.MOVE, player, roll=move.roll, move=move, captured=tuple(captured))]
        self.valid_moves = []

        if self.state.has_won(player):
            self.winner = player
            self.phase = Phase.GAME_OVER
            events.append(Event(EventKind.WIN, player))
        elif move.grants_extra_turn:
            events.append(Event(EventKind.EXTRA_TURN, player))
            self.phase = Phase.AWAIT_ROLL     # same player rolls again
        else:
            events += self._end_turn()
        return events

    def ai_step(self) -> List[Event]:
        """One AI action: roll if it must roll, otherwise pick and play a move."""
        if not self.is_ai_turn:
            raise GameError("it is not an AI player's turn")
        if self.phase is Phase.AWAIT_ROLL:
            return self.roll()
        move = choose_move(
            self.valid_moves,
            self.state,
            rng=self.rng,
            randomness=self.config.ai_randomness,
        )
        return self.play_move(move)

    def run_ai_turns(self) -> List[Event]:
        """Keep playing AI steps until it's a human's turn or the game ends."""
        events: List[Event] = []
        while self.is_ai_turn:
            events += self.ai_step()
        return events

    # ------------------------------------------------------------------
    def _random_roll(self, player: int) -> int:
        """Fair die, except a player's very first roll is a 6 with
        ``first_roll_six_chance`` (default 50%), else uniform over 1-5."""
        if player not in self.has_rolled:
            if self.rng.random() < self.config.first_roll_six_chance:
                return BONUS_ROLL
            return self.rng.randint(1, 5)
        return self.rng.randint(1, 6)

    def _end_turn(self) -> List[Event]:
        self.consecutive_sixes = 0
        self.valid_moves = []
        self.turn_index = (self.turn_index + 1) % len(self.config.seats)
        self.phase = Phase.AWAIT_ROLL
        return [Event(EventKind.TURN_CHANGE, self.current_player)]
