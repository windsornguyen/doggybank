"""Two servers sharing one Postgres linearize every move, rewind and deal on one table."""

import json
import threading
from collections.abc import Iterator
from concurrent import futures
from typing import Any

import cluster
import harness
import httpx
from absl.testing import absltest

from doggybank_server import api, contract, db, errors, ledger, loader, plies, store
from doggybank_server import session as session_lib

BUY_IN = 40
HANDS = 6
RACE_COPIES = 4
HUMAN: dict[str, contract.JsonValue] = {"controller": "human", "config": {}, "autoplay": False}
TABLE: dict[str, contract.JsonValue] = {
    "game": "doggybank",
    "parameters": {"blinds": "1 2", "stack_sizes": f"{BUY_IN} {BUY_IN}"},
    "chance_policy": "auto",
    "seed": 11,
    "seats": [HUMAN, HUMAN],
}
UNSTAKED: dict[str, contract.JsonValue] = {
    "game": "doggybank",
    "parameters": {"blinds": "1 2", "stack_sizes": f"{BUY_IN} {BUY_IN}"},
    "chance_policy": "auto",
    "seed": 19,
    "seats": [HUMAN, {"controller": "random", "config": {}, "autoplay": True}],
}
REFUSALS = frozenset(
    {
        errors.ErrorCode.NOT_YOUR_TURN,
        errors.ErrorCode.ILLEGAL_ACTION,
        errors.ErrorCode.TABLE_NOT_READY,
    }
)


class StoresTest(absltest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.cluster = cluster.Cluster()
        cls.databases = (db.Database(cls.cluster.url), db.Database(cls.cluster.url))
        cls.stores = (
            store.SessionStore(journal=store.Journal(cls.databases[0])),
            store.SessionStore(journal=store.Journal(cls.databases[1])),
        )
        cls.servers = (harness.start(cls.stores[0]), harness.start(cls.stores[1]))

    @classmethod
    def tearDownClass(cls) -> None:
        for listener in cls.servers:
            harness.stop(listener)
        for database in cls.databases:
            database.close()
        cls.cluster.stop()
        super().tearDownClass()

    def setUp(self) -> None:
        super().setUp()
        name = self.id().rsplit(".", 1)[-1].replace("_", "-")
        self.host = self.cluster.add_account(f"host-{name}@test.poker.invalid", "test")
        self.guest = self.cluster.add_account(f"guest-{name}@test.poker.invalid", "test")

    def call(
        self,
        which: int,
        player: str,
        method: str,
        target: str,
        body: dict[str, contract.JsonValue] | None = None,
    ) -> tuple[int, Any]:
        return harness.call(self.servers[which].url, method, target, body, player)

    def assert_legal_history(self, hand: str, parameters: dict[str, Any]) -> list[int]:
        stored = self.cluster.query(
            "select ply, action from poker.ply where session_id = %s order by ply", hand
        )
        self.assertEqual([ply for ply, _ in stored], list(range(len(stored))))
        actions = [int(action) for _, action in stored if isinstance(action, int)]
        state, _ = plies.rebuild(loader.load("doggybank", parameters).game, actions)
        self.assertTrue(state.is_terminal())
        return actions

    def assert_chips_kept(self, code: str) -> None:
        self.assertEqual(
            self.cluster.query("select sum(balance) from poker.account"), [(ledger.SUPPLY,)]
        )
        held = self.cluster.query("select balance from poker.account where id = %s", f"room:{code}")
        stacks = self.cluster.query(
            "select coalesce(sum(stack), 0) from poker.room_seat where code = %s", code
        )
        self.assertEqual(held, stacks)

    def race_actions_at_ply(
        self, hand: str, ply: int, seat: int, actor: str, other: str, action: int
    ) -> list[tuple[int, Any]]:
        """Races the same ply across both servers, plus out-of-turn attempts."""
        barrier = threading.Barrier(RACE_COPIES)

        def attempt(attempt_index: int) -> tuple[int, Any]:
            which = attempt_index % 2
            who = actor if attempt_index < 2 else other
            viewer = seat if attempt_index < 2 else 1 - seat
            barrier.wait()
            return self.call(
                which,
                who,
                "POST",
                f"/api/sessions/{hand}/actions?viewer={viewer}",
                {"action": action, "ply": ply},
            )

        with futures.ThreadPoolExecutor(max_workers=RACE_COPIES) as pool:
            pending = [pool.submit(attempt, i) for i in range(RACE_COPIES)]
            return [future.result() for future in pending]

    def race_moves(
        self, hand: str, seat: int, actor: str, other: str, chosen: str
    ) -> list[tuple[int, tuple[int, Any]]]:
        """Races unindexed moves across both servers, returning `(seat_tried, response)`."""
        barrier = threading.Barrier(RACE_COPIES)

        def attempt(attempt_index: int) -> tuple[int, tuple[int, Any]]:
            which = attempt_index % 2
            who = actor if attempt_index < 2 else other
            viewer = seat if attempt_index < 2 else 1 - seat
            barrier.wait()
            response = self.call(
                which,
                who,
                "POST",
                f"/api/sessions/{hand}/moves?viewer={viewer}",
                {"kind": chosen, "amount": None},
            )
            return viewer, response

        with futures.ThreadPoolExecutor(max_workers=RACE_COPIES) as pool:
            pending = [pool.submit(attempt, i) for i in range(RACE_COPIES)]
            return [future.result() for future in pending]

    def race_deal(
        self, code: str, previous: str, players: list[str]
    ) -> tuple[tuple[int, Any], tuple[int, Any]]:
        """Races `deal` for the same finished hand across both servers."""
        barrier = threading.Barrier(2)

        def deal(which: int, who: str) -> tuple[int, Any]:
            barrier.wait()
            return self.call(which, who, "POST", f"/api/rooms/{code}/deal", {"after": previous})

        with futures.ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(deal, 0, players[0])
            second = pool.submit(deal, 1, players[1])
            return first.result(), second.result()

    def test_two_servers_race_moves_and_deals_on_one_table_without_losing_a_ply(self) -> None:
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", TABLE)
        self.assertEqual(status, 200, created)
        code = created["session"]["code"]
        hand = created["session"]["id"]

        status, joined = self.call(1, self.guest, "POST", f"/api/rooms/{code}/join", {})
        self.assertEqual((status, joined["viewer"]["seat"]), (200, 1))

        players = [self.host, self.guest]
        step = 0
        for index in range(HANDS):
            while True:
                _, turn_zero = self.call(
                    index % 2, players[0], "GET", f"/api/sessions/{hand}/turn?viewer=0"
                )
                _, turn_one = self.call(
                    (index + 1) % 2, players[1], "GET", f"/api/sessions/{hand}/turn?viewer=1"
                )
                if turn_zero["finished"]:
                    self.assertTrue(turn_one["finished"])
                    break

                seat = 0 if turn_zero["to_move"] else 1
                turn = turn_zero if seat == 0 else turn_one
                before = self.cluster.query(
                    "select action from poker.ply where session_id = %s order by ply", hand
                )

                if step % 2 == 0:
                    _, view = self.call(
                        0, players[seat], "GET", f"/api/sessions/{hand}?viewer={seat}"
                    )
                    action = view["observation_struct"]["legal_actions"][0]
                    results = self.race_actions_at_ply(
                        hand, len(before), seat, players[seat], players[1 - seat], action
                    )
                    accepted = [body for status, body in results if status == 200]
                    refused = [(status, body) for status, body in results if status != 200]
                    self.assertEqual(len(accepted), 1, results)
                    for status, body in refused:
                        self.assertLess(status, 500, body)
                        self.assertIn(body["code"], REFUSALS, body)
                    expected_seats = [seat]
                else:
                    kinds = [move["kind"] for move in turn["moves"]]
                    chosen = (
                        "call" if "call" in kinds else ("check" if "check" in kinds else "fold")
                    )
                    move_results = self.race_moves(
                        hand, seat, players[seat], players[1 - seat], chosen
                    )
                    accepted_seats = [tried for tried, (status, _) in move_results if status == 200]
                    self.assertGreaterEqual(len(accepted_seats), 1, move_results)
                    for _, (status, body) in move_results:
                        if status != 200:
                            self.assertLess(status, 500, body)
                            self.assertIn(body["code"], REFUSALS, body)
                    expected_seats = accepted_seats

                step += 1
                after = self.cluster.query(
                    "select seat, action from poker.ply where session_id = %s order by ply", hand
                )
                self.assertEqual([a for _, a in after[: len(before)]], [a for (a,) in before])
                human_added = [s for s, _ in after[len(before) :] if isinstance(s, int)]
                self.assertEqual(sorted(human_added), sorted(expected_seats))

            _, frame_a = self.call(0, players[0], "GET", f"/api/sessions/{hand}?viewer=spectator")
            _, frame_b = self.call(1, players[0], "GET", f"/api/sessions/{hand}?viewer=spectator")
            self.assertEqual(frame_a["history"], frame_b["history"])
            self.assert_legal_history(hand, frame_a["session"]["parameters"])
            self.assert_chips_kept(code)

            room = self.call(0, players[0], "GET", f"/api/rooms/{code}")[1]
            if len(room["stacks"]) < 2 or index + 1 == HANDS:
                break

            dealt_a, dealt_b = self.race_deal(code, hand, players)
            self.assertEqual((dealt_a[0], dealt_b[0]), (200, 200))
            self.assertEqual(dealt_a[1]["session"]["id"], dealt_b[1]["session"]["id"])
            hand = dealt_a[1]["session"]["id"]
            players.reverse()

        for player in players:
            if self.call(0, player, "GET", f"/api/rooms/{code}")[1]["stack"] is not None:
                status, _ = self.call(1, player, "POST", f"/api/rooms/{code}/leave", {})
                self.assertEqual(status, 200)
        self.assert_chips_kept(code)

    def test_unstaked_undo_and_reset_stay_consistent_across_two_servers(self) -> None:
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", UNSTAKED)
        self.assertEqual(status, 200, created)
        hand = created["session"]["id"]

        status, moved = self.call(
            1, self.host, "POST", f"/api/sessions/{hand}/moves?viewer=0", {"kind": "call"}
        )
        self.assertEqual(status, 200, moved)
        self.assertGreater(len(moved["history"]), len(created["history"]))

        status, undone = self.call(0, self.host, "POST", f"/api/sessions/{hand}/undo?viewer=0", {})
        self.assertEqual(status, 200, undone)

        status, reset = self.call(
            1, self.host, "POST", f"/api/sessions/{hand}/reset?viewer=0", {"history": None}
        )
        self.assertEqual(status, 200, reset)

        _, on_zero = self.call(0, self.host, "GET", f"/api/sessions/{hand}?viewer=0")
        self.assertEqual(on_zero["history"], reset["history"])

    def test_stream_on_one_server_sees_moves_and_next_hand_from_another(self) -> None:
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", TABLE)
        self.assertEqual(status, 200, created)
        code = created["session"]["code"]
        first = created["session"]["id"]

        headers = {api.PLAYER_HEADER: api.signed_player(self.host, harness.PLAYER_KEY)}
        target = f"{self.servers[0].url.rstrip('/')}/api/sessions/{first}/events?viewer=0"
        with (
            httpx.Client(timeout=5.0) as client,
            client.stream("GET", target, headers=headers) as stream,
        ):
            self.assertEqual(stream.status_code, 200)
            frames = sse_frames(stream.iter_lines())

            opening = next(frames)
            self.assertEqual([seat["taken"] for seat in opening["seats"]], [True, False])

            # Server 1 seats the guest, plays the hand out and deals the next hand.
            status, _ = self.call(1, self.guest, "POST", f"/api/rooms/{code}/join", {})
            self.assertEqual(status, 200)
            joined = next(frames)
            self.assertEqual([seat["taken"] for seat in joined["seats"]], [True, True])

            status, _ = self.call(
                1, self.guest, "POST", f"/api/sessions/{first}/moves?viewer=1", {"kind": "fold"}
            )
            self.assertEqual(status, 200)
            finished = next(frames)
            self.assertEqual((finished["status"], finished["returns"]), ("terminal", [1.0, -1.0]))

            status, dealt = self.call(
                1, self.host, "POST", f"/api/rooms/{code}/deal", {"after": first}
            )
            self.assertEqual(status, 200, dealt)
            succeeded = next(frames)
            self.assertEqual(succeeded["session"]["next"], dealt["session"]["id"])

    def test_a_seat_shows_its_players_name(self) -> None:
        """Every viewer sees each held seat's account name, and no name on an empty seat."""
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", TABLE)
        self.assertEqual(status, 200, created)
        code = created["session"]["code"]
        hand = created["session"]["id"]
        host_name = self.account_name(self.host)
        self.assertEqual([seat["name"] for seat in created["seats"]], [host_name, None])

        self.assertEqual(self.call(1, self.guest, "POST", f"/api/rooms/{code}/join", {})[0], 200)
        status, watched = self.call(0, self.guest, "GET", f"/api/sessions/{hand}?viewer=spectator")
        self.assertEqual(status, 200, watched)
        self.assertEqual(
            [seat["name"] for seat in watched["seats"]],
            [host_name, self.account_name(self.guest)],
        )

    def account_name(self, player: str) -> str:
        (row,) = self.cluster.query('select name from auth."user" where id = %s', player)
        assert isinstance(row[0], str)
        return row[0]

    def test_odds_show_only_what_the_viewer_sees(self) -> None:
        """Mid-hand a seat gets odds for its own hand only and a spectator gets none.

        A showdown gives every viewer both hands' odds on every street.
        """
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", TABLE)
        self.assertEqual(status, 200, created)
        code = created["session"]["code"]
        hand = created["session"]["id"]
        self.assertEqual(self.call(1, self.guest, "POST", f"/api/rooms/{code}/join", {})[0], 200)

        _, own = self.call(0, self.host, "GET", f"/api/sessions/{hand}/odds?viewer=0")
        (preflop,) = own["streets"]
        self.assertIsInstance(preflop["equities"][0], float)
        self.assertIsNone(preflop["equities"][1])
        _, watched = self.call(0, self.guest, "GET", f"/api/sessions/{hand}/odds?viewer=spectator")
        self.assertEqual(watched["streets"], [])

        players = (self.host, self.guest)
        while True:
            turns = [
                self.call(0, player, "GET", f"/api/sessions/{hand}/turn?viewer={seat}")[1]
                for seat, player in enumerate(players)
            ]
            if turns[0]["finished"]:
                break
            seat = next(seat for seat, turn in enumerate(turns) if turn["to_move"])
            kind = "check" if any(m["kind"] == "check" for m in turns[seat]["moves"]) else "call"
            target = f"/api/sessions/{hand}/moves?viewer={seat}"
            self.assertEqual(self.call(0, players[seat], "POST", target, {"kind": kind})[0], 200)

        _, shown = self.call(0, self.guest, "GET", f"/api/sessions/{hand}/odds?viewer=spectator")
        self.assertEqual([len(street["board"]) for street in shown["streets"]], [0, 6, 8, 10])
        for street in shown["streets"]:
            self.assertLess(abs(sum(street["equities"]) - 1), 0.01)

    def test_room_stream_on_one_server_sees_seats_from_another(self) -> None:
        """A room stream wakes on every sit, settle and leave, whichever server made it."""
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", TABLE)
        self.assertEqual(status, 200, created)
        code = created["session"]["code"]
        hand = created["session"]["id"]

        headers = {api.PLAYER_HEADER: api.signed_player(self.host, harness.PLAYER_KEY)}
        target = f"{self.servers[0].url.rstrip('/')}/api/rooms/{code}/events"
        with (
            httpx.Client(timeout=5.0) as client,
            client.stream("GET", target, headers=headers) as stream,
        ):
            self.assertEqual(stream.status_code, 200)
            views = sse_frames(stream.iter_lines())
            self.assertEqual(len(next(views)["stacks"]), 1)

            self.assertEqual(
                self.call(1, self.guest, "POST", f"/api/rooms/{code}/join", {})[0], 200
            )
            seated = next(views)["stacks"]
            self.assertEqual(len(seated), 2)

            status, _ = self.call(
                1, self.guest, "POST", f"/api/sessions/{hand}/moves?viewer=1", {"kind": "fold"}
            )
            self.assertEqual(status, 200)
            settled = next(views)["stacks"]
            self.assertEqual(sum(settled), sum(seated))
            self.assertGreater(settled[0], seated[0])

            self.assertEqual(
                self.call(1, self.guest, "POST", f"/api/rooms/{code}/leave", {})[0], 200
            )
            self.assertEqual(len(next(views)["stacks"]), 1)

    def test_two_turn_clocks_firing_together_act_only_once(self) -> None:
        status, created = self.call(0, self.host, "POST", "/api/sessions?viewer=0", TABLE)
        self.assertEqual(status, 200, created)
        code = created["session"]["code"]
        hand = created["session"]["id"]
        self.assertEqual(self.call(1, self.guest, "POST", f"/api/rooms/{code}/join", {})[0], 200)

        # Reach the flop so both seats can passively check, the sharpest case.
        self.assertEqual(
            self.call(
                1, self.guest, "POST", f"/api/sessions/{hand}/moves?viewer=1", {"kind": "call"}
            )[0],
            200,
        )
        self.assertEqual(
            self.call(
                0, self.host, "POST", f"/api/sessions/{hand}/moves?viewer=0", {"kind": "check"}
            )[0],
            200,
        )
        _, flop_b = self.call(1, self.guest, "GET", f"/api/sessions/{hand}?viewer=1")
        ply = flop_b["ply"]
        session_a = self.stores[0].get(hand)
        session_b = self.stores[1].get(hand)

        barrier = threading.Barrier(2)

        def fire(which: int, session: session_lib.Session) -> None:
            barrier.wait()
            self.stores[which].turns.expire(session, ply)

        with futures.ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(fire, 0, session_a)
            b = pool.submit(fire, 1, session_b)
            a.result()
            b.result()

        after = self.cluster.query(
            "select seat from poker.ply where session_id = %s and ply >= %s order by ply",
            hand,
            ply,
        )
        self.assertEqual([s for (s,) in after if isinstance(s, int)], [0])

        # Finish the hand on server 1; server 0's hand clock sees it finished and keeps it.
        self.assertEqual(
            self.call(
                1,
                self.guest,
                "POST",
                f"/api/sessions/{hand}/moves?viewer=1",
                {"kind": "bet", "amount": 2},
            )[0],
            200,
        )
        self.assertEqual(
            self.call(
                1, self.host, "POST", f"/api/sessions/{hand}/moves?viewer=0", {"kind": "fold"}
            )[0],
            200,
        )
        self.stores[0].hands.end(session_a)
        self.assertFalse(session_a.closed)


def sse_frames(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    """Each JSON `data:` frame from an SSE line stream."""
    for line in lines:
        if line.startswith("data: "):
            decoded = json.loads(line.removeprefix("data: "))
            assert isinstance(decoded, dict)
            yield decoded


if __name__ == "__main__":
    absltest.main()
