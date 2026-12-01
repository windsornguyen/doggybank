"""Rooms in Postgres: who sits at each, with what stack, and the chips behind them.

A room with a buy-in plays for chips. Sitting moves the buy-in from the
player's account to the room's, leaving moves the stack back, and a hand's
end moves chips between stacks inside the room (`db.Database.record`). So
the room's account always holds exactly the sum of its stacks.
"""

import dataclasses
import threading

import psycopg
import pydantic.dataclasses

from doggybank_server import accounts, contract, db, errors, ledger

# A full ring game, as casinos seat hold'em.
TABLE_SEATS = 9


def opponent_ids(connection: psycopg.Connection, code: str, player: str) -> tuple[str, ...]:
    """Everyone but `player` who played at room `code` or sits there, first to arrive first."""
    rows = connection.execute(
        "select p.player from ("
        "  select s.player, x.created_at as arrived from poker.seat s"
        "  join poker.session x on x.id = s.session_id"
        "  where x.code = %s and s.player is not null"
        "  union all"
        "  select player, joined_at from poker.room_seat where code = %s"
        ") p where p.player <> %s group by p.player order by min(p.arrived), p.player",
        (code, code, player),
    ).fetchall()
    return tuple(opponent for (opponent,) in rows)


@dataclasses.dataclass(frozen=True)
class Seated:
    """A player at a room's table, and the chips in front of them."""

    player: str
    stack: int


@dataclasses.dataclass(frozen=True)
class Room:
    """A room as stored.

    Attributes:
      code: The code players join it with.
      buy_in: The chips a seat costs; None for a room played for nothing.
      seated: The players at the table, in the order they sat.
      hands: The ids of its hands, the latest last.
      origin: The room a dogfood room replays; None for any other room.
    """

    code: str
    buy_in: int | None
    seated: tuple[Seated, ...]
    hands: tuple[str, ...]
    origin: str | None = None

    @property
    def latest(self) -> str | None:
        """The id of the latest hand, or None before the first."""
        return self.hands[-1] if self.hands else None

    def stack(self, player: str) -> int | None:
        """`player`'s stack here, or None when they do not sit here."""
        return next((seat.stack for seat in self.seated if seat.player == player), None)


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class RoomView:
    """A room, as the player asking sees it.

    Attributes:
      code: The code players join it with.
      buy_in: The chips a seat costs; null for a room played for nothing.
      session_id: The id of its latest hand; null once it has closed.
      seat: The seat the player holds in the latest hand; null when they sit it out.
      stack: The player's chips at the table; null when they do not sit there.
      stacks: Every stack at the table, in the order the players sat.
      dogfood_of: The room this dogfood room replays, for dogfood chips that
        no account holds; null for a room played for chips or for nothing.
      allows_dogfood: Whether the player lets others at this room seat them
        in its dogfood rooms.
    """

    code: str
    buy_in: int | None
    session_id: str | None
    seat: int | None
    stack: int | None
    stacks: tuple[int, ...]
    dogfood_of: str | None
    allows_dogfood: bool


class Watch:
    """A version per room code, raised on every change to the room, for streams to wait on."""

    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._versions: dict[str, int] = {}

    def bump(self, code: str) -> None:
        """Marks room `code` changed and wakes its streams."""
        with self._changed:
            self._versions[code] = self._versions.get(code, 0) + 1
            self._changed.notify_all()

    def version(self, code: str) -> int:
        """Room `code`'s current version."""
        with self._changed:
            return self._versions.get(code, 0)

    def wait(self, code: str, version: int, timeout: float) -> int:
        """Waits up to `timeout` seconds for room `code` to pass `version`, then returns it."""
        with self._changed:
            self._changed.wait_for(lambda: self._versions.get(code, 0) != version, timeout)
            return self._versions.get(code, 0)


class Rooms:
    """The rooms in the database the sessions are kept in."""

    def __init__(self, database: db.Database) -> None:
        self.database = database

    def open(self, code: str, buy_in: int | None, founder: str, seats: int) -> None:
        """Records a new room. With a buy-in, also its table's account and `founder`'s seat.

        Raises:
          InsufficientChipsError: If the founder cannot cover the buy-in.
        """
        with self.database.lock, self.database.connection.transaction():
            connection = self.database.connection
            connection.execute(
                "insert into poker.room (code, buy_in) values (%s, %s)", (code, buy_in)
            )
            if buy_in is not None:
                connection.execute(
                    "insert into poker.account (id, balance) values (%s, 0)",
                    (ledger.room_account(code),),
                )
                self.buy_in(code, founder, buy_in, seats)

    def changed(self, code: str) -> None:
        """Wakes room `code`'s streams, for a change made outside a `Rooms` transaction."""
        with self.database.lock:
            self.database.notify_room(code)

    def find(self, code: str) -> Room:
        """The room with code `code`.

        Raises:
          NotFoundError: If no room has the code.
        """
        with self.database.lock:
            connection = self.database.connection
            row = connection.execute(
                "select r.buy_in, d.origin from poker.room r"
                " left join poker.dogfood_room d on d.code = r.code where r.code = %s",
                (code,),
            ).fetchone()
            if row is None:
                raise errors.NotFoundError(f"There is no room {code!r}.")

            seated = connection.execute(
                "select player, stack from poker.room_seat where code = %s order by joined_at",
                (code,),
            ).fetchall()
            hands = connection.execute(
                "select id from poker.session where code = %s order by created_at", (code,)
            ).fetchall()
        return Room(
            code,
            row[0],
            tuple(Seated(*seat) for seat in seated),
            tuple(h for (h,) in hands),
            origin=row[1],
        )

    def name(self, player: str) -> str | None:
        """The name `player` chose at sign-up; None for an account without one."""
        return self.database.names([player]).get(player)

    def seats(self, player: str) -> tuple[accounts.TableSeat, ...]:
        """Every table `player` sits at, their stack and opponents there, the earliest first."""
        with self.database.lock:
            connection = self.database.connection
            rows = connection.execute(
                "select s.code, s.stack, d.origin is not null from poker.room_seat s"
                " left join poker.dogfood_room d on d.code = s.code"
                " where s.player = %s order by s.joined_at",
                (player,),
            ).fetchall()
            opponents = {code: opponent_ids(connection, code, player) for code, _, _ in rows}
        named = self.database.names([o for ids in opponents.values() for o in ids])
        return tuple(
            accounts.TableSeat(code, stack, dogfood, tuple(named.get(o) for o in opponents[code]))
            for code, stack, dogfood in rows
        )

    def sit(self, code: str, player: str, seats: int) -> None:
        """Buys `player` a seat at room `code`, unless they already have one.

        Raises:
          RoomFullError: If the room's `seats` are all taken.
          InsufficientChipsError: If the player cannot cover the buy-in.
        """
        with self.database.lock, self.database.connection.transaction():
            room = self.database.connection.execute(
                "select buy_in from poker.room where code = %s for update", (code,)
            ).fetchone()
            assert room is not None and room[0] is not None
            self.buy_in(code, player, room[0], seats)

    def buy_in(self, code: str, player: str, amount: int, seats: int) -> None:
        """Seats `player` for `amount` chips, inside the caller's transaction, unless seated."""
        connection = self.database.connection
        players = [
            seated
            for (seated,) in connection.execute(
                "select player from poker.room_seat where code = %s", (code,)
            ).fetchall()
        ]
        if player in players:
            return
        if len(players) >= seats:
            raise errors.RoomFullError("Every seat at this table is taken.")

        ledger.open_account(connection, player)
        ledger.cover(connection, player, amount)
        ledger.transfer(connection, player, ledger.room_account(code), amount, ledger.Reason.BUY_IN)
        connection.execute(
            "insert into poker.room_seat (code, player, stack) values (%s, %s, %s)",
            (code, player, amount),
        )

    def leave(self, code: str, player: str) -> None:
        """Frees `player`'s seat at room `code`, moving their stack back to their account.

        A dogfood room's stack is dogfood chips, so leaving it moves nothing.

        Raises:
          NotFoundError: If the player does not sit at the room.
        """
        with self.database.lock, self.database.connection.transaction():
            connection = self.database.connection
            row = connection.execute(
                "delete from poker.room_seat where code = %s and player = %s returning stack",
                (code, player),
            ).fetchone()
            if row is None:
                raise errors.NotFoundError("You do not sit at this table.")

            dogfood = connection.execute(
                "select 1 from poker.dogfood_room where code = %s", (code,)
            ).fetchone()
            if row[0] > 0 and dogfood is None:
                ledger.transfer(
                    connection, ledger.room_account(code), player, row[0], ledger.Reason.CASH_OUT
                )
