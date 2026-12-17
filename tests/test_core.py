"""Regression tests for VolleyMaster rules using a disposable SQLite database."""

import hashlib
import importlib
import sqlite3
import sys
import unittest
import uuid
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REAL_DATABASE_PATH = PROJECT_ROOT / "database.db"


def file_digest(path):
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as database_file:
        for chunk in iter(lambda: database_file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class CoreRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_database_digest = file_digest(REAL_DATABASE_PATH)
        cls.test_database_path = PROJECT_ROOT / f".test_core_{uuid.uuid4().hex}.db"
        if cls.test_database_path.resolve() == REAL_DATABASE_PATH.resolve():
            raise RuntimeError("The test database must be separate from database.db")

        cls.init_db_module = importlib.import_module("init_db")
        cls.original_init_database_path = cls.init_db_module.DATABASE_PATH
        cls.init_db_module.DATABASE_PATH = cls.test_database_path

        cls.app_module = importlib.import_module("app")
        cls.original_app_database_path = cls.app_module.DATABASE_PATH
        cls.app_module.DATABASE_PATH = cls.test_database_path
        cls.app_module.app.config.update(TESTING=True, PROPAGATE_EXCEPTIONS=False)

    @classmethod
    def tearDownClass(cls):
        cls.app_module.DATABASE_PATH = cls.original_app_database_path
        cls.init_db_module.DATABASE_PATH = cls.original_init_database_path
        for database_path in (
            cls.test_database_path,
            Path(f"{cls.test_database_path}-wal"),
            Path(f"{cls.test_database_path}-shm"),
        ):
            if database_path.exists():
                database_path.unlink()

        if file_digest(REAL_DATABASE_PATH) != cls.original_database_digest:
            raise AssertionError("The real database.db changed during the tests")

    def setUp(self):
        for database_path in (
            self.test_database_path,
            Path(f"{self.test_database_path}-wal"),
            Path(f"{self.test_database_path}-shm"),
        ):
            if database_path.exists():
                database_path.unlink()

        self.init_db_module.initialize_database(self.test_database_path)
        self.app_module._score_undo_stacks.clear()
        self.client = self.app_module.app.test_client()
        self.team_ids = {}
        self.players = {"A": [], "B": []}
        self.libero_ids = {}

        connection = sqlite3.connect(self.test_database_path)
        try:
            for side in ("A", "B"):
                cursor = connection.execute(
                    "INSERT INTO teams (name) VALUES (?)",
                    (f"Test Team {side}",),
                )
                self.team_ids[side] = cursor.lastrowid

                positions = (
                    "Outside Hitter",
                    "Middle Blocker",
                    "Setter",
                    "Opposite",
                    "Outside Hitter",
                    "Middle Blocker",
                )
                for number, position in enumerate(positions, start=1):
                    player_cursor = connection.execute(
                        """
                        INSERT INTO players (
                            team_id, name, number, position, is_libero, is_bench
                        )
                        VALUES (?, ?, ?, ?, 0, 0)
                        """,
                        (
                            self.team_ids[side],
                            f"Player {side}{number}",
                            number,
                            position,
                        ),
                    )
                    self.players[side].append(player_cursor.lastrowid)

                libero_cursor = connection.execute(
                    """
                    INSERT INTO players (
                        team_id, name, number, position, is_libero, is_bench
                    )
                    VALUES (?, ?, 7, 'Libero', 1, 1)
                    """,
                    (self.team_ids[side], f"Libero {side}"),
                )
                self.libero_ids[side] = libero_cursor.lastrowid

            match_cursor = connection.execute(
                """
                INSERT INTO matches (
                    team_a_id, team_b_id, score_a, score_b, sets_a, sets_b,
                    current_set, status, current_server, server_player_id,
                    server_position, lineup_locked, rally_count
                )
                VALUES (?, ?, 0, 0, 0, 0, 1, 'setup', 'B', ?, 1, 1, 0)
                """,
                (self.team_ids["A"], self.team_ids["B"], self.players["B"][0]),
            )
            self.match_id = match_cursor.lastrowid

            for side in ("A", "B"):
                connection.executemany(
                    """
                    INSERT INTO match_lineups (
                        match_id, team_side, position, player_id, is_libero
                    )
                    VALUES (?, ?, ?, ?, 0)
                    """,
                    [
                        (self.match_id, side, position, player_id)
                        for position, player_id in enumerate(self.players[side], 1)
                    ],
                )
            connection.commit()
        finally:
            connection.close()

    def update_match(self, **values):
        assignments = ", ".join(f"{column} = ?" for column in values)
        connection = sqlite3.connect(self.test_database_path)
        try:
            connection.execute(
                f"UPDATE matches SET {assignments} WHERE id = ?",
                (*values.values(), self.match_id),
            )
            connection.commit()
        finally:
            connection.close()

    def test_clockwise_rotation_and_full_cycle(self):
        position_for_start = self.app_module.current_position_for_starting_slot
        after_one_rotation = [position_for_start(position, 1) for position in range(1, 7)]

        self.assertEqual(after_one_rotation, [6, 1, 2, 3, 4, 5])
        self.assertEqual(position_for_start(2, 1), 1)
        for starting_position in range(1, 7):
            with self.subTest(starting_position=starting_position):
                self.assertEqual(position_for_start(starting_position, 6), starting_position)

    def test_set_targets_deuce_and_best_of_three_match_result(self):
        set_winner_for_score = self.app_module.set_winner_for_score
        evaluate_set_result = self.app_module.evaluate_set_result

        self.assertIsNone(set_winner_for_score(24, 23, 1))
        self.assertIsNone(set_winner_for_score(24, 24, 1))
        self.assertIsNone(set_winner_for_score(25, 24, 1))
        self.assertIsNone(set_winner_for_score(26, 25, 2))
        self.assertEqual(set_winner_for_score(25, 23, 1), "a")
        self.assertEqual(set_winner_for_score(27, 25, 2), "a")

        self.assertIsNone(set_winner_for_score(14, 13, 3))
        self.assertIsNone(set_winner_for_score(14, 14, 3))
        self.assertIsNone(set_winner_for_score(15, 14, 3))
        self.assertEqual(set_winner_for_score(15, 13, 3), "a")
        self.assertEqual(set_winner_for_score(16, 14, 3), "a")

        self.assertEqual(
            evaluate_set_result(25, 23, 1, 0, 0),
            {"winner": "a", "sets_a": 1, "sets_b": 0, "match_won": False},
        )
        self.assertTrue(evaluate_set_result(25, 23, 2, 1, 0)["match_won"])
        deciding_set = evaluate_set_result(15, 13, 3, 1, 1)
        self.assertEqual(deciding_set["sets_a"], 2)
        self.assertEqual(deciding_set["sets_b"], 1)
        self.assertTrue(deciding_set["match_won"])
        self.assertIsNone(evaluate_set_result(14, 14, 3, 1, 1))

    def test_score_api_reports_deuce_and_deciding_set_results(self):
        self.update_match(score_a=24, score_b=24, current_set=1)
        first_point = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "a", "action": "increment"},
        )
        self.assertEqual(first_point.status_code, 200)
        self.assertIsNone(first_point.json["set_result"])
        self.assertEqual((first_point.json["score_a"], first_point.json["score_b"]), (25, 24))

        self.update_match(score_a=14, score_b=14, current_set=3, sets_a=1, sets_b=1)
        non_terminal_point = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "b", "action": "increment"},
        )
        self.assertEqual(non_terminal_point.status_code, 200)
        self.assertIsNone(non_terminal_point.json["set_result"])

        match_point = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "b", "action": "increment"},
        )
        self.assertEqual(match_point.status_code, 200)
        self.assertEqual(
            match_point.json["set_result"],
            {"winner": "b", "sets_a": 1, "sets_b": 2, "match_won": True},
        )

    def test_libero_position_rules_and_serving_restriction(self):
        position_violation = self.app_module.libero_position_violation
        for position in (2, 3, 4):
            with self.subTest(front_row_position=position):
                self.assertIsNotNone(position_violation(position))

        self.assertIsNone(position_violation(1, is_serving_team=False))
        self.assertIsNone(position_violation(5, is_serving_team=True))
        self.assertIsNone(position_violation(6, is_serving_team=True))
        self.assertIsNotNone(position_violation(1, is_serving_team=True))

        self.update_match(current_server="A", server_player_id=self.players["A"][0])
        response = self.client.post(
            f"/api/match/{self.match_id}/libero_swap",
            json={
                "team_side": "A",
                "action": "in",
                "libero_id": self.libero_ids["A"],
                "replaced_player_id": self.players["A"][0],
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("发球", response.json["error"])

        self.update_match(current_server="A", server_player_id=self.libero_ids["A"])
        blocked_serve = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "a", "action": "increment"},
        )
        self.assertEqual(blocked_serve.status_code, 409)
        self.assertIn("libero", blocked_serve.json["error"].casefold())

        libero_serve_event = self.client.post(
            "/api/update_score",
            json={
                "match_id": self.match_id,
                "team": "a",
                "action": "increment",
                "player_id": self.libero_ids["A"],
                "event_type": "serve_score",
            },
        )
        self.assertEqual(libero_serve_event.status_code, 400)

    def test_libero_substitution_pair_and_rally_interval(self):
        self.update_match(current_server="B", server_player_id=self.players["B"][0])
        endpoint = f"/api/match/{self.match_id}/libero_swap"
        libero_id = self.libero_ids["A"]

        front_row = self.client.post(
            endpoint,
            json={
                "team_side": "A",
                "action": "in",
                "libero_id": libero_id,
                "replaced_player_id": self.players["A"][1],
            },
        )
        self.assertEqual(front_row.status_code, 400)

        entry = self.client.post(
            endpoint,
            json={
                "team_side": "A",
                "action": "in",
                "libero_id": libero_id,
                "replaced_player_id": self.players["A"][4],
            },
        )
        self.assertEqual(entry.status_code, 200)
        self.assertTrue(entry.json["libero_state"]["teams"]["A"]["is_legal"])

        wrong_player = self.client.post(
            endpoint,
            json={
                "team_side": "A",
                "action": "out",
                "libero_id": libero_id,
                "replaced_player_id": self.players["A"][5],
            },
        )
        self.assertEqual(wrong_player.status_code, 409)

        before_rally = self.client.post(
            endpoint,
            json={
                "team_side": "A",
                "action": "out",
                "libero_id": libero_id,
                "replaced_player_id": self.players["A"][4],
            },
        )
        self.assertEqual(before_rally.status_code, 409)
        self.assertIn("回合", before_rally.json["error"])

        rally = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "b", "action": "increment"},
        )
        self.assertEqual(rally.status_code, 200)
        self.assertEqual(rally.json["rally_count"], 1)

        return_to_court = self.client.post(
            endpoint,
            json={
                "team_side": "A",
                "action": "out",
                "libero_id": libero_id,
                "replaced_player_id": self.players["A"][4],
            },
        )
        self.assertEqual(return_to_court.status_code, 200)
        self.assertIsNone(return_to_court.json["libero_state"]["teams"]["A"]["on_court"])

    def test_win_probability_is_bounded_symmetric_and_monotonic(self):
        probability = self.app_module.calculate_win_probability

        tied_serving_a = probability(20, 20, "A")
        tied_serving_b = probability(20, 20, "B")
        self.assertEqual(tied_serving_a["a"], tied_serving_b["b"])
        self.assertEqual(tied_serving_a["b"], tied_serving_b["a"])

        team_a_leads = probability(30, 20, "A")
        team_b_leads = probability(20, 30, "A")
        self.assertGreater(team_a_leads["a"], team_a_leads["b"])
        self.assertGreater(team_b_leads["b"], team_b_leads["a"])
        self.assertGreater(probability(30, 20, "A")["a"], probability(25, 20, "A")["a"])

        for scores in ((0, 0), (10**9, 0), (0, 10**9), (10**9, 10**9)):
            with self.subTest(scores=scores):
                result = probability(*scores, "A")
                self.assertTrue(1 <= result["a"] <= 99)
                self.assertTrue(1 <= result["b"] <= 99)
                self.assertEqual(result["a"] + result["b"], 100)

    def test_score_state_stats_and_history_apis_return_valid_json(self):
        player_id = self.players["A"][0]
        score = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "a", "action": "increment"},
        )
        self.assertEqual(score.status_code, 200)
        self.assertEqual(score.json["score_a"], 1)
        self.assertIn("win_probability", score.json)
        self.assertIn("set_result", score.json)

        service_state = self.client.get(
            f"/api/match/{self.match_id}/service_state"
        )
        self.assertEqual(service_state.status_code, 200)
        self.assertIn("current_server", service_state.json)
        self.assertIn("libero_state", service_state.json)

        player_stats = self.client.get(f"/api/player_stats/{player_id}")
        self.assertEqual(player_stats.status_code, 200)
        self.assertEqual(
            set(player_stats.json["stats"]),
            {"spike_scores", "serve_scores", "block_scores", "defense_saves", "errors", "other_events"},
        )
        self.assertTrue(all(value == 0 for value in player_stats.json["stats"].values()))

        events = self.client.get(f"/api/score_events/{self.match_id}")
        self.assertEqual(events.status_code, 200)
        self.assertEqual(len(events.json["events"]), 1)

        trend = self.client.get(f"/api/match/{self.match_id}/trend")
        self.assertEqual(trend.status_code, 200)
        self.assertGreater(len(trend.json["labels"]), 1)
        self.assertEqual(len(trend.json["labels"]), len(trend.json["team_a"]))
        self.assertEqual(len(trend.json["labels"]), len(trend.json["team_b"]))

        history = self.client.get(f"/history/{self.match_id}")
        self.assertEqual(history.status_code, 200)

    def test_score_decrement_never_produces_negative_score(self):
        zero_score = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "a", "action": "decrement"},
        )
        self.assertEqual(zero_score.status_code, 200)
        self.assertEqual(zero_score.json["score_a"], 0)

        self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "a", "action": "increment"},
        )
        decrement = self.client.post(
            "/api/update_score",
            json={"match_id": self.match_id, "team": "a", "action": "decrement"},
        )
        self.assertEqual(decrement.status_code, 200)
        self.assertEqual(decrement.json["score_a"], 0)


if __name__ == "__main__":
    unittest.main()
