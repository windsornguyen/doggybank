"""Dogfood in Postgres: who allows it at each room, and the rooms played for dogfood chips.

A dogfood room replays a room for chips that no account holds. Its stacks
start at the original room's buy-in, a hand's end moves them between its
seats as at any room (`db.Database.settle`), and leaving pays nothing out. No
transfer ever names a dogfood room, so the ledger cannot tell one was played.
"""

from collections.abc import Sequence

from doggybank_server import db, errors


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
