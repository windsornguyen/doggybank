"""Dogfood in Postgres: who allows it at each room, and the rooms played for dogfood chips.

A dogfood room replays a room for chips that no account holds. Its stacks
start at the original room's buy-in, a hand's end moves them between its
seats as at any room (`db.Database.settle`), and leaving pays nothing out. No
transfer ever names a dogfood room, so the ledger cannot tell one was played.
"""

from collections.abc import Sequence

import pydantic.dataclasses

from doggybank_server import accounts, contract, db, errors, rooms

# The rooms the dogfood panel lists, the latest played first. Older rooms keep
# their consent; only the list is cut.
ORIGINS_SHOWN = 20


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class DogfoodOrigin:
    """A room played for chips that the player may allow dogfooding at.

    Attributes:
      code: The room's code.
      opponents: The names of everyone else who played or sits there, the
        first to arrive first; null for an account without a name.
      allowed: Whether the player allows dogfooding there.
    """

    code: str
    opponents: tuple[str | None, ...]
    allowed: bool


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class DogfoodPanel:
    """Everything about dogfood for the signed-in player.

    Attributes:
      winnings: Their net dogfood chips over every finished dogfood hand.
      tables: The dogfood tables they sit at, the earliest first.
      origins: The rooms played for chips where they played a hand, the latest
        played first, at most `ORIGINS_SHOWN`.
    """

    winnings: int
    tables: tuple[accounts.TableSeat, ...]
    origins: tuple[DogfoodOrigin, ...]


class Dogfood:
    """The dogfood consents and rooms in the database the sessions are kept in."""

    def __init__(self, database: db.Database) -> None:
        self.database = database

    def allow(self, code: str, player: str, *, allowed: bool) -> None:
        """Records whether `player` lets others at room `code` seat them in its dogfood rooms.

        Withdrawing is always accepted. Allowing needs a hand played there, so
        a stranger cannot sign up to be summoned by people they never met.

        Raises:
          ForbiddenError: If `player` allows it without a hand played at the room.
          BadRequestError: If room `code` is itself a dogfood room.
        """
        with self.database.lock, self.database.connection.transaction():
            connection = self.database.connection
            if not allowed:
                connection.execute(
                    "delete from poker.dogfood_consent where code = %s and player = %s",
                    (code, player),
                )
                return

            if self._is_dogfood(code):
                raise errors.BadRequestError(
                    "Allow dogfooding at the room it replays, not at a dogfood room."
                )
            if not self._played(code, player):
                raise errors.ForbiddenError(
                    "Play a hand at this room before you allow dogfooding there."
                )
            connection.execute(
                "insert into poker.dogfood_consent (code, player) values (%s, %s)"
                " on conflict do nothing",
                (code, player),
            )

    def allows(self, code: str, player: str) -> bool:
        """Whether `player` allows dogfooding at room `code`."""
        with self.database.lock:
            row = self.database.connection.execute(
                "select 1 from poker.dogfood_consent where code = %s and player = %s",
                (code, player),
            ).fetchone()
        return row is not None

    def consenting(self, code: str) -> tuple[str, ...]:
        """The players who allow dogfooding at room `code`, the earliest to allow it first."""
        with self.database.lock:
            rows = self.database.connection.execute(
                "select player from poker.dogfood_consent where code = %s"
                " order by granted_at, player",
                (code,),
            ).fetchall()
        return tuple(player for (player,) in rows)

    def open(self, code: str, *, origin: str, stack: int, players: Sequence[str]) -> None:
        """Records dogfood room `code` replaying `origin`, each of `players` seated with `stack`.

        No account is opened and no chips move: the stacks are dogfood chips.
        """
        with self.database.lock, self.database.connection.transaction():
            connection = self.database.connection
            connection.execute(
                "insert into poker.room (code, buy_in) values (%s, %s)", (code, stack)
            )
            connection.execute(
                "insert into poker.dogfood_room (code, origin) values (%s, %s)", (code, origin)
            )
            connection.cursor().executemany(
                "insert into poker.room_seat (code, player, stack, joined_at)"
                " values (%s, %s, %s, now() + %s * interval '1 microsecond')",
                [(code, player, stack, index) for index, player in enumerate(players)],
            )

    def drop_withdrawn(self, code: str) -> None:
        """Frees every seat at dogfood room `code` whose player no longer allows dogfooding."""
        with self.database.lock, self.database.connection.transaction():
            self.database.connection.execute(
                "delete from poker.room_seat s using poker.dogfood_room d"
                " where d.code = %s and s.code = d.code and not exists ("
                "  select 1 from poker.dogfood_consent c"
                "  where c.code = d.origin and c.player = s.player)",
                (code,),
            )

    def winnings(self, player: str) -> int:
        """The dogfood chips `player` won over every finished dogfood hand, net of losses."""
        with self.database.lock:
            row = self.database.connection.execute(
                "select coalesce(sum(round(x.returns[s.seat + 1]))::bigint, 0)"
                " from poker.seat s"
                " join poker.session x on x.id = s.session_id"
                " join poker.dogfood_room d on d.code = x.code"
                " where s.player = %s and x.returns is not null",
                (player,),
            ).fetchone()
        assert row is not None, "an aggregate without group by returns one row"
        return int(row[0])

    def origins(self, player: str) -> tuple[DogfoodOrigin, ...]:
        """The rooms for chips where `player` played a hand, the latest played first."""
        with self.database.lock:
            connection = self.database.connection
            rows = connection.execute(
                "select x.code, exists (select 1 from poker.dogfood_consent c"
                "  where c.code = x.code and c.player = %s)"
                " from poker.seat s join poker.session x on x.id = s.session_id"
                " join poker.room r on r.code = x.code"
                " where s.player = %s and r.buy_in is not null"
                " and not exists (select 1 from poker.dogfood_room d where d.code = x.code)"
                " group by x.code order by max(x.created_at) desc, x.code limit %s",
                (player, player, ORIGINS_SHOWN),
            ).fetchall()
            opponents = {code: rooms.opponent_ids(connection, code, player) for code, _ in rows}
        named = self.database.names([o for ids in opponents.values() for o in ids])
        return tuple(
            DogfoodOrigin(code, tuple(named.get(o) for o in opponents[code]), allowed)
            for code, allowed in rows
        )

    def _is_dogfood(self, code: str) -> bool:
        row = self.database.connection.execute(
            "select 1 from poker.dogfood_room where code = %s", (code,)
        ).fetchone()
        return row is not None

    def _played(self, code: str, player: str) -> bool:
        row = self.database.connection.execute(
            "select 1 from poker.seat s join poker.session x on x.id = s.session_id"
            " where x.code = %s and s.player = %s limit 1",
            (code, player),
        ).fetchone()
        return row is not None
