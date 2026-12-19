# VolleyMaster

**A Flask and SQLite match desk for volleyball teams, live scoring, court rotations, player statistics, and rules lookup.**

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-Vanilla-F7DF1E?logo=javascript&logoColor=111111)

## Interactive Demo Presentation

[Open Interactive Demo Presentation](https://raw.githack.com/zhuhaoyu919/VolleyMaster/main/docs/demo.html)

[Fallback HTML Preview](https://htmlpreview.github.io/?https://github.com/zhuhaoyu919/VolleyMaster/blob/main/docs/demo.html)

To run the interactive presentation locally, clone the repository and double-click `docs/demo.html`, or start a static server from the project root:

```bash
python -m http.server 8000
```

Then open `http://127.0.0.1:8000/docs/demo.html`.

If GitHub Pages is enabled for the `main` branch's `/docs` directory, open `https://zhuhaoyu919.github.io/VolleyMaster/demo.html`.

## Project Overview

VolleyMaster brings roster setup, lineups, rotations, live scoring, service tracking, match history, player activity, and rule lookup into one browser-based tool. It is designed for a coach or official who wants the score, serving order, court positions, and recorded player events in one place instead of maintaining separate paper sheets.

The application uses Flask to render pages and serve JSON endpoints. SQLite stores teams, rosters, match state, and event records. The included seed script creates synthetic examples so the history and player-stat pages have data to display.

## Core Features

### Teams and rosters

- Create and rename teams, then manage coaches and players on each team.
- Record player number, position, captain status, libero status, and starter or substitute status.
- Use the automatic lineup helper to arrange eligible players into a starting lineup.

### Scoreboard and service tracking

- Track points, sets, the current set, match status, and an elapsed match timer.
- Undo recent score changes, reset a match, adjust set totals, and swap the teams' left and right display positions.
- View a win-probability estimate based on the current point margin and serving team.
- See the current server, service round, consecutive service points, both teams' last exit scores, and a service-round table.
- Lock six-player starting lineups from the Rotation page. The server checks the service order against the saved lineup and displays a warning when the recorded server does not match the expected player. The warning does not stop scoring.
- Use the keyboard shortcuts `A` for a point to the left/red team, `L` for a point to the right/blue team, and `Space` to start or pause the timer.
- Hear point and game-point cues through the browser's Web Audio API.
- Animate changing score numerals with a brief 3D flip. The animation respects the browser's reduced-motion setting and leaves the surrounding scoreboard layout steady.
- Celebrate a completed match with a short canvas-confetti sequence.

A regular set is won at 25 points with a lead of at least two. The third set uses 15 points with the same two-point margin. The match ends when a team wins two sets.

### Rotation and libero controls

- Import two team rosters into the court view and assign six players to each side.
- Rotate lineups clockwise, swap court positions, and substitute bench players.
- Mark liberos in team rosters and use the libero controls to track eligible back-row replacements. The system checks that liberos stay out of the front row and do not serve, and it tracks the returning player and rally interval for each replacement.
- Lock the starting lineup and enter the corresponding scoreboard match.

### Rules reference

- Search the rule collection by title, text, or category and browse results in pages.
- Open the included FIVB rules PDF from the Rules page.
- Build an in-memory dictionary index when the application starts to narrow ordinary text searches.

### History and player reports

- Browse paginated match history and open a match detail page.
- Review match scores, event records, saved lineups, service information, and libero changes where those records exist.
- View a Chart.js score-trend graph and export the event table as CSV.
- Open a player report from a team roster. Its radar chart summarizes recorded spikes, serves, blocks, defensive saves, and errors.

### Interface and offline support

- Use the responsive Bootstrap layout, light and dark themes, and the first-visit Intro.js tour.
- See homepage background effects built with a WebGL canvas and particles.js.
- Install the site as a progressive web app where the browser supports installation.
- Read previously visited pages and cached resources while offline. The Service Worker does not queue score or roster changes for later synchronization.

## Engineering Highlights and CS50 Concepts

| Implementation | What it demonstrates |
| --- | --- |
| `collections.deque` undo history | Each match has an in-memory undo deque capped at 50 snapshots. A re-entrant lock protects score operations that update the undo state. The history is process-local and clears when the Flask process restarts. |
| Dictionary-backed rule index | Startup code caches rule rows and maps unique one-character and adjacent two-character search grams to sets of rule IDs. Search intersects those postings, then checks the full query against candidate titles, content, and categories. Queries containing SQL wildcard characters use parameterized SQLite `LIKE` searches. |
| SQLite joins and indexes | Match history joins matches, team names, and event rows. Player reports join players to teams and aggregate events. Indexes cover event lookup by player and event type, events by match, lineup rows by match and side/position, and libero events by match and team/set. |
| Parameterized SQL | User-provided values are passed through SQLite `?` placeholders. This separates values from SQL syntax and reduces SQL injection risk. |
| Fetch API and DOM | The browser uses `fetch()` to update scores, timers, lineups, substitutions, and match details through Flask JSON endpoints, then updates visible state and status messages through the DOM. |
| Web Audio API | The scoreboard synthesizes point and game-point tones in the browser without audio files. |
| Chart.js | Radar charts show player event totals. A line chart shows a match's recorded score-event trend. |
| Service Worker and Cache API | The worker caches the application shell, visited pages, and selected resources. Navigation is network-first with cached-page fallback. |
| canvas-confetti | The scoreboard loads the locally bundled canvas-confetti 1.9.3 script when a match ends. |
| `unittest` | `tests/test_core.py` contains eight tests for scoring rules, rotations, libero restrictions, win-probability behavior, and JSON endpoints. The tests use a disposable SQLite database. |

The win-probability display is an explainable heuristic, not a trained model. It converts the point margin and a small serving-team adjustment into a logistic probability, then displays the result rounded between 1% and 99%.

## Technology and Dependencies

| Area | Implementation |
| --- | --- |
| Server | Python, Flask, and the Python standard-library `sqlite3` module |
| Database | SQLite 3 |
| Templates and UI | Jinja, HTML, CSS, native JavaScript, and Bootstrap 5.3.3 |
| Charts | Chart.js loaded from jsDelivr on player-stat and match-history detail pages |
| Homepage onboarding and particles | Intro.js 8.7.0 and particles.js 2.0.0, loaded on the homepage |
| Fonts | Inter and Oxanium from Google Fonts |
| Celebration | canvas-confetti 1.9.3, bundled in `static/confetti.js` |
| Offline app shell | `static/manifest.json`, `static/sw.js`, and the browser Cache API |

The only Python package in `requirements.txt` is `Flask>=3.0,<4.0`. SQLite and the other listed browser APIs come with Python or the browser. The JavaScript libraries are loaded from CDNs except for canvas-confetti, which is included in the repository. Chart.js currently uses an unpinned jsDelivr URL. No JavaScript package manager or `node_modules` directory is required.

## Database Schema

`init_db.py` creates the tables, adds missing columns to older databases, creates indexes, inserts built-in rule records, and creates an initial zero-score match when there are at least two teams and no match yet.

| Table | Main fields and purpose | Foreign-key relationships |
| --- | --- | --- |
| `teams` | Team ID and name. | None declared. |
| `players` | Team roster, player number and position, captain/libero flags, and starter/substitute status. | `team_id` references `teams.id`. |
| `coaches` | Coach names assigned to teams. | `team_id` references `teams.id`. |
| `rules` | Rule category, title, and text used by search and the PDF reference page. | None declared. |
| `matches` | Team A and B IDs, points, set totals, current set, status, timer, current server and server player, service streak, exit scores, rotation counts, and lineup-lock state. | `server_player_id` references `players.id` with `ON DELETE SET NULL`. `team_a_id` and `team_b_id` associate the participating teams in application queries, but the current schema does not declare foreign-key constraints for these two columns. |
| `score_events` | Match event type and side, timestamp, player and server IDs, service round, and exit-score flag. | `match_id` references `matches.id`; `player_id` and `server_player_id` reference `players.id` and become `NULL` if those players are deleted. |
| `match_lineups` | The locked starting player for each of six positions on each match side, with a libero flag. | `match_id` references `matches.id` with `ON DELETE CASCADE`; `player_id` references `players.id` with `ON DELETE SET NULL`. A match side cannot repeat a position or player. |
| `libero_events` | Match side, set, libero, replaced player, in/out action, rally number, and timestamp. | `match_id` references `matches.id` with `ON DELETE CASCADE`; `libero_id` and `replaced_player_id` reference `players.id` with `ON DELETE SET NULL`. |

The application enables SQLite foreign-key checks on its database connections. The schema creates indexes for roster lookups, match team/status/date queries, player and match event queries, lineup lookup by match and side, and libero-event lookup by match, team, and set.

When migrating an older database, `init_db.py` adds missing application columns. A match with no `created_at` value inherits the earliest timestamp among its score events, or the current time if it has none. Missing timestamps on score and libero events are set to the current time. Insert triggers fill a timestamp when a future match or event is added without one. The initializer also adds built-in rules and creates a zero-score match when at least two teams exist and no match has been recorded.

## Application Structure

```text
VolleyMaster/
├── app.py                         # Flask pages, JSON endpoints, scoring, history, and rule search
├── init_db.py                     # Database creation, migrations, indexes, rule seeds, default match
├── seed_data.py                   # Synthetic demo teams, rosters, matches, and player events
├── reset_demo.py                  # Migrate schema and replace the synthetic demo records
├── requirements.txt               # Python package requirements
├── README.md                       # Project documentation
├── .gitignore                      # Local environments, databases, and generated files
├── database.db                     # Generated locally by init_db.py; ignored by Git
├── rules/
│   └── FIVB-Volleyball_Rules2025_2028-EN-v05.pdf
├── static/
│   ├── background/                 # Five homepage background images
│   ├── icons/                      # PWA icons and VolleyMaster mark
│   ├── confetti.js                 # Bundled canvas-confetti 1.9.3
│   ├── history.js                  # Match trend chart
│   ├── manifest.json               # PWA name, colors, and icons
│   ├── script.js                   # Scoreboard, teams, rotation, stats, and UI behavior
│   ├── style.css                   # Theme, layout, responsive design, and animations
│   ├── sw.js                       # App-shell, page, and resource caching
│   └── court-bg.jpg                # Court artwork
├── tests/
│   └── test_core.py                # Eight standard-library regression tests
└── templates/
    ├── index.html                  # Home and first-visit overview
    ├── layout.html                 # Shared navigation, theme, CDN assets, and worker setup
    ├── teams.html                  # Team list and creation
    ├── team_detail.html            # Team roster, coaches, and player management
    ├── scoreboard.html             # Live score, timer, service, libero, and event controls
    ├── rotation.html               # Court positions, substitutions, libero control, and match entry
    ├── rules.html                  # Rule search and pagination
    ├── stats.html                  # Player report and radar chart
    ├── history.html                # Match history list
    ├── history_detail.html         # Match detail, event list, trend chart, and CSV link
    ├── 404.html                    # Friendly page for missing routes and records
    └── 500.html                    # Friendly page for unexpected server errors
```

`database.db` is created by the initialization command and is not a source file. The project `.gitignore` already excludes `venv/`, `.venv/`, `__pycache__/`, Python bytecode, `*.db`, and `*.sqlite3`.

## Main Pages

| URL | What to do there |
| --- | --- |
| `/` | View the active match snapshot and the first-visit tour. |
| `/teams` | Create teams and open team rosters. |
| `/team/<int:team_id>` | Manage a team's players, coaches, and lineup. |
| `/scoreboard` | Score the selected match, manage the timer, and view service and event details. |
| `/rotation` | Arrange the court, rotate and substitute players, manage libero replacements, and lock the lineup. |
| `/players/<int:player_id>/stats` | View a player's radar chart and event totals. |
| `/rules` | Search and page through the rules reference. |
| `/rules/pdf` | Open the included FIVB rules PDF. |
| `/history` | Browse stored matches. |
| `/history/<int:match_id>` | View a match's event record and trend chart. |
| `/history/<int:match_id>/export` | Download that match's event data as CSV. |

The browser uses the Fetch API to call the JSON routes in `app.py`. Match scoring and service-state endpoints update the same SQLite match and event records that power the history pages.

## Local Setup and Run

### Requirements

- Python 3.9 or later with `venv` and `pip`.
- A modern browser. Service Workers and PWA installation work on `localhost` or an HTTPS origin.
- Internet access for Bootstrap, Chart.js, Intro.js, particles.js, and Google Fonts loaded from CDNs.

Run the commands from the project root, where `app.py` and `requirements.txt` are located.

### 1. Create and activate a virtual environment

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows Git Bash**

```bash
python -m venv .venv
source .venv/Scripts/activate
```

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Python dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Initialize the database and add demo data

For a one-command setup, create or migrate the database and rebuild the demo records with:

```bash
python reset_demo.py
```

To run each step separately, use:

```bash
python init_db.py
python seed_data.py
```

`init_db.py` creates or migrates `database.db`, inserts the built-in rules, and creates an initial match if the database has at least two teams and no matches. The application also calls the database initializer when `app.py` is imported.

`seed_data.py` creates five named demo teams, 12 players and one coach per team, four finished sample matches, saved six-player lineups, libero substitutions, and synthetic player event rows for the radar and history pages. Re-running the script first removes and recreates those five named demo teams and their related rosters, coaches, matches, lineup snapshots, libero records, and score events. The generated player statistics are repeatable. The sample events are synthetic demo data, not official rally-by-rally records.

The same `python reset_demo.py` command can rebuild the schema and demo data later. It preserves records unrelated to the five named demo teams. A fixed random seed makes the generated player statistics repeatable.

### 4. Start Flask

```bash
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) on the computer running the server. The database file is stored beside the Python files.

The Flask app does not expose the `docs/` directory, so `http://127.0.0.1:5000/docs/demo.html` is unavailable. Open `docs/demo.html` directly or use the static-server instructions above.

### 5. Run the unit tests

```bash
python -m unittest discover -s tests -v
```

The expected result is eight passing tests. The suite covers set and match scoring, clockwise rotation, libero serving and position rules, libero replacement timing, win-probability bounds, score/history API responses, and prevention of negative scores.

### Show the app on another device on your local network

For a classroom or local-network demo, add a host address to the `app.run(...)` call at the bottom of `app.py`:

```python
app.run(host="0.0.0.0", debug=True)
```

Restart the server, find the host computer's LAN IP address, then open `http://<LAN-IP>:5000` on a device connected to the same network. The host firewall must allow the connection.

## Feature Verification and Demo Walkthrough

1. **History and trend chart** — Open `/history`, select one of the sample matches, review the recorded events and trend chart, then use **Export CSV**.
2. **Player radar chart** — Open `/teams`, select a demo team, and open a player's report. The seeded player events populate the spike, serve, block, defense, and error totals.
3. **Rotation, libero, and service order** — Open `/rotation`, import teams, arrange six starters per side, and lock the lineup. Use the libero controls to try a front-row replacement and to record a legal back-row replacement and return. The scoreboard shows the serving player, service round, streak, exit scores, and any non-blocking position-check warning.
4. **3D score animation and keyboard input** — Open `/scoreboard` and award a point with the on-screen controls or `A` and `L`. The changing numeral flips vertically when reduced motion is not enabled. Press `Space` to toggle the match timer.
5. **Victory celebration** — Finish a match by winning two sets. Regular sets require 25 points and a two-point lead. The third set, if played, requires 15 points and a two-point lead. The confetti sequence runs when the second set is won.
6. **Clear an old Service Worker cache** — In Chrome or Edge, open DevTools, go to **Application → Service Workers**, select **Unregister**, then open **Application → Storage** and choose **Clear site data**. Reload the page. You can also enable **Update on reload** in the Service Workers panel while developing.
7. **PechaKucha presentation** — Open `docs/demo.html` in full screen while recording. Use its built-in 20 × 20-second timer and collapsible speaker notes to pace the narration.

## Error Handling

Unknown pages and records return a friendly 404 page, and unexpected page errors return a 500 page. Requests under `/api/` receive JSON error responses with the matching HTTP status. Empty history and missing lineups or libero records display empty-state messages. Player reports with no recorded events explain that more data is needed, and zero event totals remain valid chart values.

## CS50 Academic Honesty

I confirm that I have followed CS50's Academic Honesty policy. This project is my own work except where third-party code, libraries, references, or assets are identified in the source files or acknowledged below.

## Acknowledgments

- CS50x for the course structure and project-based learning framework.
- The FIVB for the volleyball rules reference included in `rules/`.
- Flask and SQLite for the server framework and embedded database.
- Bootstrap, Chart.js, Intro.js, particles.js, and Google Fonts for the external interface resources used by the project.
- Kiril Vatev for canvas-confetti 1.9.3, whose ISC license notice is preserved in `static/confetti.js`.
- Open-source documentation and browser API references that informed the implementation.
