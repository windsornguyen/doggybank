"""A dogfood room seats only players who allow it, and never moves a chip between accounts.

Two players play a room for chips and cash out. Each allows dogfooding there,
one summons a dogfood room, and they play it through the HTTP API against a
real Postgres. After every step the transfer log and every balance are what
they were before the summons: dogfood chips are held by no account.
"""

from typing import Any

import cluster
import harness
from absl.testing import absltest

from doggybank_server import contract, db, ledger, store

BUY_IN = 40
TABLE: dict[str, contract.JsonValue] = {
    "game": "doggybank",
    "parameters": {"blinds": "1 2", "stack_sizes": f"{BUY_IN} {BUY_IN}"},
    "chance_policy": "auto",
    "seed": 5,
    "seats": [{"controller": "human", "config": {}, "autoplay": False}] * 2,
}


class DogfoodTest(absltest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.cluster = cluster.Cluster()
        cls.server = harness.start(
            store.SessionStore(journal=store.Journal(db.Database(cls.cluster.url)))
        )

    @classmethod
    def tearDownClass(cls) -> None:
        harness.stop(cls.server)
        cls.cluster.stop()
        super().tearDownClass()

    def setUp(self) -> None:
        super().setUp()
        name = self.id().rsplit(".", 1)[-1].replace("_", "-")
        self.host = self.cluster.add_account(f"host-{name}@test.poker.invalid", "test")
        self.guest = self.cluster.add_account(f"guest-{name}@test.poker.invalid", "test")
        self.origin = self.played_and_cashed_out()

    def call(
        self,
        player: str,
        method: str,
        target: str,
        body: dict[str, contract.JsonValue] | None = None,
    ) -> tuple[int, Any]:
        return harness.call(self.server.url, method, target, body, player)

    def ok(
        self,
        player: str,
        method: str,
        target: str,
        body: dict[str, contract.JsonValue] | None = None,
    ) -> dict[str, Any]:
        status, answer = self.call(player, method, target, body)
        self.assertEqual(status, 200, answer)
        return answer

    def played_and_cashed_out(self) -> str:
        """The host and guest play one hand for chips, both cash out; returns the room's code."""
        frame = self.ok(self.host, "POST", "/api/sessions?viewer=0", TABLE)
        code = frame["session"]["code"]
        hand = frame["session"]["id"]
        self.ok(self.guest, "POST", f"/api/rooms/{code}/join", {})
        self.ok(self.guest, "POST", f"/api/sessions/{hand}/moves?viewer=1", {"kind": "fold"})
        self.ok(self.host, "POST", f"/api/rooms/{code}/leave", {})
        self.ok(self.guest, "POST", f"/api/rooms/{code}/leave", {})
        return code

    def allow(self, player: str, code: str, *, allowed: bool) -> dict[str, Any]:
        return self.ok(player, "POST", f"/api/rooms/{code}/dogfood-consent", {"allowed": allowed})

    def fold(self, code: str, hand: str) -> None:
        """Ends heads-up `hand` at room `code`: the player to act folds."""
        frame = self.ok(self.host, "GET", f"/api/sessions/{hand}?viewer=spectator")
        to_act = frame["to_move"]["seat"]
        player = (
            self.host
            if self.ok(self.host, "GET", f"/api/rooms/{code}")["seat"] == to_act
            else self.guest
        )
        self.ok(player, "POST", f"/api/sessions/{hand}/moves?viewer={to_act}", {"kind": "fold"})

    def money(self) -> list[tuple[object, ...]]:
        """Every balance and every transfer, which no dogfood step may change."""
        return self.cluster.query(
            "select id, balance from poker.account order by id"
        ) + self.cluster.query("select id, amount, reason from poker.transfer order by id")

    def summon(self) -> dict[str, Any]:
        """Both players allow dogfooding and the host summons; returns the host's first frame."""
        self.allow(self.host, self.origin, allowed=True)
        self.allow(self.guest, self.origin, allowed=True)
        return self.ok(self.host, "POST", f"/api/rooms/{self.origin}/dogfood", {})

    def test_a_dogfood_room_moves_no_chip_between_accounts(self) -> None:
        before = self.money()

        frame = self.summon()
        code, hand = frame["session"]["code"], frame["session"]["id"]
        self.assertNotEqual(code, self.origin)
        self.assertEqual(frame["session"]["parameters"]["stack_sizes"], f"{BUY_IN} {BUY_IN}")
        self.assertEqual(
            self.ok(self.guest, "GET", f"/api/rooms/{code}")["dogfood_of"], self.origin
        )

        self.fold(code, hand)
        dealt = self.ok(self.host, "POST", f"/api/rooms/{code}/deal", {"after": hand})
        self.fold(code, dealt["session"]["id"])
        self.ok(self.host, "POST", f"/api/rooms/{code}/leave", {})

        self.assertEqual(self.money(), before)
        self.assertEqual(
            self.cluster.query("select count(*) from poker.account where id = %s", f"room:{code}"),
            [(0,)],
        )
        self.assertEqual(
            self.cluster.query("select sum(balance) from poker.account"), [(ledger.SUPPLY,)]
        )

    def test_me_lists_dogfood_seats_and_counts_dogfood_winnings(self) -> None:
        frame = self.summon()
        code, hand = frame["session"]["code"], frame["session"]["id"]
        seat = self.ok(self.guest, "GET", f"/api/rooms/{code}")["seat"]
        self.ok(self.guest, "POST", f"/api/sessions/{hand}/moves?viewer={seat}", {"kind": "fold"})

        guest_me = self.ok(self.guest, "GET", "/api/me")
        host_me = self.ok(self.host, "GET", "/api/me")
        (dogfood_seat,) = [seat for seat in guest_me["seats"] if seat["code"] == code]
        self.assertEqual(
            (dogfood_seat["dogfood"], dogfood_seat["opponents"]),
            (True, [self.account_name(self.host)]),
        )
        self.assertEqual(guest_me["dogfood_winnings"] + host_me["dogfood_winnings"], 0)
        self.assertNotEqual(guest_me["dogfood_winnings"], 0)

    def test_the_panel_lists_dogfood_tables_and_rooms_to_allow(self) -> None:
        panel = self.ok(self.guest, "GET", "/api/dogfood")
        self.assertEqual(
            panel,
            {
                "winnings": 0,
                "tables": [],
                "origins": [
                    {
                        "code": self.origin,
                        "opponents": [self.account_name(self.host)],
                        "allowed": False,
                    }
                ],
            },
        )

        code = self.summon()["session"]["code"]
        panel = self.ok(self.guest, "GET", "/api/dogfood")
        self.assertEqual([table["code"] for table in panel["tables"]], [code])
        self.assertEqual(
            [(origin["code"], origin["allowed"]) for origin in panel["origins"]],
            [(self.origin, True)],
        )

    def test_summoning_needs_two_players_who_allow_it(self) -> None:
        self.allow(self.host, self.origin, allowed=True)
        before = self.cluster.query("select count(*) from poker.room")

        status, refused = self.call(self.host, "POST", f"/api/rooms/{self.origin}/dogfood", {})
        self.assertEqual((status, refused["code"]), (409, "table_not_ready"))
        status, refused = self.call(self.guest, "POST", f"/api/rooms/{self.origin}/dogfood", {})
        self.assertEqual((status, refused["code"]), (403, "forbidden"))
        self.assertEqual(self.cluster.query("select count(*) from poker.room"), before)

    def test_only_a_player_who_played_the_room_may_allow_dogfooding(self) -> None:
        stranger = self.cluster.add_account("stranger@test.poker.invalid", "test")

        status, refused = self.call(
            stranger, "POST", f"/api/rooms/{self.origin}/dogfood-consent", {"allowed": True}
        )
        self.assertEqual((status, refused["code"]), (403, "forbidden"))
        self.assertEqual(
            self.cluster.query(
                "select count(*) from poker.dogfood_consent where player = %s", stranger
            ),
            [(0,)],
        )

    def test_no_one_joins_a_dogfood_room_uninvited(self) -> None:
        code = self.summon()["session"]["code"]
        stranger = self.cluster.add_account("crasher@test.poker.invalid", "test")

        status, refused = self.call(stranger, "POST", f"/api/rooms/{code}/join", {})
        self.assertEqual((status, refused["code"]), (403, "forbidden"))
        self.assertEqual(
            self.cluster.query("select count(*) from poker.room_seat where code = %s", code),
            [(2,)],
        )

    def test_withdrawing_consent_frees_the_seat_before_the_next_hand(self) -> None:
        frame = self.summon()
        code, hand = frame["session"]["code"], frame["session"]["id"]
        seat = self.ok(self.guest, "GET", f"/api/rooms/{code}")["seat"]
        self.ok(self.guest, "POST", f"/api/sessions/{hand}/moves?viewer={seat}", {"kind": "fold"})

        room = self.allow(self.guest, self.origin, allowed=False)
        self.assertFalse(room["allows_dogfood"])
        status, refused = self.call(self.host, "POST", f"/api/rooms/{code}/deal", {"after": hand})
        self.assertEqual((status, refused["code"]), (409, "table_not_ready"))
        self.assertIsNone(self.ok(self.guest, "GET", f"/api/rooms/{code}")["stack"])

    def account_name(self, player: str) -> str:
        (row,) = self.cluster.query('select name from auth."user" where id = %s', player)
        assert isinstance(row[0], str)
        return row[0]


if __name__ == "__main__":
    absltest.main()
