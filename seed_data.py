import random
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("database.db")
RANDOM_SEED = 20261217
TEAM_NAMES = (
    "Falcons (Radar Demo)",
    "Spikers (Radar Demo)",
    "Wolves (Radar Demo)",
    "Titans (Radar Demo)",
    "Eagles (Radar Demo)",
)

FIRST_NAMES = (
    "Maya",
    "Ava",
    "Taylor",
    "Jordan",
    "Riley",
    "Emma",
    "Chloe",
    "Leah",
    "Nora",
    "Zoey",
    "Sophia",
    "Grace",
)
LAST_NAMES = (
    "Chen",
    "Brooks",
    "Reed",
    "Patel",
    "Morgan",
    "Carter",
    "Kim",
    "Bennett",
    "Foster",
    "Rivera",
    "Hayes",
    "Collins",
)

ROSTER = (
    ("Outside Hitter", False, True),
    ("Outside Hitter", False, False),
    ("Outside Hitter", True, False),
    ("Middle Blocker", False, False),
    ("Middle Blocker", False, False),
    ("Middle Blocker", True, False),
    ("Setter", False, False),
    ("Setter", True, False),
    ("Opposite", False, False),
    ("Opposite", True, False),
    ("Libero", True, False),
    ("Libero", True, False),
)

EVENT_TYPES = (
    "spike_score",
    "serve_score",
    "block_score",
    "defense_save",
    "error",
)

POSITION_WEIGHTS = {
    "Outside Hitter": {
        "spike_score": 5,
        "serve_score": 2,
        "block_score": 2,
        "defense_save": 3,
        "error": 1,
    },
    "Middle Blocker": {
        "spike_score": 2,
        "serve_score": 2,
        "block_score": 5,
        "defense_save": 2,
        "error": 1,
    },
    "Setter": {
        "spike_score": 1,
        "serve_score": 2,
        "block_score": 1,
        "defense_save": 5,
        "error": 2,
    },
    "Opposite": {
        "spike_score": 6,
        "serve_score": 2,
        "block_score": 2,
        "defense_save": 2,
        "error": 1,
    },
    "Libero": {
        "spike_score": 1,
        "serve_score": 1,
        "block_score": 1,
        "defense_save": 7,
        "error": 2,
    },
}

MATCHUPS = (
    (0, 1, 3, 1, 25, 21, 4),
    (1, 2, 3, 2, 15, 13, 5),
    (3, 4, 3, 0, 25, 19, 3),
    (2, 0, 1, 3, 18, 25, 4),
)


def require_schema(connection):
    required_columns = {
        "teams": {"id", "name"},
        "coaches": {"id", "team_id", "name"},
        "players": {
            "id",
            "team_id",
            "name",
            "number",
            "position",
            "is_libero",
            "is_captain",
            "is_bench",
        },
        "matches": {
            "id",
            "team_a_id",
            "team_b_id",
            "score_a",
            "score_b",
            "sets_a",
            "sets_b",
            "current_set",
            "status",
            "current_server",
            "server_player_id",
            "timer_seconds",
            "lineup_locked",
        },
        "score_events": {
            "id",
            "match_id",
            "team",
            "event_type",
            "created_at",
            "player_id",
            "server_player_id",
            "service_round",
            "is_exit_score",
        },
        "match_lineups": {
            "id",
            "match_id",
            "team_side",
            "position",
            "player_id",
            "is_libero",
        },
        "libero_events": {
            "id",
            "match_id",
            "team_side",
            "set_number",
            "libero_id",
            "replaced_player_id",
            "action",
            "rally_number",
            "created_at",
        },
    }

    for table_name, expected_columns in required_columns.items():
        actual_columns = {
            row[1]
            for row in connection.execute(f"PRAGMA table_info({table_name})")
        }
        missing_columns = expected_columns - actual_columns
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise RuntimeError(
                f"database.db is missing {table_name} columns: {missing}. "
                "Run python init_db.py first."
            )


def clear_previous_seed(connection):
    placeholders = ", ".join("?" for _ in TEAM_NAMES)
    team_ids = [
        row[0]
        for row in connection.execute(
            f"SELECT id FROM teams WHERE name IN ({placeholders})",
            TEAM_NAMES,
        )
    ]
    if not team_ids:
        return

    id_placeholders = ", ".join("?" for _ in team_ids)
    match_ids = [
        row[0]
        for row in connection.execute(
            f"""
            SELECT id FROM matches
            WHERE team_a_id IN ({id_placeholders})
               OR team_b_id IN ({id_placeholders})
            """,
            (*team_ids, *team_ids),
        )
    ]
    player_ids = [
        row[0]
        for row in connection.execute(
            f"SELECT id FROM players WHERE team_id IN ({id_placeholders})",
            team_ids,
        )
    ]

    if match_ids:
        match_placeholders = ", ".join("?" for _ in match_ids)
        connection.execute(
            f"DELETE FROM score_events WHERE match_id IN ({match_placeholders})",
            match_ids,
        )
        connection.execute(
            f"DELETE FROM match_lineups WHERE match_id IN ({match_placeholders})",
            match_ids,
        )
        connection.execute(
            f"DELETE FROM libero_events WHERE match_id IN ({match_placeholders})",
            match_ids,
        )

    if player_ids:
        player_placeholders = ", ".join("?" for _ in player_ids)
        connection.execute(
            f"""
            UPDATE score_events
            SET player_id = NULL
            WHERE player_id IN ({player_placeholders})
            """,
            player_ids,
        )
        connection.execute(
            f"""
            UPDATE matches
            SET server_player_id = NULL
            WHERE server_player_id IN ({player_placeholders})
            """,
            player_ids,
        )
        connection.execute(
            f"""
            UPDATE score_events
            SET server_player_id = NULL
            WHERE server_player_id IN ({player_placeholders})
            """,
            player_ids,
        )
        connection.execute(
            f"""
            UPDATE match_lineups
            SET player_id = NULL
            WHERE player_id IN ({player_placeholders})
            """,
            player_ids,
        )
        connection.execute(
            f"""
            UPDATE libero_events
            SET libero_id = CASE
                    WHEN libero_id IN ({player_placeholders}) THEN NULL
                    ELSE libero_id
                END,
                replaced_player_id = CASE
                    WHEN replaced_player_id IN ({player_placeholders}) THEN NULL
                    ELSE replaced_player_id
                END
            WHERE libero_id IN ({player_placeholders})
               OR replaced_player_id IN ({player_placeholders})
            """,
            (*player_ids, *player_ids, *player_ids, *player_ids),
        )

    connection.execute(
        f"DELETE FROM matches WHERE team_a_id IN ({id_placeholders}) OR team_b_id IN ({id_placeholders})",
        (*team_ids, *team_ids),
    )
    connection.execute(
        f"DELETE FROM players WHERE team_id IN ({id_placeholders})", team_ids
    )
    connection.execute(
        f"DELETE FROM coaches WHERE team_id IN ({id_placeholders})", team_ids
    )
    connection.execute(
        f"DELETE FROM teams WHERE id IN ({id_placeholders})", team_ids
    )


def create_rosters(connection, team_ids):
    first_names = FIRST_NAMES
    last_names = LAST_NAMES
    team_players = {}

    for team_index, team_name in enumerate(TEAM_NAMES):
        team_id = team_ids[team_name]
        coach_name = f"{team_name.removesuffix(' (Radar Demo)')} Coach"
        connection.execute(
            "INSERT INTO coaches (team_id, name) VALUES (?, ?)",
            (team_id, coach_name),
        )

        players = []
        for player_index, (position, is_bench, is_captain) in enumerate(ROSTER):
            last_name_index = (player_index + team_index * 2) % len(last_names)
            name = f"{first_names[player_index]} {last_names[last_name_index]}"
            is_libero = position == "Libero"
            cursor = connection.execute(
                """
                INSERT INTO players (
                    team_id, name, number, position, is_libero, is_captain, is_bench
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    team_id,
                    name,
                    player_index + 1,
                    position,
                    int(is_libero),
                    int(is_captain),
                    int(is_bench),
                ),
            )
            players.append(
                {
                    "id": cursor.lastrowid,
                    "position": position,
                    "number": player_index + 1,
                    "is_bench": is_bench,
                    "is_libero": is_libero,
                }
            )
        team_players[team_id] = players

    return team_players


def create_matches(connection, team_ids):
    match_ids = []
    for (
        team_a_index,
        team_b_index,
        sets_a,
        sets_b,
        score_a,
        score_b,
        current_set,
    ) in MATCHUPS:
        cursor = connection.execute(
            """
            INSERT INTO matches (
                team_a_id,
                team_b_id,
                score_a,
                score_b,
                sets_a,
                sets_b,
                current_set,
                status,
                current_server,
                timer_seconds,
                lineup_locked
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                team_ids[TEAM_NAMES[team_a_index]],
                team_ids[TEAM_NAMES[team_b_index]],
                score_a,
                score_b,
                sets_a,
                sets_b,
                current_set,
                "finished",
                "A",
                0,
                1,
            ),
        )
        match_ids.append(
            (
                cursor.lastrowid,
                team_ids[TEAM_NAMES[team_a_index]],
                team_ids[TEAM_NAMES[team_b_index]],
            )
        )
    return match_ids


def create_match_lineups(connection, match_ids, team_players):
    lineup_count = 0
    for match_id, team_a_id, team_b_id in match_ids:
        for team_side, team_id in (("A", team_a_id), ("B", team_b_id)):
            starters = [
                player
                for player in team_players[team_id]
                if not player["is_bench"] and not player["is_libero"]
            ]
            connection.executemany(
                """
                INSERT INTO match_lineups (
                    match_id, team_side, position, player_id, is_libero
                )
                VALUES (?, ?, ?, ?, 0)
                """,
                (
                    (match_id, team_side, position, player["id"])
                    for position, player in enumerate(starters, start=1)
                ),
            )
            lineup_count += len(starters)
    return lineup_count


def create_libero_events(connection, match_ids, team_players):
    libero_event_rows = []
    for match_id, team_a_id, team_b_id in match_ids:
        for team_index, (team_side, team_id) in enumerate(
            (("A", team_a_id), ("B", team_b_id))
        ):
            players = team_players[team_id]
            libero = next(player for player in players if player["is_libero"])
            replaced_player = next(
                player
                for player in players
                if player["position"] == "Outside Hitter" and not player["is_bench"]
            )
            set_number = team_index + 1
            libero_event_rows.extend(
                (
                    (
                        match_id,
                        team_side,
                        set_number,
                        libero["id"],
                        replaced_player["id"],
                        "in",
                        8,
                    ),
                    (
                        match_id,
                        team_side,
                        set_number,
                        libero["id"],
                        replaced_player["id"],
                        "out",
                        15,
                    ),
                )
            )

    connection.executemany(
        """
        INSERT INTO libero_events (
            match_id,
            team_side,
            set_number,
            libero_id,
            replaced_player_id,
            action,
            rally_number
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        libero_event_rows,
    )
    return len(libero_event_rows)


def create_score_events(connection, match_ids, team_players, randomizer):
    event_rows = []
    event_type_weights = (30, 18, 18, 24, 10)

    for match_id, team_a_id, team_b_id in match_ids:
        for team_id in (team_a_id, team_b_id):
            players = team_players[team_id]
            player_side = "A" if team_id == team_a_id else "B"

            # Give each roster member at least one event in every radar category.
            for player in players:
                for event_type in EVENT_TYPES:
                    event_team = (
                        "B" if player_side == "A" else "A"
                    ) if event_type == "error" else player_side
                    event_rows.append(
                        (match_id, event_team, event_type, player["id"])
                    )

            # Add randomized, position-weighted actions for less uniform player profiles.
            for _ in range(randomizer.randint(24, 36)):
                event_type = randomizer.choices(
                    EVENT_TYPES,
                    weights=event_type_weights,
                    k=1,
                )[0]
                player = randomizer.choices(
                    players,
                    weights=[
                        POSITION_WEIGHTS[player["position"]][event_type]
                        for player in players
                    ],
                    k=1,
                )[0]
                event_team = (
                    "B" if player_side == "A" else "A"
                ) if event_type == "error" else player_side
                event_rows.append(
                    (match_id, event_team, event_type, player["id"])
                )

    randomizer.shuffle(event_rows)
    connection.executemany(
        """
        INSERT INTO score_events (match_id, team, event_type, player_id)
        VALUES (?, ?, ?, ?)
        """,
        event_rows,
    )
    return len(event_rows)


def seed_database():
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"{DATABASE_PATH.name} was not found. Run python init_db.py first."
        )

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        require_schema(connection)
        connection.execute("BEGIN IMMEDIATE")
        clear_previous_seed(connection)

        connection.executemany(
            "INSERT INTO teams (name) VALUES (?)",
            ((team_name,) for team_name in TEAM_NAMES),
        )
        team_ids = {
            row["name"]: row["id"]
            for row in connection.execute(
                "SELECT id, name FROM teams WHERE name IN ("
                + ", ".join("?" for _ in TEAM_NAMES)
                + ")",
                TEAM_NAMES,
            )
        }
        team_players = create_rosters(connection, team_ids)
        match_ids = create_matches(connection, team_ids)
        lineup_count = create_match_lineups(connection, match_ids, team_players)
        libero_event_count = create_libero_events(connection, match_ids, team_players)
        score_event_count = create_score_events(
            connection,
            match_ids,
            team_players,
            random.Random(RANDOM_SEED),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    print(
        "✅ 测试数据填充成功，共生成 "
        f"{len(TEAM_NAMES)} 支球队，{len(TEAM_NAMES) * len(ROSTER)} 名球员，"
        f"{len(match_ids)} 场比赛，{score_event_count} 条得分记录，"
        f"{lineup_count} 条首发阵容，{libero_event_count} 条自由人记录。"
        "重复运行会先替换同名演示球队及其数据。"
    )


if __name__ == "__main__":
    seed_database()
