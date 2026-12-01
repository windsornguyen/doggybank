"""The chips a player holds, and the treasury's view for admins (`ledger`)."""

import pydantic.dataclasses

from doggybank_server import contract


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class TableSeat:
    """A table a player sits at, and the chips in front of them there.

    Attributes:
      code: The room's code.
      stack: The player's chips at its table.
      dogfood: Whether the stack is dogfood chips, which no account holds and
        leaving never cashes out.
      opponents: The names of everyone else who played or sits at the table,
        the first to arrive first; null for an account without a name.
    """

    code: str
    stack: int
    dogfood: bool
    opponents: tuple[str | None, ...]


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class Me:
    """The signed-in player's account.

    Attributes:
      name: The name they chose at sign-up; null for an account without one.
      balance: The chips they hold off the tables.
      kind: person, internal or test, from their listing; null for none.
      seats: Every table they sit at, the earliest first, so a player who
        closed the tab finds their chips.
      dogfood_winnings: The dogfood chips they have won over every finished
        hand of every dogfood room, net of their losses.
    """

    name: str | None
    balance: int
    kind: str | None
    seats: tuple[TableSeat, ...]
    dogfood_winnings: int


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class Account:
    """One holder of chips.

    Attributes:
      id: The player's id, `treasury`, or `room:<code>` for a table.
      email: The player's email; null for the treasury and tables.
      kind: The player's listing kind; null for the treasury and tables.
      balance: The chips it holds.
    """

    id: str
    email: str | None
    kind: str | None
    balance: int


@pydantic.dataclasses.dataclass(frozen=True, config=contract.CONFIG)
class Accounts:
    """Every holder of chips, the largest balance first.

    Attributes:
      supply: Every chip there is, which the balances always sum to.
      accounts: The holders.
    """

    supply: int
    accounts: tuple[Account, ...]
