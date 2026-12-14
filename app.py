import os
import sqlite3
from collections import defaultdict, deque
from math import exp
from pathlib import Path
from threading import RLock

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    jsonify,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from init_db import DATABASE_PATH, ensure_default_match, initialize_database


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "FLASK_SECRET_KEY",
    "volleyballmaster-local-development-key",
)
RULES_DIRECTORY = Path(__file__).with_name("rules")
RULES_PDF_FILENAME = "FIVB-Volleyball_Rules2025_2028-EN-v05.pdf"
UNDO_HISTORY_LIMIT = 50
_score_undo_stacks = defaultdict(lambda: deque(maxlen=UNDO_HISTORY_LIMIT))
_score_undo_lock = RLock()
_rule_search_cache = []
_rule_search_index = {}
initialize_database(DATABASE_PATH)


def get_db_connection():
    """Open a SQLite connection with row access and foreign-key checks enabled."""
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@app.route("/sw.js")
def service_worker():
    response = send_from_directory(
        app.static_folder,
        "sw.js",
        mimetype="application/javascript",
        max_age=0,
    )
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


def calculate_win_probability(score_a, score_b, current_server):
    """Estimate set win probability with a small advantage for the server."""
    score_margin = score_a - score_b
    server_adjustment = 0.16 if current_server == "A" else -0.16
    log_odds = max(-60, min(60, score_margin * 0.12 + server_adjustment))
    red_probability = 1 / (1 + exp(-log_odds))
    red_percent = max(1, min(99, round(red_probability * 100)))
    return {"a": red_percent, "b": 100 - red_percent}


def snapshot_match_state(match):
    return {
        "score_a": match["score_a"] or 0,
        "score_b": match["score_b"] or 0,
        "current_server": match["current_server"] or "A",
        "server_player_id": match["server_player_id"],
        "server_position": match["server_position"] or 1,
        "service_streak": match["service_streak"] or 0,
        "rotation_count_a": match["rotation_count_a"] or 0,
        "rotation_count_b": match["rotation_count_b"] or 0,
        "last_exit_score_a": match["last_exit_score_a"],
        "last_exit_score_b": match["last_exit_score_b"],
        "sets_a": match["sets_a"] or 0,
        "sets_b": match["sets_b"] or 0,
        "current_set": match["current_set"] or 1,
        "status": match["status"] or "setup",
    }


def service_round_for_side(match, side):
    rotation_count = match[f"rotation_count_{side.lower()}"] or 0
    return rotation_count % 6 + 1


def starting_server_for_side(connection, match_id, side, rotation_count=0):
    starting_position = rotation_count % 6 + 1
    return connection.execute(
        """
        SELECT match_lineups.player_id
        FROM match_lineups
        WHERE match_lineups.match_id = ?
          AND match_lineups.team_side = ?
          AND match_lineups.position = ?
        """,
        (match_id, side, starting_position),
    ).fetchone()


def build_service_state(connection, match):
    current_server = match["current_server"] or "A"
    service_round = service_round_for_side(match, current_server)
    rotation_counts = {
        "A": match["rotation_count_a"] or 0,
        "B": match["rotation_count_b"] or 0,
    }
    exit_scores = {
        "A": match["last_exit_score_a"],
        "B": match["last_exit_score_b"],
    }
    team_ids = (match["team_a_id"], match["team_b_id"])
    team_names = {
        row["id"]: row["name"]
        for row in connection.execute(
            "SELECT id, name FROM teams WHERE id IN (?, ?)",
            team_ids,
        ).fetchall()
    }
    lineup_rows = connection.execute(
        """
        SELECT
            match_lineups.team_side,
            match_lineups.position AS starting_position,
            match_lineups.player_id,
            match_lineups.is_libero,
            players.name,
            players.number
        FROM match_lineups
        LEFT JOIN players ON players.id = match_lineups.player_id
        WHERE match_lineups.match_id = ?
        ORDER BY match_lineups.team_side, match_lineups.position
        """,
        (match["id"],),
    ).fetchall()
    lineups = {"A": {}, "B": {}}
    for row in lineup_rows:
        lineups[row["team_side"]][row["starting_position"]] = row

    server_player = None
    server_player_id = match["server_player_id"]
    if server_player_id is not None:
        server_player = connection.execute(
            "SELECT id, team_id, name, number FROM players WHERE id = ?",
            (server_player_id,),
        ).fetchone()

    warnings = []
    lineup_locked = bool(match["lineup_locked"])
    if not lineup_locked:
        warnings.append("未锁定首发阵容，发球人和位置核对不可用。")
    elif any(len(lineups[side]) != 6 for side in ("A", "B")):
        warnings.append("首发阵容快照不完整，无法核对发球轮次。")
    else:
        expected_server = lineups[current_server].get(service_round)
        if expected_server is None or expected_server["player_id"] is None:
            warnings.append("当前轮次的 1 号位球员缺失，请核对首发阵容。")
        elif server_player_id != expected_server["player_id"]:
            expected_number = expected_server["number"]
            expected_name = expected_server["name"] or "未命名球员"
            number_label = f"#{expected_number}" if expected_number is not None else "球员"
            warnings.append(
                f"当前发球人应为 {number_label} {expected_name}，请确认是否已轮转。"
            )

        if match["server_position"] != 1 or match["server_position"] not in {1, 5, 6}:
            warnings.append("当前发球位置应为后排 1 号位，请核对轮转站位。")

        front_row_positions = {2, 3, 4}
        for side in ("A", "B"):
            current_positions = {
                (starting_position - 1 - rotation_counts[side]) % 6 + 1
                for starting_position in lineups[side]
            }
            front_row_count = len(current_positions & front_row_positions)
            back_row_count = len(current_positions & {1, 5, 6})
            if current_positions != set(range(1, 7)) or front_row_count != 3 or back_row_count != 3:
                warnings.append("前排与后排站位关系异常，请核对轮转位置。")
                break

    rounds = []
    for side in ("A", "B"):
        for starting_position in range(1, 7):
            player = lineups[side].get(starting_position)
            current_position = (
                (starting_position - 1 - rotation_counts[side]) % 6 + 1
                if player is not None
                else None
            )
            rounds.append(
                {
                    "team_side": side,
                    "team_name": team_names.get(team_ids[0 if side == "A" else 1]),
                    "service_round": starting_position,
                    "current_position": current_position,
                    "player_id": player["player_id"] if player is not None else None,
                    "player_name": player["name"] if player is not None else None,
                    "player_number": player["number"] if player is not None else None,
                    "is_libero": bool(player["is_libero"]) if player is not None else False,
                    "service_streak": (
                        match["service_streak"] or 0
                        if side == current_server and player is not None
                        and player["player_id"] == server_player_id
                        else 0
                    ),
                    "exit_score": exit_scores[side],
                    "is_current_server": (
                        side == current_server
                        and player is not None
                        and player["player_id"] == server_player_id
                    ),
                }
            )

    return {
        "match_id": match["id"],
        "current_server": current_server,
        "serving_team_name": team_names.get(
            match["team_a_id"] if current_server == "A" else match["team_b_id"]
        ),
        "server_player_id": server_player_id,
        "server_player_name": server_player["name"] if server_player is not None else None,
        "server_player_number": server_player["number"] if server_player is not None else None,
        "server_position": match["server_position"] or 1,
        "service_round": service_round,
        "service_streak": match["service_streak"] or 0,
        "last_exit_scores": exit_scores,
        "rotation_counts": rotation_counts,
        "lineup_locked": lineup_locked,
        "warning": warnings[0] if warnings else None,
        "warnings": warnings,
        "rounds": rounds if lineup_locked else [],
    }


def can_undo_score(match_id):
    with _score_undo_lock:
        return bool(_score_undo_stacks.get(match_id))


def _rule_search_grams(text):
    grams = set(text)
    grams.update(text[index:index + 2] for index in range(len(text) - 1))
    return grams


def refresh_rule_search_index():
    """Load rule rows and their searchable character grams into memory."""
    global _rule_search_cache, _rule_search_index

    connection = get_db_connection()
    try:
        rows = connection.execute("SELECT * FROM rules ORDER BY id").fetchall()
    finally:
        connection.close()

    index = defaultdict(set)
    cached_rules = []
    for row in rows:
        rule = dict(row)
        cached_rules.append(rule)
        for field in (rule.get("title"), rule.get("content"), rule.get("category")):
            searchable_text = str(field or "").casefold()
            for gram in _rule_search_grams(searchable_text):
                index[gram].add(rule["id"])

    _rule_search_cache = cached_rules
    _rule_search_index = {
        gram: frozenset(rule_ids)
        for gram, rule_ids in index.items()
    }


def find_cached_rules(query):
    normalized_query = query.casefold()
    grams = _rule_search_grams(normalized_query)
    if not grams:
        return []

    candidate_sets = [_rule_search_index.get(gram, frozenset()) for gram in grams]
    if any(not candidates for candidates in candidate_sets):
        return []

    candidate_ids = set.intersection(*(set(candidates) for candidates in candidate_sets))
    return [
        rule
        for rule in _rule_search_cache
        if rule["id"] in candidate_ids
        and any(
            normalized_query in str(rule.get(field) or "").casefold()
            for field in ("title", "content", "category")
        )
    ]


refresh_rule_search_index()


@app.route("/")
def index():
    connection = get_db_connection()
    try:
        match = connection.execute(
            """
            SELECT
                matches.score_a,
                matches.score_b,
                COALESCE(matches.sets_a, 0) AS sets_a,
                COALESCE(matches.sets_b, 0) AS sets_b,
                COALESCE(matches.current_set, 1) AS current_set,
                matches.status,
                COALESCE(team_a.name, 'Team A') AS team_a_name,
                COALESCE(team_b.name, 'Team B') AS team_b_name
            FROM matches
            LEFT JOIN teams AS team_a ON team_a.id = matches.team_a_id
            LEFT JOIN teams AS team_b ON team_b.id = matches.team_b_id
            ORDER BY matches.id
            LIMIT 1
            """
        ).fetchone()
    finally:
        connection.close()

    return render_template("index.html", match=match)


@app.route("/scoreboard")
def scoreboard():
    requested_match_id = request.args.get("match_id", type=int)
    if requested_match_id is not None and requested_match_id < 1:
        requested_match_id = None

    connection = get_db_connection()
    try:
        match = connection.execute(
            """
            SELECT
                matches.id,
                matches.team_a_id,
                matches.team_b_id,
                matches.score_a,
                matches.score_b,
                COALESCE(matches.sets_a, 0) AS sets_a,
                COALESCE(matches.sets_b, 0) AS sets_b,
                COALESCE(matches.current_set, 1) AS current_set,
                matches.timer_seconds,
                matches.current_server,
                matches.server_player_id,
                matches.server_position,
                matches.service_streak,
                matches.last_exit_score_a,
                matches.last_exit_score_b,
                matches.rotation_count_a,
                matches.rotation_count_b,
                matches.lineup_locked,
                matches.status,
                COALESCE(team_a.name, 'Team A') AS team_a_name,
                COALESCE(team_b.name, 'Team B') AS team_b_name
            FROM matches
            LEFT JOIN teams AS team_a ON team_a.id = matches.team_a_id
            LEFT JOIN teams AS team_b ON team_b.id = matches.team_b_id
            WHERE (? IS NULL OR matches.id = ?)
            ORDER BY
                CASE WHEN matches.status IN ('setup', 'live') THEN 0 ELSE 1 END,
                matches.id DESC
            LIMIT 1
            """,
            (requested_match_id, requested_match_id),
        ).fetchone()
    finally:
        connection.close()

    win_probability = (
        calculate_win_probability(
            match["score_a"],
            match["score_b"],
            match["current_server"] or "A",
        )
        if match
        else {"a": 50, "b": 50}
    )
    return render_template(
        "scoreboard.html",
        match=match,
        win_probability=win_probability,
        can_undo=can_undo_score(match["id"]) if match else False,
    )


@app.route("/api/match/<int:match_id>/service_state")
def match_service_state(match_id):
    connection = get_db_connection()
    try:
        match = connection.execute(
            "SELECT * FROM matches WHERE id = ?",
            (match_id,),
        ).fetchone()
        if match is None:
            return jsonify(error="Match not found"), 404
        return jsonify(build_service_state(connection, match))
    finally:
        connection.close()


@app.route("/api/update_score", methods=["POST"])
def update_score():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form
    team = payload.get("team", "")
    action = payload.get("action", "")
    raw_player_id = payload.get("player_id")
    player_event_type = payload.get("event_type")

    try:
        match_id = int(payload.get("match_id", ""))
    except (TypeError, ValueError):
        return jsonify(error="match_id must be an integer"), 400

    if match_id < 1:
        return jsonify(error="match_id must be positive"), 400
    if not isinstance(team, str) or team not in {"a", "b"}:
        return jsonify(error="team must be 'a' or 'b'"), 400
    if not isinstance(action, str) or action not in {"increment", "decrement"}:
        return jsonify(error="action must be 'increment' or 'decrement'"), 400

    player_id = None
    if raw_player_id not in (None, ""):
        if isinstance(raw_player_id, bool):
            return jsonify(error="player_id must be a positive integer"), 400
        try:
            player_id = int(raw_player_id)
        except (TypeError, ValueError, OverflowError):
            return jsonify(error="player_id must be a positive integer"), 400
        if player_id < 1:
            return jsonify(error="player_id must be a positive integer"), 400

    player_event_types = {
        "spike_score",
        "serve_score",
        "block_score",
        "defense_save",
        "error",
    }
    if player_event_type is not None and (
        not isinstance(player_event_type, str)
        or player_event_type not in player_event_types
    ):
        return jsonify(
            error="event_type must be spike_score, serve_score, block_score, defense_save, or error"
        ), 400
    if player_event_type is not None and (player_id is None or action != "increment"):
        return jsonify(error="Player event types require player_id and an increment"), 400
    if player_id is not None and player_event_type is None:
        return jsonify(error="player_id requires an event_type"), 400

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            match = connection.execute(
                """
                SELECT score_a, score_b, current_server, status,
                       team_a_id, team_b_id,
                       sets_a, sets_b, current_set,
                       server_player_id, server_position, service_streak,
                       last_exit_score_a, last_exit_score_b,
                       rotation_count_a, rotation_count_b, lineup_locked,
                       id
                FROM matches
                WHERE id = ?
                """,
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404

            status = match["status"] or "setup"
            if status not in {"setup", "live"}:
                connection.rollback()
                return jsonify(error="This match is not accepting score updates"), 409

            if player_id is not None:
                player = connection.execute(
                    "SELECT id, team_id FROM players WHERE id = ?",
                    (player_id,),
                ).fetchone()
                if player is None:
                    connection.rollback()
                    return jsonify(error="Player not found"), 404
                expected_team_id = match["team_a_id"] if team == "a" else match["team_b_id"]
                if player_event_type == "error":
                    expected_team_id = match["team_b_id"] if team == "a" else match["team_a_id"]
                if player["team_id"] != expected_team_id:
                    connection.rollback()
                    return jsonify(error="Player does not belong to the team for this event"), 400

            previous_state = snapshot_match_state(match)
            score_a = previous_state["score_a"]
            score_b = previous_state["score_b"]
            current_server = previous_state["current_server"]
            server_player_id = previous_state["server_player_id"]
            server_position = previous_state["server_position"]
            service_streak = previous_state["service_streak"]
            rotation_count_a = previous_state["rotation_count_a"]
            rotation_count_b = previous_state["rotation_count_b"]
            last_exit_score_a = previous_state["last_exit_score_a"]
            last_exit_score_b = previous_state["last_exit_score_b"]
            event_server_player_id = server_player_id
            event_service_round = service_round_for_side(match, current_server)
            is_exit_score = False
            position_warning = build_service_state(connection, match)["warning"]
            event_type = None
            event_team = team.upper()
            tech_timeout = False

            if action == "increment":
                scoring_side = team.upper()
                if team == "a":
                    score_a += 1
                    scoring_team_score = score_a
                else:
                    score_b += 1
                    scoring_team_score = score_b
                is_exit_score = scoring_side != current_server
                if is_exit_score:
                    if current_server == "A":
                        last_exit_score_a = previous_state["score_a"]
                        rotation_count_b = (rotation_count_b + 1) % 6
                        next_rotation_count = rotation_count_b
                    else:
                        last_exit_score_b = previous_state["score_b"]
                        rotation_count_a = (rotation_count_a + 1) % 6
                        next_rotation_count = rotation_count_a
                    next_server = starting_server_for_side(
                        connection,
                        match_id,
                        scoring_side,
                        next_rotation_count,
                    )
                    server_player_id = next_server["player_id"] if next_server else None
                    server_position = 1
                    service_streak = 0
                    current_server = scoring_side
                else:
                    service_streak += 1
                status = "live"
                event_type = player_event_type or "score"
                tech_timeout = scoring_team_score in {8, 16}
            elif team == "a" and score_a > 0:
                score_a -= 1
                event_type = "undo"
            elif team == "b" and score_b > 0:
                score_b -= 1
                event_type = "undo"

            connection.execute(
                """
                UPDATE matches
                SET score_a = ?, score_b = ?, current_server = ?, status = ?,
                    server_player_id = ?, server_position = ?, service_streak = ?,
                    rotation_count_a = ?, rotation_count_b = ?,
                    last_exit_score_a = ?, last_exit_score_b = ?
                WHERE id = ?
                """,
                (
                    score_a,
                    score_b,
                    current_server,
                    status,
                    server_player_id,
                    server_position,
                    service_streak,
                    rotation_count_a,
                    rotation_count_b,
                    last_exit_score_a,
                    last_exit_score_b,
                    match_id,
                ),
            )
            if event_type:
                connection.execute(
                    """
                    INSERT INTO score_events (
                        match_id, team, event_type, player_id,
                        server_player_id, service_round, is_exit_score
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        match_id,
                        event_team,
                        event_type,
                        player_id,
                        event_server_player_id,
                        event_service_round,
                        int(is_exit_score),
                    ),
                )
            updated_match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            service_state = build_service_state(connection, updated_match)
            connection.commit()
            if (score_a, score_b) != (previous_state["score_a"], previous_state["score_b"]):
                _score_undo_stacks[match_id].append(previous_state)
            can_undo = bool(_score_undo_stacks.get(match_id))
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to update match score")
            return jsonify(error="Unable to update the match score"), 500
        finally:
            connection.close()

    return jsonify(
        match_id=match_id,
        score_a=score_a,
        score_b=score_b,
        current_server=current_server,
        server_player_id=server_player_id,
        server_position=server_position,
        service_streak=service_streak,
        rotation_count_a=rotation_count_a,
        rotation_count_b=rotation_count_b,
        last_exit_score_a=last_exit_score_a,
        last_exit_score_b=last_exit_score_b,
        service_state=service_state,
        warning=position_warning,
        status=status,
        tech_timeout=tech_timeout,
        win_probability=calculate_win_probability(score_a, score_b, current_server),
        can_undo=can_undo,
    )


@app.route("/api/sync_state", methods=["POST"])
def sync_state():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    match_id = payload.get("match_id")
    score_a = payload.get("score_a")
    score_b = payload.get("score_b")
    sets_a = payload.get("sets_a")
    sets_b = payload.get("sets_b")
    current_set = payload.get("current_set")
    server = payload.get("server")
    status = payload.get("status")
    event_type = payload.get("event_type", "rollback")
    if event_type == "undo":
        event_type = "rollback"

    if type(match_id) is not int or match_id < 1:
        return jsonify(error="match_id must be a positive integer"), 400
    if type(score_a) is not int or score_a < 0:
        return jsonify(error="score_a must be a non-negative integer"), 400
    if type(score_b) is not int or score_b < 0:
        return jsonify(error="score_b must be a non-negative integer"), 400
    if sets_a is not None and (type(sets_a) is not int or sets_a < 0):
        return jsonify(error="sets_a must be a non-negative integer"), 400
    if sets_b is not None and (type(sets_b) is not int or sets_b < 0):
        return jsonify(error="sets_b must be a non-negative integer"), 400
    if current_set is not None and (
        type(current_set) is not int or current_set not in {1, 2, 3}
    ):
        return jsonify(error="current_set must be 1, 2, or 3"), 400
    if not isinstance(server, str) or server not in {"A", "B"}:
        return jsonify(error="server must be 'A' or 'B'"), 400
    if status is not None and (
        not isinstance(status, str) or status not in {"setup", "live", "finished"}
    ):
        return jsonify(error="status must be 'setup', 'live', or 'finished'"), 400
    server_player_id = payload.get("server_player_id")
    if server_player_id is not None and (type(server_player_id) is not int or server_player_id < 1):
        return jsonify(error="server_player_id must be a positive integer or null"), 400
    server_position = payload.get("server_position")
    if server_position is not None and (
        type(server_position) is not int or server_position not in range(1, 7)
    ):
        return jsonify(error="server_position must be between 1 and 6"), 400
    service_streak = payload.get("service_streak")
    if service_streak is not None and (type(service_streak) is not int or service_streak < 0):
        return jsonify(error="service_streak must be a non-negative integer"), 400
    rotation_count_a = payload.get("rotation_count_a")
    rotation_count_b = payload.get("rotation_count_b")
    for rotation_count in (rotation_count_a, rotation_count_b):
        if rotation_count is not None and (
            type(rotation_count) is not int or rotation_count not in range(0, 6)
        ):
            return jsonify(error="rotation counts must be integers from 0 to 5"), 400
    last_exit_score_a = payload.get("last_exit_score_a")
    last_exit_score_b = payload.get("last_exit_score_b")
    for exit_score in (last_exit_score_a, last_exit_score_b):
        if exit_score is not None and (type(exit_score) is not int or exit_score < 0):
            return jsonify(error="exit scores must be non-negative integers or null"), 400
    if not isinstance(event_type, str) or event_type not in {"rollback", "set"}:
        return jsonify(error="event_type must be 'rollback' or 'set'"), 400

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            match = connection.execute(
                """
                SELECT *
                FROM matches
                WHERE id = ?
                """,
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404
            if (
                (match["status"] or "setup") not in {"setup", "live"}
                and not (match["status"] == "finished" and event_type == "rollback")
            ):
                connection.rollback()
                return jsonify(error="This match is not accepting state changes"), 409

            restored_status = status or match["status"] or "setup"
            restored_sets_a = (match["sets_a"] or 0) if sets_a is None else sets_a
            restored_sets_b = (match["sets_b"] or 0) if sets_b is None else sets_b
            restored_current_set = (match["current_set"] or 1) if current_set is None else current_set
            restored_server_player_id = (
                match["server_player_id"]
                if "server_player_id" not in payload
                else server_player_id
            )
            restored_server_position = (
                (match["server_position"] or 1)
                if server_position is None
                else server_position
            )
            restored_service_streak = (
                (match["service_streak"] or 0)
                if service_streak is None
                else service_streak
            )
            restored_rotation_count_a = (
                (match["rotation_count_a"] or 0)
                if rotation_count_a is None
                else rotation_count_a
            )
            restored_rotation_count_b = (
                (match["rotation_count_b"] or 0)
                if rotation_count_b is None
                else rotation_count_b
            )
            restored_last_exit_score_a = (
                match["last_exit_score_a"]
                if "last_exit_score_a" not in payload
                else last_exit_score_a
            )
            restored_last_exit_score_b = (
                match["last_exit_score_b"]
                if "last_exit_score_b" not in payload
                else last_exit_score_b
            )
            if event_type == "set":
                restored_server_position = 1
                restored_service_streak = 0
                restored_rotation_count_a = 0
                restored_rotation_count_b = 0
                restored_last_exit_score_a = None
                restored_last_exit_score_b = None
                next_set_server = starting_server_for_side(
                    connection,
                    match_id,
                    server,
                    0,
                ) if match["lineup_locked"] else None
                restored_server_player_id = (
                    next_set_server["player_id"] if next_set_server else None
                )
            restored_state = {
                "score_a": score_a,
                "score_b": score_b,
                "current_server": server,
                "server_player_id": restored_server_player_id,
                "server_position": restored_server_position,
                "service_streak": restored_service_streak,
                "rotation_count_a": restored_rotation_count_a,
                "rotation_count_b": restored_rotation_count_b,
                "last_exit_score_a": restored_last_exit_score_a,
                "last_exit_score_b": restored_last_exit_score_b,
                "sets_a": restored_sets_a,
                "sets_b": restored_sets_b,
                "current_set": restored_current_set,
                "status": restored_status,
            }
            undo_stack = _score_undo_stacks.get(match_id)
            if event_type == "rollback":
                if not undo_stack or undo_stack[-1] != restored_state:
                    connection.rollback()
                    return jsonify(error="The score state can no longer be rolled back"), 409

            connection.execute(
                """
                UPDATE matches
                SET score_a = ?, score_b = ?, sets_a = ?, sets_b = ?, current_set = ?,
                    current_server = ?, status = ?, server_player_id = ?,
                    server_position = ?, service_streak = ?, rotation_count_a = ?,
                    rotation_count_b = ?, last_exit_score_a = ?, last_exit_score_b = ?
                WHERE id = ?
                """,
                (
                    score_a,
                    score_b,
                    restored_sets_a,
                    restored_sets_b,
                    restored_current_set,
                    server,
                    restored_status,
                    restored_server_player_id,
                    restored_server_position,
                    restored_service_streak,
                    restored_rotation_count_a,
                    restored_rotation_count_b,
                    restored_last_exit_score_a,
                    restored_last_exit_score_b,
                    match_id,
                ),
            )
            connection.execute(
                """
                INSERT INTO score_events (
                    match_id, team, event_type, server_player_id, service_round
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    match_id,
                    server,
                    "undo" if event_type == "rollback" else "set",
                    restored_server_player_id,
                    (restored_rotation_count_a if server == "A" else restored_rotation_count_b) % 6 + 1,
                ),
            )
            updated_match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            service_state = build_service_state(connection, updated_match)
            connection.commit()
            if event_type == "rollback":
                undo_stack.pop()
            can_undo = bool(_score_undo_stacks.get(match_id))
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to synchronize match state")
            return jsonify(error="Unable to restore the match state"), 500
        finally:
            connection.close()

    return jsonify(
        match_id=match_id,
        score_a=score_a,
        score_b=score_b,
        sets_a=restored_sets_a,
        sets_b=restored_sets_b,
        current_set=restored_current_set,
        current_server=server,
        server_player_id=restored_server_player_id,
        server_position=restored_server_position,
        service_streak=restored_service_streak,
        rotation_count_a=restored_rotation_count_a,
        rotation_count_b=restored_rotation_count_b,
        last_exit_score_a=restored_last_exit_score_a,
        last_exit_score_b=restored_last_exit_score_b,
        service_state=service_state,
        warning=service_state["warning"],
        status=restored_status,
        win_probability=calculate_win_probability(score_a, score_b, server),
        can_undo=can_undo,
    )


@app.route("/api/undo_score", methods=["POST"])
def undo_score():
    payload = request.get_json(silent=True)
    match_id = payload.get("match_id") if isinstance(payload, dict) else None
    if type(match_id) is not int or match_id < 1:
        return jsonify(error="match_id must be a positive integer"), 400

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            match = connection.execute(
                "SELECT id FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404

            undo_stack = _score_undo_stacks.get(match_id)
            if not undo_stack:
                connection.rollback()
                return jsonify(error="There is no score state to undo"), 409

            state = undo_stack[-1]
            connection.execute(
                """
                UPDATE matches
                SET score_a = ?, score_b = ?, sets_a = ?, sets_b = ?, current_set = ?,
                    current_server = ?, status = ?, server_player_id = ?,
                    server_position = ?, service_streak = ?, rotation_count_a = ?,
                    rotation_count_b = ?, last_exit_score_a = ?, last_exit_score_b = ?
                WHERE id = ?
                """,
                (
                    state["score_a"],
                    state["score_b"],
                    state["sets_a"],
                    state["sets_b"],
                    state["current_set"],
                    state["current_server"],
                    state["status"],
                    state["server_player_id"],
                    state["server_position"],
                    state["service_streak"],
                    state["rotation_count_a"],
                    state["rotation_count_b"],
                    state["last_exit_score_a"],
                    state["last_exit_score_b"],
                    match_id,
                ),
            )
            connection.execute(
                """
                INSERT INTO score_events (
                    match_id, team, event_type, server_player_id, service_round
                )
                VALUES (?, ?, 'undo', ?, ?)
                """,
                (
                    match_id,
                    state["current_server"],
                    state["server_player_id"],
                    (state["rotation_count_a"]
                     if state["current_server"] == "A"
                     else state["rotation_count_b"]) % 6 + 1,
                ),
            )
            updated_match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            service_state = build_service_state(connection, updated_match)
            connection.commit()
            undo_stack.pop()
            can_undo = bool(undo_stack)
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to undo score for match %s", match_id)
            return jsonify(error="Unable to undo the score"), 500
        finally:
            connection.close()

    return jsonify(
        match_id=match_id,
        **state,
        win_probability=calculate_win_probability(
            state["score_a"],
            state["score_b"],
            state["current_server"],
        ),
        service_state=service_state,
        warning=service_state["warning"],
        can_undo=can_undo,
    )


@app.route("/api/reset_match", methods=["POST"])
def reset_match():
    payload = request.get_json(silent=True)
    match_id = payload.get("match_id") if isinstance(payload, dict) else None
    if type(match_id) is not int or match_id < 1:
        return jsonify(error="match_id must be a positive integer"), 400

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404
            initial_server = (
                starting_server_for_side(connection, match_id, "A", 0)
                if match["lineup_locked"]
                else None
            )
            connection.execute(
                """
                UPDATE matches
                SET score_a = ?, score_b = ?, sets_a = ?, sets_b = ?,
                    current_set = ?, timer_seconds = ?, current_server = ?, status = ?,
                    server_player_id = ?, server_position = 1, service_streak = 0,
                    rotation_count_a = 0, rotation_count_b = 0,
                    last_exit_score_a = NULL, last_exit_score_b = NULL
                WHERE id = ?
                """,
                (
                    0,
                    0,
                    0,
                    0,
                    1,
                    0,
                    "A",
                    "setup",
                    initial_server["player_id"] if initial_server else None,
                    match_id,
                ),
            )
            connection.execute("DELETE FROM score_events WHERE match_id = ?", (match_id,))
            updated_match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            service_state = build_service_state(connection, updated_match)
            connection.commit()
            _score_undo_stacks.pop(match_id, None)
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to reset match %s", match_id)
            return jsonify(error="Unable to reset the match"), 500
        finally:
            connection.close()

    return jsonify(
        match_id=match_id,
        score_a=0,
        score_b=0,
        sets_a=0,
        sets_b=0,
        current_set=1,
        timer_seconds=0,
        current_server="A",
        server_player_id=initial_server["player_id"] if initial_server else None,
        server_position=1,
        service_streak=0,
        rotation_count_a=0,
        rotation_count_b=0,
        last_exit_score_a=None,
        last_exit_score_b=None,
        service_state=service_state,
        warning=service_state["warning"],
        status="setup",
        win_probability=calculate_win_probability(0, 0, "A"),
        can_undo=False,
    )


@app.route("/api/score_events/<int:match_id>")
def score_events(match_id):
    connection = get_db_connection()
    try:
        match = connection.execute(
            """
            SELECT team_a_id, team_b_id
            FROM matches
            WHERE id = ?
            """,
            (match_id,),
        ).fetchone()
        if match is None:
            return jsonify(error="Match not found"), 404

        rows = connection.execute(
            """
            SELECT
                score_events.created_at,
                score_events.team,
                score_events.event_type,
                CASE score_events.team
                    WHEN 'A' THEN COALESCE(team_a.name, 'Team A')
                    WHEN 'B' THEN COALESCE(team_b.name, 'Team B')
                    ELSE score_events.team
                END AS team_name
            FROM score_events
            LEFT JOIN teams AS team_a ON team_a.id = ?
            LEFT JOIN teams AS team_b ON team_b.id = ?
            WHERE score_events.match_id = ?
            ORDER BY score_events.id DESC
            """,
            (match["team_a_id"], match["team_b_id"], match_id),
        ).fetchall()
    finally:
        connection.close()

    action_labels = {
        "score": "得分",
        "undo": "撤销",
        "set": "赢得一局",
        "state_sync": "状态同步",
        "spike_score": "扣球得分",
        "serve_score": "发球得分",
        "block_score": "拦网得分",
        "defense_save": "防守救球",
        "error": "失误",
    }
    return jsonify(
        match_id=match_id,
        events=[
            {
                "time": row["created_at"],
                "team": row["team_name"] or row["team"],
                "action": action_labels.get(row["event_type"], row["event_type"]),
            }
            for row in rows
        ],
    )


@app.route("/api/player_stats/<int:player_id>")
def player_stats(player_id):
    connection = get_db_connection()
    try:
        player = connection.execute(
            "SELECT id, team_id, name, number, position FROM players WHERE id = ?",
            (player_id,),
        ).fetchone()
        if player is None:
            return jsonify(error="Player not found"), 404

        event_rows = connection.execute(
            """
            SELECT event_type, COUNT(*) AS event_count
            FROM score_events
            WHERE player_id = ?
            GROUP BY event_type
            ORDER BY event_type
            """,
            (player_id,),
        ).fetchall()
    finally:
        connection.close()

    event_counts = {row["event_type"] or "unknown": row["event_count"] for row in event_rows}
    spike_scores = event_counts.get("spike_score", 0)
    serve_scores = event_counts.get("serve_score", 0)
    block_scores = event_counts.get("block_score", 0)
    defense_saves = event_counts.get("defense_save", 0)
    errors = event_counts.get("error", 0)
    return jsonify(
        player=dict(player),
        stats={
            "spike_scores": spike_scores,
            "serve_scores": serve_scores,
            "block_scores": block_scores,
            "defense_saves": defense_saves,
            "errors": errors,
            "other_events": (
                sum(event_counts.values())
                - spike_scores
                - serve_scores
                - block_scores
                - defense_saves
                - errors
            ),
        },
        event_counts=event_counts,
    )


@app.route("/players/<int:player_id>/stats")
def player_stats_page(player_id):
    connection = get_db_connection()
    try:
        player = connection.execute(
            """
            SELECT
                players.id,
                players.team_id,
                players.name,
                players.number,
                players.position,
                teams.name AS team_name
            FROM players
            JOIN teams ON teams.id = players.team_id
            WHERE players.id = ?
            """,
            (player_id,),
        ).fetchone()
    finally:
        connection.close()

    if player is None:
        abort(404)
    return render_template("stats.html", player=player)


@app.route("/api/update_timer", methods=["POST"])
def update_timer():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    try:
        match_id = int(payload.get("match_id", ""))
        timer_seconds = int(payload.get("timer_seconds", ""))
    except (TypeError, ValueError, OverflowError):
        return jsonify(error="match_id and timer_seconds must be integers"), 400

    if match_id < 1 or timer_seconds < 0:
        return jsonify(error="match_id must be positive and timer_seconds non-negative"), 400

    connection = get_db_connection()
    try:
        cursor = connection.execute(
            "UPDATE matches SET timer_seconds = ? WHERE id = ?",
            (timer_seconds, match_id),
        )
        if cursor.rowcount == 0:
            return jsonify(error="Match not found"), 404
        connection.commit()
    finally:
        connection.close()

    return jsonify(match_id=match_id, timer_seconds=timer_seconds)


@app.route("/debug/matches-schema")
def matches_schema():
    connection = get_db_connection()
    try:
        columns = [
            dict(row)
            for row in connection.execute("PRAGMA table_info(matches)").fetchall()
        ]
    finally:
        connection.close()

    return jsonify(table="matches", columns=columns)


@app.route("/rotation")
def rotation():
    connection = get_db_connection()
    try:
        team_rows = connection.execute(
            "SELECT id, name FROM teams ORDER BY id"
        ).fetchall()
        team_rosters_by_id = {
            row["id"]: {"id": row["id"], "name": row["name"], "players": []}
            for row in team_rows
        }
        player_rows = connection.execute(
            """
            SELECT
                players.id,
                players.team_id,
                players.name,
                players.number,
                players.position,
                players.is_libero,
                players.is_captain,
                players.is_bench
            FROM players
            JOIN teams ON teams.id = players.team_id
            ORDER BY teams.id, players.number, players.id
            """
        ).fetchall()
        for player in player_rows:
            team = team_rosters_by_id[player["team_id"]]
            team["players"].append(
                {
                    "id": player["id"],
                    "name": player["name"],
                    "number": player["number"],
                    "position": player["position"],
                    "libero": bool(player["is_libero"]),
                    "captain": bool(player["is_captain"]),
                    "is_bench": bool(player["is_bench"]),
                }
            )
        match = connection.execute(
            """
            SELECT id, team_a_id, team_b_id
            FROM matches
            ORDER BY
                CASE WHEN status IN ('setup', 'live') THEN 0 ELSE 1 END,
                id DESC
            LIMIT 1
            """
        ).fetchone()
    finally:
        connection.close()

    team_rosters = list(team_rosters_by_id.values())
    team_ids = list(team_rosters_by_id)
    initial_team_a_id = (
        match["team_a_id"]
        if match and match["team_a_id"] in team_rosters_by_id
        else (team_ids[0] if team_ids else None)
    )
    initial_team_b_id = (
        match["team_b_id"]
        if match and match["team_b_id"] in team_rosters_by_id
        else (team_ids[1] if len(team_ids) > 1 else None)
    )

    return render_template(
        "rotation.html",
        team_rosters=team_rosters,
        initial_team_a_id=initial_team_a_id,
        initial_team_b_id=initial_team_b_id,
        match_id=match["id"] if match else None,
    )


@app.route("/rules")
def rules():
    query = request.args.get("q", "").strip()
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1

    per_page = 8
    cached_matches = None
    if not query:
        cached_matches = _rule_search_cache
    elif "%" not in query and "_" not in query:
        cached_matches = find_cached_rules(query)

    if cached_matches:
        total_rules = len(cached_matches)
        total_pages = max(1, (total_rules + per_page - 1) // per_page)
        page = min(page, total_pages)
        start = (page - 1) * per_page
        rule_rows = cached_matches[start:start + per_page]
    else:
        where_clause = ""
        query_parameters = ()
        if query:
            where_clause = "WHERE title LIKE ? OR content LIKE ? OR category LIKE ?"
            like_query = f"%{query}%"
            query_parameters = (like_query, like_query, like_query)
        connection = get_db_connection()
        try:
            total_rules = connection.execute(
                f"SELECT COUNT(*) FROM rules {where_clause}",
                query_parameters,
            ).fetchone()[0]
            total_pages = max(1, (total_rules + per_page - 1) // per_page)
            page = min(page, total_pages)
            rule_rows = connection.execute(
                f"""
                SELECT *
                FROM rules
                {where_clause}
                ORDER BY id
                LIMIT ? OFFSET ?
                """,
                (*query_parameters, per_page, (page - 1) * per_page),
            ).fetchall()
        finally:
            connection.close()

    return render_template(
        "rules.html",
        rules=rule_rows,
        query=query,
        page=page,
        total_pages=total_pages,
        total_rules=total_rules,
        pagination_pages=range(max(1, page - 2), min(total_pages, page + 2) + 1),
    )


@app.route("/rules/pdf")
def rules_pdf():
    return send_from_directory(RULES_DIRECTORY, RULES_PDF_FILENAME)


@app.route("/teams", methods=["GET", "POST"])
def teams():
    if request.method == "POST":
        team_name = request.form.get("name", "").strip()
        if team_name:
            connection = get_db_connection()
            try:
                connection.execute(
                    "INSERT INTO teams (name) VALUES (?)",
                    (team_name,),
                )
                ensure_default_match(connection)
                connection.commit()
            finally:
                connection.close()
        return redirect(url_for("teams"))

    connection = get_db_connection()
    try:
        team_rows = connection.execute(
            "SELECT id, name FROM teams ORDER BY id"
        ).fetchall()
        stats = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM teams) AS team_count,
                (SELECT COUNT(*) FROM players) AS player_count,
                (SELECT COUNT(*) FROM coaches) AS coach_count
            """
        ).fetchone()
    finally:
        connection.close()

    return render_template("teams.html", teams=team_rows, stats=stats)


@app.route("/api/teams/<int:team_id>", methods=["POST", "PUT", "DELETE"])
def team_resource(team_id):
    payload = request.get_json(silent=True)
    action = payload.get("action") if isinstance(payload, dict) else None
    if request.method == "POST" and (
        not isinstance(action, str) or action not in {"rename", "delete"}
    ):
        return jsonify(error="action must be 'rename' or 'delete'"), 400

    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        team = connection.execute(
            "SELECT id FROM teams WHERE id = ?",
            (team_id,),
        ).fetchone()
        if team is None:
            connection.rollback()
            return jsonify(error="Team not found"), 404

        if request.method == "PUT" or action == "rename":
            name_value = payload.get("name", "") if isinstance(payload, dict) else ""
            team_name = name_value.strip() if isinstance(name_value, str) else ""
            if not team_name:
                connection.rollback()
                return jsonify(error="Team name is required"), 400

            connection.execute(
                "UPDATE teams SET name = ? WHERE id = ?",
                (team_name, team_id),
            )
            connection.commit()
            return jsonify(id=team_id, name=team_name)

        if request.method == "DELETE" or action == "delete":
            return delete_team(connection, team_id)

        connection.rollback()
        return jsonify(error="Unsupported team action"), 405
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to update or delete team %s", team_id)
        return jsonify(error="Unable to update the team"), 500
    finally:
        connection.close()


def delete_team(connection, team_id):
    deleted_match_ids = [
        row[0]
        for row in connection.execute(
            "SELECT id FROM matches WHERE team_a_id = ? OR team_b_id = ?",
            (team_id, team_id),
        ).fetchall()
    ]
    deleted_player_count = connection.execute(
        "SELECT COUNT(*) FROM players WHERE team_id = ?",
        (team_id,),
    ).fetchone()[0]
    deleted_coach_count = connection.execute(
        "SELECT COUNT(*) FROM coaches WHERE team_id = ?",
        (team_id,),
    ).fetchone()[0]
    connection.execute(
        """
        DELETE FROM score_events
        WHERE match_id IN (
            SELECT id FROM matches WHERE team_a_id = ? OR team_b_id = ?
        )
        """,
        (team_id, team_id),
    )
    connection.execute(
        "DELETE FROM matches WHERE team_a_id = ? OR team_b_id = ?",
        (team_id, team_id),
    )
    connection.execute("DELETE FROM players WHERE team_id = ?", (team_id,))
    connection.execute("DELETE FROM coaches WHERE team_id = ?", (team_id,))
    connection.execute("DELETE FROM teams WHERE id = ?", (team_id,))
    ensure_default_match(connection)
    connection.commit()
    with _score_undo_lock:
        for match_id in deleted_match_ids:
            _score_undo_stacks.pop(match_id, None)
    return jsonify(
        deleted=True,
        id=team_id,
        deleted_players=deleted_player_count,
        deleted_coaches=deleted_coach_count,
    )


@app.route("/api/teams")
def api_teams():
    connection = get_db_connection()
    try:
        rows = connection.execute(
            "SELECT id, name FROM teams ORDER BY id"
        ).fetchall()
    finally:
        connection.close()

    return jsonify(teams=[{"id": row["id"], "name": row["name"]} for row in rows])


@app.route("/api/match_teams", methods=["POST"])
def update_match_teams():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    match_id = payload.get("match_id")
    team_a_id = payload.get("team_a_id")
    team_b_id = payload.get("team_b_id")
    if any(type(value) is not int or value < 1 for value in (match_id, team_a_id, team_b_id)):
        return jsonify(error="match_id and team IDs must be positive integers"), 400
    if team_a_id == team_b_id:
        return jsonify(error="Choose two different teams"), 400

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            selected_teams = connection.execute(
                "SELECT id, name FROM teams WHERE id IN (?, ?)",
                (team_a_id, team_b_id),
            ).fetchall()
            names_by_id = {row["id"]: row["name"] for row in selected_teams}
            if len(names_by_id) != 2:
                connection.rollback()
                return jsonify(error="One or both teams were not found"), 404
            match = connection.execute(
                "SELECT id FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404

            connection.execute(
                "DELETE FROM match_lineups WHERE match_id = ?",
                (match_id,),
            )
            connection.execute(
                """
                UPDATE matches
                SET team_a_id = ?, team_b_id = ?, score_a = ?, score_b = ?,
                    sets_a = ?, sets_b = ?, current_set = ?, timer_seconds = ?,
                    current_server = ?, status = ?, server_player_id = NULL,
                    server_position = 1, service_streak = 0,
                    last_exit_score_a = NULL, last_exit_score_b = NULL,
                    rotation_count_a = 0, rotation_count_b = 0, lineup_locked = 0
                WHERE id = ?
                """,
                (team_a_id, team_b_id, 0, 0, 0, 0, 1, 0, "A", "setup", match_id),
            )
            connection.execute("DELETE FROM score_events WHERE match_id = ?", (match_id,))
            updated_match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            service_state = build_service_state(connection, updated_match)
            connection.commit()
            _score_undo_stacks.pop(match_id, None)
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to initialize match %s with new teams", match_id)
            return jsonify(error="Unable to initialize the match with these teams"), 500
        finally:
            connection.close()

    return jsonify(
        match_id=match_id,
        team_a_id=team_a_id,
        team_b_id=team_b_id,
        team_a_name=names_by_id[team_a_id],
        team_b_name=names_by_id[team_b_id],
        score_a=0,
        score_b=0,
        sets_a=0,
        sets_b=0,
        current_set=1,
        timer_seconds=0,
        current_server="A",
        status="setup",
        service_state=service_state,
        win_probability=calculate_win_probability(0, 0, "A"),
        can_undo=False,
    )


@app.route("/api/match/<int:match_id>/lock_lineup", methods=["POST"])
def lock_match_lineup(match_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    team_a_id = payload.get("team_a_id")
    team_b_id = payload.get("team_b_id")
    lineups = payload.get("lineups")
    if any(type(value) is not int or value < 1 for value in (team_a_id, team_b_id)):
        return jsonify(error="Both team IDs must be positive integers"), 400
    if team_a_id == team_b_id:
        return jsonify(error="Choose two different teams"), 400
    if not isinstance(lineups, dict):
        return jsonify(error="Both six-player lineups are required"), 400

    normalized_lineups = {}
    for side in ("A", "B"):
        player_ids = lineups.get(side)
        if (
            not isinstance(player_ids, list)
            or len(player_ids) != 6
            or any(type(player_id) is not int or player_id < 1 for player_id in player_ids)
            or len(set(player_ids)) != 6
        ):
            return jsonify(error=f"Team {side} must have six different on-court players"), 400
        normalized_lineups[side] = player_ids

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404
            match_status = match["status"] or "setup"
            match_is_unscored_setup = (
                match_status == "setup"
                and (match["score_a"] or 0) == 0
                and (match["score_b"] or 0) == 0
                and (match["sets_a"] or 0) == 0
                and (match["sets_b"] or 0) == 0
            )
            if match_status != "finished" and not match_is_unscored_setup:
                connection.rollback()
                return jsonify(error="The starting lineup can only be locked before scoring begins"), 409

            selected_teams = connection.execute(
                "SELECT id, name FROM teams WHERE id IN (?, ?)",
                (team_a_id, team_b_id),
            ).fetchall()
            teams_by_id = {row["id"]: row["name"] for row in selected_teams}
            if len(teams_by_id) != 2:
                connection.rollback()
                return jsonify(error="One or both teams were not found"), 404

            if match_status == "finished":
                cursor = connection.execute(
                    """
                    INSERT INTO matches (
                        team_a_id, team_b_id, score_a, score_b,
                        sets_a, sets_b, current_set, status, current_server
                    )
                    VALUES (?, ?, 0, 0, 0, 0, 1, 'setup', 'A')
                    """,
                    (team_a_id, team_b_id),
                )
                match_id = cursor.lastrowid

            player_placeholders = ", ".join("?" for _ in range(6))
            players_by_side = {}
            for side, team_id in (("A", team_a_id), ("B", team_b_id)):
                rows = connection.execute(
                    f"""
                    SELECT id, is_libero
                    FROM players
                    WHERE team_id = ? AND id IN ({player_placeholders})
                    """,
                    (team_id, *normalized_lineups[side]),
                ).fetchall()
                if len(rows) != 6:
                    connection.rollback()
                    return jsonify(error=f"Every player in team {side}'s lineup must belong to that team"), 400
                players_by_side[side] = {row["id"]: bool(row["is_libero"]) for row in rows}

            connection.execute(
                "DELETE FROM match_lineups WHERE match_id = ?",
                (match_id,),
            )
            connection.executemany(
                """
                INSERT INTO match_lineups (
                    match_id, team_side, position, player_id, is_libero
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        match_id,
                        side,
                        position,
                        player_id,
                        int(players_by_side[side][player_id]),
                    )
                    for side in ("A", "B")
                    for position, player_id in enumerate(normalized_lineups[side], 1)
                ],
            )
            connection.execute(
                """
                UPDATE matches
                SET team_a_id = ?, team_b_id = ?, current_server = 'A',
                    server_player_id = ?, server_position = 1, service_streak = 0,
                    last_exit_score_a = NULL, last_exit_score_b = NULL,
                    rotation_count_a = 0, rotation_count_b = 0, lineup_locked = 1
                WHERE id = ?
                """,
                (team_a_id, team_b_id, normalized_lineups["A"][0], match_id),
            )
            updated_match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            service_state = build_service_state(connection, updated_match)
            connection.commit()
            _score_undo_stacks.pop(match_id, None)
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to lock lineups for match %s", match_id)
            return jsonify(error="Unable to lock the starting lineups"), 500
        finally:
            connection.close()

    return jsonify(
        match_id=match_id,
        team_a_id=team_a_id,
        team_b_id=team_b_id,
        team_a_name=teams_by_id[team_a_id],
        team_b_name=teams_by_id[team_b_id],
        service_state=service_state,
        scoreboard_url=url_for("scoreboard", match_id=match_id),
    )


@app.route("/api/update_sets", methods=["POST"])
def update_sets():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    match_id = payload.get("match_id")
    team = payload.get("team")
    action = payload.get("action")
    if type(match_id) is not int or match_id < 1:
        return jsonify(error="match_id must be a positive integer"), 400
    if not isinstance(team, str) or team not in {"a", "b"}:
        return jsonify(error="team must be 'a' or 'b'"), 400
    if not isinstance(action, str) or action not in {"increment", "decrement"}:
        return jsonify(error="action must be 'increment' or 'decrement'"), 400

    with _score_undo_lock:
        connection = get_db_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            match = connection.execute(
                "SELECT * FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()
            if match is None:
                connection.rollback()
                return jsonify(error="Match not found"), 404

            previous_state = snapshot_match_state(match)
            sets_a = previous_state["sets_a"]
            sets_b = previous_state["sets_b"]
            current_sets = sets_a if team == "a" else sets_b
            next_sets = max(0, current_sets + (1 if action == "increment" else -1))
            if team == "a":
                connection.execute(
                    "UPDATE matches SET sets_a = ? WHERE id = ?",
                    (next_sets, match_id),
                )
                sets_a = next_sets
            else:
                connection.execute(
                    "UPDATE matches SET sets_b = ? WHERE id = ?",
                    (next_sets, match_id),
                )
                sets_b = next_sets
            connection.commit()
            if next_sets != current_sets:
                _score_undo_stacks[match_id].append(previous_state)
            can_undo = bool(_score_undo_stacks.get(match_id))
        except sqlite3.Error:
            connection.rollback()
            app.logger.exception("Failed to update set score for match %s", match_id)
            return jsonify(error="Unable to update the set score"), 500
        finally:
            connection.close()

    return jsonify(match_id=match_id, sets_a=sets_a, sets_b=sets_b, can_undo=can_undo)


@app.route("/team/<int:team_id>", methods=["GET", "POST"])
def team_detail(team_id):
    connection = get_db_connection()
    try:
        team = connection.execute(
            "SELECT id, name FROM teams WHERE id = ?",
            (team_id,),
        ).fetchone()
        if team is None:
            abort(404)

        if request.method == "POST":
            connection.execute("BEGIN IMMEDIATE")
            if request.form.get("entity") == "coach":
                coach_name = request.form.get("name", "").strip()
                if coach_name:
                    connection.execute(
                        "INSERT INTO coaches (team_id, name) VALUES (?, ?)",
                        (team_id, coach_name),
                    )
                    connection.commit()
                return redirect(url_for("team_detail", team_id=team_id))

            player_name = request.form.get("name", "").strip()
            number_value = request.form.get("number", "").strip()
            position = request.form.get("position", "").strip()
            try:
                player_number = int(number_value)
            except (TypeError, ValueError):
                player_number = None

            if player_name and player_number is not None and player_number >= 0 and position:
                is_bench = request.form.get("is_bench") == "1"
                existing_player = connection.execute(
                    """
                    SELECT 1
                    FROM players
                    WHERE team_id = ? AND number = ?
                    LIMIT 1
                    """,
                    (team_id, player_number),
                ).fetchone()
                if existing_player:
                    flash(
                        f"号码 {player_number} 已被本队球员使用，请选择其他号码。",
                        "danger",
                    )
                elif not is_bench and connection.execute(
                    "SELECT COUNT(*) FROM players WHERE team_id = ? AND is_bench = ?",
                    (team_id, 0),
                ).fetchone()[0] >= 6:
                    flash("每队最多有 6 名首发球员，请将新球员设为替补。", "danger")
                else:
                    connection.execute(
                        """
                        INSERT INTO players (team_id, name, number, position, is_bench)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (team_id, player_name, player_number, position, int(is_bench)),
                    )
                    connection.commit()

            return redirect(url_for("team_detail", team_id=team_id))

        player_rows = connection.execute(
            """
            SELECT id, name, number, position, is_bench
            FROM players
            WHERE team_id = ?
            ORDER BY number, id
            """,
            (team_id,),
        ).fetchall()
        coach_rows = connection.execute(
            "SELECT id, name FROM coaches WHERE team_id = ? ORDER BY id",
            (team_id,),
        ).fetchall()
    finally:
        connection.close()

    return render_template(
        "team_detail.html",
        team=team,
        players=player_rows,
        coaches=coach_rows,
    )


@app.route("/api/teams/<int:team_id>/players", methods=["POST"])
def create_player(team_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    name = payload.get("name", "")
    position = payload.get("position", "")
    number = payload.get("number")
    is_bench = payload.get("is_bench", False)
    allowed_positions = {
        "Outside Hitter",
        "Middle Blocker",
        "Setter",
        "Opposite",
        "Libero",
    }
    if not isinstance(name, str) or not name.strip():
        return jsonify(error="Player name is required"), 400
    if type(number) is not int or number < 0:
        return jsonify(error="Player number must be a non-negative integer"), 400
    if not isinstance(position, str) or position not in allowed_positions:
        return jsonify(error="Choose a valid player position"), 400
    if type(is_bench) is not bool:
        return jsonify(error="is_bench must be true or false"), 400

    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        team = connection.execute(
            "SELECT id FROM teams WHERE id = ?",
            (team_id,),
        ).fetchone()
        if team is None:
            connection.rollback()
            return jsonify(error="Team not found"), 404
        duplicate_number = connection.execute(
            "SELECT 1 FROM players WHERE team_id = ? AND number = ? LIMIT 1",
            (team_id, number),
        ).fetchone()
        if duplicate_number:
            connection.rollback()
            return jsonify(error=f"Number {number} is already used by this team"), 409
        if not is_bench and connection.execute(
            "SELECT COUNT(*) FROM players WHERE team_id = ? AND is_bench = ?",
            (team_id, 0),
        ).fetchone()[0] >= 6:
            connection.rollback()
            return jsonify(error="A team can have at most six starters. Add this player as a substitute."), 409

        cursor = connection.execute(
            """
            INSERT INTO players (team_id, name, number, position, is_bench)
            VALUES (?, ?, ?, ?, ?)
            """,
            (team_id, name.strip(), number, position, int(is_bench)),
        )
        connection.commit()
        return jsonify(
            id=cursor.lastrowid,
            team_id=team_id,
            name=name.strip(),
            number=number,
            position=position,
            is_bench=is_bench,
        ), 201
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to add a player to team %s", team_id)
        return jsonify(error="Unable to add the player"), 500
    finally:
        connection.close()


@app.route("/api/teams/<int:team_id>/auto_lineup", methods=["POST"])
def auto_lineup(team_id):
    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        team = connection.execute(
            "SELECT id FROM teams WHERE id = ?",
            (team_id,),
        ).fetchone()
        if team is None:
            connection.rollback()
            return jsonify(error="Team not found"), 404

        players = connection.execute(
            """
            SELECT id, position, is_libero
            FROM players
            WHERE team_id = ?
            ORDER BY number, id
            """,
            (team_id,),
        ).fetchall()
        starter_ids = set()

        def has_position(player, *position_names):
            position = str(player["position"] or "").strip().casefold()
            return any(position_name in position for position_name in position_names)

        def select_players(matches_position, limit):
            selected_count = 0
            for player in players:
                if player["id"] in starter_ids or not matches_position(player):
                    continue
                starter_ids.add(player["id"])
                selected_count += 1
                if selected_count == limit:
                    break

        select_players(
            lambda player: bool(player["is_libero"])
            or has_position(player, "libero", "自由人"),
            1,
        )
        select_players(lambda player: has_position(player, "setter", "二传"), 1)
        select_players(lambda player: has_position(player, "outside hitter", "主攻"), 2)
        select_players(lambda player: has_position(player, "middle blocker", "副攻"), 2)

        for player in players:
            if len(starter_ids) == 6:
                break
            starter_ids.add(player["id"])

        connection.executemany(
            "UPDATE players SET is_bench = ? WHERE team_id = ? AND id = ?",
            [
                (0 if player["id"] in starter_ids else 1, team_id, player["id"])
                for player in players
            ],
        )
        connection.commit()
        return jsonify(
            team_id=team_id,
            starter_count=len(starter_ids),
            substitute_count=len(players) - len(starter_ids),
        )
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to arrange the lineup for team %s", team_id)
        return jsonify(error="Unable to arrange this team's lineup"), 500
    finally:
        connection.close()


@app.route("/api/players/<int:player_id>", methods=["PUT", "DELETE"])
def player_resource(player_id):
    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        player = connection.execute(
            "SELECT id, team_id FROM players WHERE id = ?",
            (player_id,),
        ).fetchone()
        if player is None:
            connection.rollback()
            return jsonify(error="Player not found"), 404

        if request.method == "DELETE":
            connection.execute("DELETE FROM players WHERE id = ?", (player_id,))
            connection.commit()
            return jsonify(deleted=True, id=player_id)

        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            connection.rollback()
            return jsonify(error="A JSON object is required"), 400
        name = payload.get("name", "")
        position = payload.get("position", "")
        number = payload.get("number")
        if not isinstance(name, str) or not name.strip():
            connection.rollback()
            return jsonify(error="Player name is required"), 400
        if type(number) is not int or number < 0:
            connection.rollback()
            return jsonify(error="Player number must be a non-negative integer"), 400
        if not isinstance(position, str) or not position.strip():
            connection.rollback()
            return jsonify(error="Player position is required"), 400
        duplicate_number = connection.execute(
            """
            SELECT 1 FROM players
            WHERE team_id = ? AND number = ? AND id != ?
            LIMIT 1
            """,
            (player["team_id"], number, player_id),
        ).fetchone()
        if duplicate_number:
            connection.rollback()
            return jsonify(error=f"Number {number} is already used by this team"), 409

        connection.execute(
            "UPDATE players SET name = ?, number = ?, position = ? WHERE id = ?",
            (name.strip(), number, position.strip(), player_id),
        )
        connection.commit()
        return jsonify(id=player_id, name=name.strip(), number=number, position=position.strip())
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to update or delete player %s", player_id)
        return jsonify(error="Unable to update the player"), 500
    finally:
        connection.close()


@app.route("/api/players/<int:player_id>/bench", methods=["PATCH"])
def toggle_player_bench(player_id):
    payload = request.get_json(silent=True)
    is_bench = payload.get("is_bench") if isinstance(payload, dict) else None
    if type(is_bench) is not bool:
        return jsonify(error="is_bench must be true or false"), 400

    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        player = connection.execute(
            "SELECT id, team_id FROM players WHERE id = ?",
            (player_id,),
        ).fetchone()
        if player is None:
            connection.rollback()
            return jsonify(error="Player not found"), 404
        if not is_bench and connection.execute(
            "SELECT COUNT(*) FROM players WHERE team_id = ? AND is_bench = ? AND id != ?",
            (player["team_id"], 0, player_id),
        ).fetchone()[0] >= 6:
            connection.rollback()
            return jsonify(error="This team already has six starters."), 409

        connection.execute(
            "UPDATE players SET is_bench = ? WHERE id = ?",
            (int(is_bench), player_id),
        )
        connection.commit()
        return jsonify(id=player_id, is_bench=is_bench)
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to change player %s bench status", player_id)
        return jsonify(error="Unable to change the player's roster status"), 500
    finally:
        connection.close()


@app.route("/api/teams/<int:team_id>/coaches", methods=["POST"])
def create_coach(team_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400
    name_value = payload.get("name", "")
    name = name_value.strip() if isinstance(name_value, str) else ""
    if not name:
        return jsonify(error="Coach name is required"), 400

    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        team = connection.execute(
            "SELECT id FROM teams WHERE id = ?",
            (team_id,),
        ).fetchone()
        if team is None:
            return jsonify(error="Team not found"), 404
        cursor = connection.execute(
            "INSERT INTO coaches (team_id, name) VALUES (?, ?)",
            (team_id, name),
        )
        connection.commit()
        return jsonify(id=cursor.lastrowid, team_id=team_id, name=name), 201
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to add a coach to team %s", team_id)
        return jsonify(error="Unable to add the coach"), 500
    finally:
        connection.close()


@app.route("/api/team_players/<int:team_id>")
def api_team_players(team_id):
    connection = get_db_connection()
    try:
        team = connection.execute(
            "SELECT id FROM teams WHERE id = ?",
            (team_id,),
        ).fetchone()
        if team is None:
            return jsonify(error="Team not found"), 404
        rows = connection.execute(
            """
            SELECT id, name, number, position, is_libero, is_captain, is_bench
            FROM players
            WHERE team_id = ?
            ORDER BY number, id
            """,
            (team_id,),
        ).fetchall()
    finally:
        connection.close()

    return jsonify(
        team_id=team_id,
        players=[
            {
                "id": row["id"],
                "name": row["name"],
                "number": row["number"],
                "position": row["position"],
                "libero": bool(row["is_libero"]),
                "captain": bool(row["is_captain"]),
                "is_bench": bool(row["is_bench"]),
            }
            for row in rows
        ],
    )


@app.route("/api/team_players/<int:team_id>/substitute", methods=["POST"])
def substitute_team_players(team_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A JSON object is required"), 400

    incoming_player_id = payload.get("incoming_player_id")
    outgoing_player_id = payload.get("outgoing_player_id")
    if any(
        type(player_id) is not int or player_id < 1
        for player_id in (incoming_player_id, outgoing_player_id)
    ):
        return jsonify(error="Player IDs must be positive integers"), 400
    if incoming_player_id == outgoing_player_id:
        return jsonify(error="Choose two different players"), 400

    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        players = connection.execute(
            "SELECT id, is_bench FROM players WHERE team_id = ? AND id IN (?, ?)",
            (team_id, incoming_player_id, outgoing_player_id),
        ).fetchall()
        if len(players) != 2:
            connection.rollback()
            return jsonify(error="Both players must belong to this team"), 404
        bench_by_id = {row["id"]: bool(row["is_bench"]) for row in players}
        if not bench_by_id[incoming_player_id] or bench_by_id[outgoing_player_id]:
            connection.rollback()
            return jsonify(error="Choose a substitute and an active player"), 409

        connection.execute(
            "UPDATE players SET is_bench = ? WHERE id = ? AND team_id = ?",
            (0, incoming_player_id, team_id),
        )
        connection.execute(
            "UPDATE players SET is_bench = ? WHERE id = ? AND team_id = ?",
            (1, outgoing_player_id, team_id),
        )
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Failed to substitute players for team %s", team_id)
        return jsonify(error="Unable to save the substitution"), 500
    finally:
        connection.close()

    return jsonify(
        team_id=team_id,
        incoming_player_id=incoming_player_id,
        outgoing_player_id=outgoing_player_id,
        incoming_is_bench=False,
        outgoing_is_bench=True,
    )


@app.route("/favicon.ico")
def favicon():
    return "", 204


if __name__ == "__main__":
    app.run(debug=True)
