"""Hand strength for hold'em, from PokerKit: a hand's rank, and its share of the pot.

Cards are written as PokerKit writes them, two characters each, as in `As7d`.
"""

import functools
import itertools

from pokerkit import Card, Deck, StandardHighHand, calculate_equities

HOLE_CARDS = 2
BOARD_CARDS = 5


def best(hole: str, board: str) -> tuple[str, str]:
    """The hand's rank, as "One pair", and its best five cards, as "7s7dKs2d3c"."""
    hand = StandardHighHand.from_game(hole, board)
    return hand.entry.label.value, "".join(repr(card) for card in hand.cards)


@functools.lru_cache(maxsize=4096)
def equities(holes: tuple[str, ...], board: str, samples: int) -> tuple[float, ...]:
    """Each hole's share of the pot once `board` is dealt out, by sampling the rest.

    Two or more holes play each other. A lone hole plays one random hand, which
    is all a player knows of a hand they cannot see. Every viewer of a showdown
    asks for the same numbers, so they are kept.
    """
    known = {card for text in (*holes, board) for card in Card.parse(text)}
    ranges = [[frozenset(Card.parse(hole))] for hole in holes]
    if len(holes) == 1:
        rest = [card for card in Deck.STANDARD if card not in known]
        ranges.append([frozenset(pair) for pair in itertools.combinations(rest, HOLE_CARDS)])
    shares = calculate_equities(
        ranges,
        list(Card.parse(board)),
        HOLE_CARDS,
        BOARD_CARDS,
        Deck.STANDARD,
        (StandardHighHand,),
        sample_count=samples,
    )
    return tuple(shares[: len(holes)])
