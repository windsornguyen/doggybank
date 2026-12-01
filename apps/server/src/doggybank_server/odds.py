"""Win odds on each street, from only what one viewer's frame shows.

Mid-hand a player sees their own hand, so they get its odds against one random
hand, and a spectator sees no hand, so they get none. A showdown shows every
contending hand to every viewer, so then everyone gets those hands' odds
against each other on every street. Reading the frame, never the full state,
is what keeps the odds from telling anyone a card they cannot see.
"""

import pydantic.dataclasses

from doggybank_engine import hands as hands_lib
from doggybank_server import contract
from doggybank_server import frame as frame_lib

# The board's size on each street: preflop, flop, turn and river.
STREET_BOARD_CARDS = (0, 3, 4, 5)
CARD_CHARACTERS = 2
HOLE_CHARACTERS = 4
SAMPLES = 1000


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class StreetOdds:
    """The odds once a street's board was dealt.

    Attributes:
      board: The board on that street, written like `7h4d8s`.
      equities: Each seat's share of the pot, in seat order; null for a seat
        whose hand the viewer cannot see.
    """

    board: str
    equities: list[float | None]


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class Odds:
    """Every street dealt so far, for the hands the viewer can see; none when it sees none.

    Attributes:
      streets: One entry per street dealt, preflop first.
    """

    streets: list[StreetOdds]


def of(frame: frame_lib.Frame) -> Odds:
    """The odds of each street dealt so far, for the hands `frame` shows."""
    view = None if frame.presentation is None else frame.presentation.view
    struct = view.get("struct") if isinstance(view, dict) else None
    if not isinstance(struct, dict):
        return Odds([])
    held, board = struct.get("player_hands"), struct.get("board_cards")
    if not isinstance(held, list) or not isinstance(board, str):
        return Odds([])
    hands = [hand if isinstance(hand, str) else "" for hand in held]
    seen = [seat for seat, hand in enumerate(hands) if len(hand) == HOLE_CHARACTERS]
    if not seen:
        return Odds([])

    streets = []
    for cards in STREET_BOARD_CARDS:
        if cards * CARD_CHARACTERS > len(board):
            break
        dealt = board[: cards * CARD_CHARACTERS]
        held = tuple(hands[seat] for seat in seen)
        shares = dict(zip(seen, hands_lib.equities(held, dealt, SAMPLES), strict=True))
        streets.append(StreetOdds(dealt, [shares.get(seat) for seat in range(len(hands))]))
    return Odds(streets)
