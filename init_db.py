from contextlib import contextmanager
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("database.db")

RULE_SEEDS = (
    (
        "发球",
        "发球区与发球顺序",
        "发球队员必须在发球区内完成击球，并按照记录表上的轮转顺序发球。",
    ),
    (
        "轮转",
        "得分后的轮转",
        "接发球队赢得发球权后，队员按顺时针方向轮转一个位置。",
    ),
    (
        "触网",
        "比赛中的触网判定",
        "队员在击球动作中触及两标志杆之间的球网，通常会被判为犯规。",
    ),
    (
        "得分",
        "每球得分制",
        "每个回合结束后，获胜一方得一分；接发方赢得回合时，同时获得下一次发球权。",
    ),
    (
        "局分",
        "普通局的胜法",
        "除决胜局外，先得25分且领先至少2分的一队赢得该局；24平后继续比赛，直到一队领先2分。",
    ),
    (
        "局分",
        "决胜局的胜法",
        "第五局先得15分并领先至少2分的一队获胜；14平后继续比赛，直到一队领先2分。",
    ),
    (
        "比赛制度",
        "比赛获胜条件",
        "排球比赛采用五局三胜制，先赢得3局的一队赢得整场比赛。",
    ),
    (
        "阵容",
        "场上人数与排位",
        "每队由6名队员组成场上阵容，按轮转位置分为3名前排队员和3名后排队员。",
    ),
    (
        "轮转",
        "轮转方向",
        "接发球队获得发球权后，队员须按顺时针方向轮转一个位置，再由轮到的一号位队员发球。",
    ),
    (
        "轮转",
        "轮转次序",
        "队员须按记录在首发阵容中的轮转顺序发球和站位；发球击球瞬间站位不符合顺序会构成位置或轮转犯规。",
    ),
    (
        "发球",
        "发球位置与脚步",
        "发球击球瞬间，发球员不得踩端线或场区，须在发球区内完成击球；击球后可以进入场内。",
    ),
    (
        "发球",
        "发球时限",
        "第一裁判鸣哨后，发球员须在8秒内击球发球。",
    ),
    (
        "发球",
        "不得掩护发球",
        "发球队员不得通过个人或集体遮挡，使对方看不清发球击球动作或球的飞行路线。",
    ),
    (
        "击球",
        "每队击球次数",
        "每队最多触球3次将球回击过网；拦网触球不计入这3次。",
    ),
    (
        "击球",
        "连续击球",
        "通常同一队员不得连续击球两次；拦网后的第一次击球以及规则规定的球队第一次触球情形除外。",
    ),
    (
        "击球",
        "合法触球",
        "球可以触及身体任何部位，但必须弹击，不得接住或抛掷。",
    ),
    (
        "击球",
        "四次击球犯规",
        "一队在回击过网前触球4次构成犯规，拦网触球不计入球队击球次数。",
    ),
    (
        "界内外判定",
        "界内球与压线球",
        "球触地时，只要球体任何部分接触场内或边线，即判为界内球。",
    ),
    (
        "界内外判定",
        "界外球",
        "球触地部分全部在边线外，或球触及场外物体、天花板、天线及天线外的网等，判为界外球。",
    ),
    (
        "过网",
        "球的过网通道",
        "球通过网的垂直平面时通常须从两天线之间通过；从天线外通过通常判为界外，规则列明的救球情形除外。",
    ),
    (
        "触网",
        "触网判罚范围",
        "队员在两天线之间、处于击球动作期间触网，判为犯规；天线外触碰网柱或网体且未干扰比赛时另行判定。",
    ),
    (
        "拦网",
        "拦网后的击球次数",
        "拦网触球不计作球队一次击球，拦网后球队仍有3次击球机会；拦网队员也可以完成拦网后的第一次击球。",
    ),
    (
        "拦网",
        "后排队员不得完成拦网",
        "后排队员或自由人不得完成拦网，也不得参与完成的集体拦网。",
    ),
    (
        "拦网",
        "不得拦截对方发球",
        "队员不得拦截对方发球。",
    ),
    (
        "自由人",
        "自由人的场上权限",
        "自由人可替换后排队员，但不得发球、拦网或尝试拦网；球完全高于网口时，不得完成进攻击球。",
    ),
    (
        "自由人",
        "自由人替换",
        "自由人替换不计入普通换人次数，次数不限；通常须在两次自由人替换之间完成一个比赛回合。",
    ),
    (
        "暂停",
        "暂停时长与请求时机",
        "暂停须在死球且下一次发球鸣哨前请求。每次暂停通常为30秒，FIVB官方赛事在获批时可调整时长。",
    ),
    (
        "换人",
        "普通换人规则",
        "首发队员每局可离场一次，并可回到原首发位置一次；替补队员每局只能替换一名首发队员，并只能由该名队员替回。",
    ),
    (
        "进攻",
        "后排队员进攻限制",
        "后排队员可在前场完成进攻，但触球时球不得完全高于网口；从进攻线后起跳进攻时，击球后可以落入前场。",
    ),
    (
        "进攻",
        "自由人上手传球后的进攻限制",
        "自由人在前场区用上手手指传球后，队友不得在球完全高于网口时完成进攻击球；自由人在前场区外完成该传球时不受此限制。",
    ),
)


def _ensure_column(connection, table_name, column_name, column_definition):
    existing_columns = {
        row[1] for row in connection.execute(f"PRAGMA table_info({table_name})")
    }
    if column_name not in existing_columns:
        connection.execute(
            f"ALTER TABLE {table_name} ADD COLUMN {column_definition}"
        )


@contextmanager
def _managed_connection(database_path):
    connection = sqlite3.connect(database_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def ensure_default_match(connection):
    """Create the first match once two teams are available."""
    match_count = connection.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
    team_ids = connection.execute(
        "SELECT id FROM teams ORDER BY id LIMIT 2"
    ).fetchall()
    if match_count == 0 and len(team_ids) == 2:
        connection.execute(
            """
            INSERT INTO matches (team_a_id, team_b_id, score_a, score_b)
            VALUES (?, ?, 0, 0)
            """,
            (team_ids[0][0], team_ids[1][0]),
        )


def initialize_database(database_path=DATABASE_PATH):
    """Create the schema and migrate an existing database in place."""
    with _managed_connection(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY,
                team_id INTEGER,
                name TEXT,
                number INTEGER,
                position TEXT,
                is_bench BOOLEAN NOT NULL DEFAULT 0,
                FOREIGN KEY (team_id) REFERENCES teams(id)
            );

            CREATE TABLE IF NOT EXISTS coaches (
                id INTEGER PRIMARY KEY,
                team_id INTEGER,
                name TEXT,
                FOREIGN KEY (team_id) REFERENCES teams(id)
            );

            CREATE TABLE IF NOT EXISTS rules (
                id INTEGER PRIMARY KEY,
                category TEXT,
                title TEXT,
                content TEXT
            );

            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY,
                team_a_id INTEGER,
                team_b_id INTEGER,
                score_a INTEGER DEFAULT 0,
                score_b INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS score_events (
                id INTEGER PRIMARY KEY,
                match_id INTEGER,
                team TEXT,
                event_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                player_id INTEGER,
                server_player_id INTEGER,
                service_round INTEGER,
                is_exit_score BOOLEAN NOT NULL DEFAULT 0,
                FOREIGN KEY (match_id) REFERENCES matches(id),
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL,
                FOREIGN KEY (server_player_id) REFERENCES players(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS match_lineups (
                id INTEGER PRIMARY KEY,
                match_id INTEGER NOT NULL,
                team_side TEXT NOT NULL CHECK (team_side IN ('A', 'B')),
                position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 6),
                player_id INTEGER,
                is_libero BOOLEAN NOT NULL DEFAULT 0,
                UNIQUE (match_id, team_side, position),
                UNIQUE (match_id, team_side, player_id),
                FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS libero_events (
                id INTEGER PRIMARY KEY,
                match_id INTEGER NOT NULL,
                team_side TEXT NOT NULL CHECK (team_side IN ('A', 'B')),
                set_number INTEGER NOT NULL,
                libero_id INTEGER,
                replaced_player_id INTEGER,
                action TEXT NOT NULL CHECK (action IN ('in', 'out')),
                rally_number INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE,
                FOREIGN KEY (libero_id) REFERENCES players(id) ON DELETE SET NULL,
                FOREIGN KEY (replaced_player_id) REFERENCES players(id) ON DELETE SET NULL
            );
            """
        )

        # CREATE TABLE IF NOT EXISTS does not add columns to a database created
        # by an older version. Keep these additive migrations in sync with the
        # fields used by app.py and seed_data.py.
        _ensure_column(
            connection,
            "teams",
            "name",
            "name TEXT",
        )
        _ensure_column(
            connection,
            "players",
            "team_id",
            "team_id INTEGER REFERENCES teams(id)",
        )
        _ensure_column(connection, "players", "name", "name TEXT")
        _ensure_column(connection, "players", "number", "number INTEGER")
        _ensure_column(connection, "players", "position", "position TEXT")
        _ensure_column(
            connection,
            "players",
            "is_libero",
            "is_libero BOOLEAN NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "players",
            "is_captain",
            "is_captain BOOLEAN NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "players",
            "is_bench",
            "is_bench BOOLEAN NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "coaches",
            "team_id",
            "team_id INTEGER REFERENCES teams(id)",
        )
        _ensure_column(connection, "coaches", "name", "name TEXT")
        _ensure_column(connection, "rules", "category", "category TEXT")
        _ensure_column(connection, "rules", "title", "title TEXT")
        _ensure_column(connection, "rules", "content", "content TEXT")
        _ensure_column(
            connection,
            "matches",
            "team_a_id",
            "team_a_id INTEGER",
        )
        _ensure_column(
            connection,
            "matches",
            "team_b_id",
            "team_b_id INTEGER",
        )
        _ensure_column(
            connection,
            "matches",
            "score_a",
            "score_a INTEGER DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "score_b",
            "score_b INTEGER DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "sets_a",
            "sets_a INTEGER DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "sets_b",
            "sets_b INTEGER DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "current_set",
            "current_set INTEGER DEFAULT 1",
        )
        _ensure_column(
            connection,
            "matches",
            "status",
            "status TEXT DEFAULT 'setup'",
        )
        _ensure_column(
            connection,
            "matches",
            "current_server",
            "current_server TEXT DEFAULT 'A'",
        )
        _ensure_column(
            connection,
            "matches",
            "server_player_id",
            "server_player_id INTEGER REFERENCES players(id) ON DELETE SET NULL",
        )
        _ensure_column(
            connection,
            "matches",
            "server_position",
            "server_position INTEGER NOT NULL DEFAULT 1",
        )
        _ensure_column(
            connection,
            "matches",
            "service_streak",
            "service_streak INTEGER NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "last_exit_score_a",
            "last_exit_score_a INTEGER",
        )
        _ensure_column(
            connection,
            "matches",
            "last_exit_score_b",
            "last_exit_score_b INTEGER",
        )
        _ensure_column(
            connection,
            "matches",
            "rotation_count_a",
            "rotation_count_a INTEGER NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "rotation_count_b",
            "rotation_count_b INTEGER NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "lineup_locked",
            "lineup_locked BOOLEAN NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "rally_count",
            "rally_count INTEGER NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "timer_seconds",
            "timer_seconds INTEGER DEFAULT 0",
        )
        _ensure_column(
            connection,
            "matches",
            "created_at",
            "created_at TIMESTAMP",
        )
        _ensure_column(
            connection,
            "score_events",
            "match_id",
            "match_id INTEGER REFERENCES matches(id) ON DELETE CASCADE",
        )
        _ensure_column(connection, "score_events", "team", "team TEXT")
        _ensure_column(
            connection,
            "score_events",
            "event_type",
            "event_type TEXT",
        )
        _ensure_column(
            connection,
            "score_events",
            "created_at",
            "created_at TIMESTAMP",
        )
        _ensure_column(
            connection,
            "score_events",
            "player_id",
            "player_id INTEGER REFERENCES players(id) ON DELETE SET NULL",
        )
        _ensure_column(
            connection,
            "score_events",
            "server_player_id",
            "server_player_id INTEGER REFERENCES players(id) ON DELETE SET NULL",
        )
        _ensure_column(
            connection,
            "score_events",
            "service_round",
            "service_round INTEGER",
        )
        _ensure_column(
            connection,
            "score_events",
            "is_exit_score",
            "is_exit_score BOOLEAN NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "match_lineups",
            "match_id",
            "match_id INTEGER REFERENCES matches(id) ON DELETE CASCADE",
        )
        _ensure_column(
            connection,
            "match_lineups",
            "team_side",
            "team_side TEXT",
        )
        _ensure_column(
            connection,
            "match_lineups",
            "position",
            "position INTEGER",
        )
        _ensure_column(
            connection,
            "match_lineups",
            "player_id",
            "player_id INTEGER REFERENCES players(id) ON DELETE SET NULL",
        )
        _ensure_column(
            connection,
            "match_lineups",
            "is_libero",
            "is_libero BOOLEAN NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "libero_events",
            "match_id",
            "match_id INTEGER REFERENCES matches(id) ON DELETE CASCADE",
        )
        _ensure_column(
            connection,
            "libero_events",
            "team_side",
            "team_side TEXT",
        )
        _ensure_column(
            connection,
            "libero_events",
            "set_number",
            "set_number INTEGER NOT NULL DEFAULT 1",
        )
        _ensure_column(
            connection,
            "libero_events",
            "libero_id",
            "libero_id INTEGER REFERENCES players(id) ON DELETE SET NULL",
        )
        _ensure_column(
            connection,
            "libero_events",
            "replaced_player_id",
            "replaced_player_id INTEGER REFERENCES players(id) ON DELETE SET NULL",
        )
        _ensure_column(
            connection,
            "libero_events",
            "action",
            "action TEXT NOT NULL DEFAULT 'in'",
        )
        _ensure_column(
            connection,
            "libero_events",
            "rally_number",
            "rally_number INTEGER NOT NULL DEFAULT 0",
        )
        _ensure_column(
            connection,
            "libero_events",
            "created_at",
            "created_at TIMESTAMP",
        )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_players_team_id ON players(team_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_coaches_team_id ON coaches(team_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_matches_team_a_id ON matches(team_a_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_matches_team_b_id ON matches(team_b_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_matches_status_id ON matches(status, id DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_matches_created_at_id ON matches(created_at, id)"
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_score_events_player_event
            ON score_events (player_id, event_type)
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_score_events_match_id ON score_events(match_id)"
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_score_events_match_history
            ON score_events (match_id, created_at, id)
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_libero_events_match_id ON libero_events(match_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_match_lineups_match_id ON match_lineups(match_id)"
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_match_lineups_match_side
            ON match_lineups (match_id, team_side, position)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_libero_events_match_team_set
            ON libero_events (match_id, team_side, set_number, id)
            """
        )

        connection.execute(
            """
            UPDATE matches
            SET created_at = COALESCE(
                (
                    SELECT MIN(score_events.created_at)
                    FROM score_events
                    WHERE score_events.match_id = matches.id
                ),
                CURRENT_TIMESTAMP
            )
            WHERE created_at IS NULL
            """
        )
        connection.execute(
            "UPDATE score_events SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
        )
        connection.execute(
            "UPDATE libero_events SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
        )
        connection.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_matches_created_at
            AFTER INSERT ON matches
            FOR EACH ROW
            WHEN NEW.created_at IS NULL
            BEGIN
                UPDATE matches
                SET created_at = CURRENT_TIMESTAMP
                WHERE id = NEW.id;
            END
            """
        )
        connection.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_score_events_created_at
            AFTER INSERT ON score_events
            FOR EACH ROW
            WHEN NEW.created_at IS NULL
            BEGIN
                UPDATE score_events
                SET created_at = CURRENT_TIMESTAMP
                WHERE id = NEW.id;
            END
            """
        )
        connection.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_libero_events_created_at
            AFTER INSERT ON libero_events
            FOR EACH ROW
            WHEN NEW.created_at IS NULL
            BEGIN
                UPDATE libero_events
                SET created_at = CURRENT_TIMESTAMP
                WHERE id = NEW.id;
            END
            """
        )

        existing_rule_keys = {
            (row[0], row[1])
            for row in connection.execute(
                "SELECT category, title FROM rules"
            ).fetchall()
        }
        rules_to_add = []
        for rule in RULE_SEEDS:
            rule_key = (rule[0], rule[1])
            if rule_key not in existing_rule_keys:
                rules_to_add.append(rule)
                existing_rule_keys.add(rule_key)

        if rules_to_add:
            connection.executemany(
                """
                INSERT INTO rules (category, title, content)
                VALUES (?, ?, ?)
                """,
                rules_to_add,
            )

        ensure_default_match(connection)


if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized at {DATABASE_PATH}")
