"""Plays bots against each other through the site.

By default the accounts named `tight` and `pot_odds` play heads up, each deal
twice with the seats swapped, so both strategies hold both hands and the cards'
luck cancels: each hand opens a room, and both players leave it after, cashing
out. With --room-hands, every account in the file instead sits at one room and
plays hand after hand, the stacks carried over, until the count is reached or
one player is left. One request is in flight at a time.

  DOGGYBANK_ACCOUNTS=accounts.json python -m doggybank_players.match \\
    --site https://doggybank.example --deals 150

`accounts.json` maps each account's name to {"key": <API key>, "strategy": <name>},
where the strategy is one of `strategies.STRATEGIES`.
"""

import argparse
import dataclasses
import json
import math
import os
import pathlib
import random
import statistics
from collections.abc import Sequence

from doggybank_players import client, strategies
from doggybank_server import contract, moves

BIG_BLIND = 2
STACK = 200


@dataclasses.dataclass(frozen=True)
class Seat:
    """A strategy and the account that plays it."""

    name: str
    strategy: strategies.Strategy
    player: client.Player


def table(seed: int | None, seats: int) -> dict[str, contract.JsonValue]:
    """A table of `seats` at 1/2 blinds with 200-chip stacks, its first hand dealt from `seed`."""
    human: dict[str, contract.JsonValue] = {"controller": "human", "config": {}, "autoplay": False}
    return {
        "game": "doggybank",
        "parameters": {
            "blinds": f"{BIG_BLIND // 2} {BIG_BLIND}",
            "num_players": seats,
            "stack_sizes": " ".join([str(STACK)] * seats),
        },
        "chance_policy": "auto",
        "seed": seed,
        "seats": [human] * seats,
    }


def play_hand(host: Seat, guest: Seat, seed: int, log: pathlib.Path) -> list[float]:
    """Plays one hand at a room of its own, `host` at seat 0, and returns each seat's chips won."""
    created = host.player.create(table(seed, 2))
    code = created.session.code
    guest.player.join(code)

    returns = play_out((host, guest), created.session.id, seed, log)
    # A player who busted has no seat left to leave.
    for seat in (host, guest):
        if seat.player.room(code).stack is not None:
            seat.player.leave(code)
    return returns


def play_room(players: Sequence[Seat], hands: int, log: pathlib.Path) -> None:
    """Plays up to `hands` hands at one room with every player, then they all leave it."""
    founder, *guests = players
    dealt = founder.player.create(table(None, len(players)))
    code = dealt.session.code
    for guest in guests:
        guest.player.join(code)

    views = [(seat, seat.player.room(code)) for seat in players]
    for played in range(1, hands + 1):
        dealt_in = sorted((view.seat, seat) for seat, view in views if view.seat is not None)
        play_out([seat for _, seat in dealt_in], dealt.session.id, played, log)

        # A player who busted has no stack, so may neither deal nor leave.
        views = [(seat, seat.player.room(code)) for seat in players]
        sitting = [seat for seat, view in views if view.stack is not None]
        print(f"hand {played}: stacks {list(views[0][1].stacks)}")
        if len(sitting) < 2 or played == hands:
            break
        dealt = sitting[0].player.deal(code, dealt.session.id)
        views = [(seat, seat.player.room(code)) for seat in players]

    for seat, view in views:
        if view.stack is not None:
            seat.player.leave(code)


def play_out(seats: Sequence[Seat], hand: str, seed: int, log: pathlib.Path) -> list[float]:
    """Plays `hand` to its end with `seats` in seat order, and returns each seat's chips won."""
    while True:
        for index, actor in enumerate(seats):
            turn = actor.player.turn(hand, index)
            if turn.finished:
                returns = actor.player.frame(hand).returns
                assert returns is not None
                return list(returns)
            if turn.to_move:
                decision = strategies.decide(actor.strategy, turn)
                record(log, seed, actor.name, turn, decision)
                actor.player.move(hand, index, decision.move)
                break
        else:
            raise RuntimeError(f"Hand {hand} waits on no seat.")


def record(
    log: pathlib.Path,
    seed: int,
    name: str,
    turn: moves.Turn,
    decision: strategies.Decision,
) -> None:
    """Appends one decision to the log as a JSON line."""
    line = {
        "seed": seed,
        "seat": turn.seat,
        "player": name,
        "street": turn.street,
        "hole": list(turn.hole),
        "board": list(turn.board),
        "pot": turn.pot,
        "to_call": turn.to_call,
        "equity": round(decision.equity, 3),
        "action": decision.move.kind,
        "amount": decision.move.amount,
    }
    with log.open("a") as out:
        out.write(json.dumps(line) + "\n")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parses the command line."""
    parser = argparse.ArgumentParser(prog="python -m doggybank_players.match")
    parser.add_argument("--site", required=True)
    parser.add_argument("--deals", type=int, default=150)
    parser.add_argument("--log", type=pathlib.Path, default=pathlib.Path("match.jsonl"))
    parser.add_argument("--seed", type=int, default=0, help="Seeds the deals, so a run repeats.")
    parser.add_argument("--room-hands", type=int, help="Plays this many hands at one room instead.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Plays the match and prints each strategy's big blinds per hand."""
    args = parse_args(argv)
    accounts = json.loads(pathlib.Path(os.environ["DOGGYBANK_ACCOUNTS"]).read_text())
    players = {
        name: Seat(
            name,
            strategies.STRATEGIES[account["strategy"]],
            client.Player(args.site, account["key"]),
        )
        for name, account in accounts.items()
    }
    if args.room_hands is not None:
        play_room(list(players.values()), args.room_hands, args.log)
        return

    tight, odds = players["tight"], players["pot_odds"]
    deals = random.Random(args.seed)
    per_deal: list[float] = []
    for deal in range(args.deals):
        seed = deals.randrange(2**31)
        first = play_hand(tight, odds, seed, args.log)
        second = play_hand(odds, tight, seed, args.log)

        tight_won = (first[0] + second[1]) / 2 / BIG_BLIND
        per_deal.append(tight_won)
        mean = statistics.fmean(per_deal)
        spread = statistics.stdev(per_deal) / math.sqrt(len(per_deal)) if len(per_deal) > 1 else 0.0
        running = f"{mean:+.2f} ± {spread:.2f} bb/hand"
        print(f"deal {deal + 1}: tight {tight_won:+.1f} bb, running {running}")

    mean = statistics.fmean(per_deal)
    spread = statistics.stdev(per_deal) / math.sqrt(len(per_deal))
    print(
        f"final over {len(per_deal)} deals: tight {mean:+.2f} ± {spread:.2f} bb/hand,"
        f" pot_odds {-mean:+.2f} ± {spread:.2f} bb/hand"
    )


if __name__ == "__main__":
    main()
