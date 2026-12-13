# 🏐 VolleyMaster

**A full-stack match desk for volleyball teams, live scoring, court rotations, player statistics, and rules lookup.**

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-Vanilla-F7DF1E?logo=javascript&logoColor=111111)

## Video Demo

[YouTube Video Demo](link_here)

Replace `link_here` with the public or unlisted CS50 project demonstration before submitting.

## Contents

- [Description](#description)
- [Tech Stack](#tech-stack)
- [Core Features and Engineering Highlights](#core-features-and-engineering-highlights)
- [Application Structure](#application-structure)
- [How to Run](#how-to-run)
- [CS50 Academic Honesty](#cs50-academic-honesty)
- [Acknowledgments](#acknowledgments)

## Description

VolleyMaster is a browser-based volleyball match management application built with Flask, SQLite, server-rendered HTML, and native JavaScript. It brings common match-day tasks into one place so coaches and officials can prepare rosters, follow a live score, manage rotations, review player activity, and look up rules without switching between separate tools.

Paper score sheets and informal roster notes can make it difficult to keep player roles, substitutions, service, and set totals in sync. VolleyMaster brings these details into one match view and stores team and match records in a local SQLite database. The application is designed for a local development or classroom demonstration and includes sample data for exploring the main workflows.

### Core features

- Live scoreboard with points, sets, server, match status, timer, scoring history, and score undo.
- Team and roster management for teams, players, coaches, starter/substitute status, and automatic lineup selection.
- A two-sided court rotation view with position swaps and substitutions.
- Player statistics with a Chart.js radar chart for recorded spikes, serves, blocks, defensive saves, and errors.
- Searchable rules reference, paginated results, and access to the included FIVB rules PDF.
- Responsive layout, persisted light/dark theme preference, homepage onboarding, and progressive web app caching.

## Tech Stack

| Area | Technologies |
| --- | --- |
| Backend | Python, Flask, SQLite |
| Frontend | Jinja templates, HTML5, CSS3, native JavaScript, Bootstrap 5.3.3 |
| Charts | Chart.js, loaded from jsDelivr on the player statistics page |
| Onboarding | Intro.js 8.7.0, loaded on the homepage |
| Motion | Native WebGL particle canvas and particles.js 2.0.0 on the homepage |
| Offline support | Web App Manifest and a custom Service Worker using the Cache API |

Flask is the only Python package listed in `requirements.txt`. SQLite is provided by Python's standard library. Bootstrap, Chart.js, Intro.js, particles.js, and web fonts are loaded from external CDNs.

## Core Features and Engineering Highlights

### Bounded score undo with `collections.deque`

The server keeps a separate undo history for each match in a `defaultdict` of `collections.deque` instances. Before a score-changing operation, it records a snapshot containing the score, server, set totals, current set, and match status. The deque is bounded to the most recent 50 snapshots with `maxlen=50`.

Appending a state and removing the newest state use the deque's right-hand end, so these stack operations are O(1). A re-entrant lock protects score and undo operations while they update the in-memory history. The score itself and score events are stored in SQLite. Undo snapshots are process-local, so restarting the Flask process clears the undo history.

### In-memory rules search with a Python dictionary

At startup, `app.py` loads the rule records into an in-memory cache and builds a dictionary-backed inverted index. Each case-folded title, content field, and category contributes its unique one-character grams and adjacent two-character grams. The index maps each gram to a frozen set of rule IDs.

For a normal search query, VolleyMaster intersects the postings for the query's grams to obtain candidate IDs, then confirms that the complete query appears in a title, content field, or category. The index narrows which records need the full substring check. Results retain the rule cache's database order. Queries containing SQL wildcard characters (`%` or `_`) use parameterized SQLite `LIKE` queries instead. The implementation uses Python's built-in dictionary and sets rather than a separate Trie package.

### Transparent win probability estimate

The scoreboard calculates a heuristic estimate from the current point margin and serving team. It converts the margin and a small server adjustment into a logistic probability:

```text
margin = score_a - score_b
log_odds = clamp(margin × 0.12 + server_adjustment, -60, 60)
p_a = 1 / (1 + exp(-log_odds))
```

The server adjustment is `+0.16` when team A serves and `-0.16` when team B serves. The displayed percentage is rounded and bounded between 1% and 99%, and team B receives the complementary percentage. This is a small, explainable scoring heuristic. It is not a trained machine-learning model and does not use historical team or player data.

### Progressive web app caching

The manifest defines VolleyMaster's name, icons, start URL, display mode, and theme colors. The Service Worker is served from `/sw.js` so it can control the application root. During installation it pre-caches the app shell, manifest, and icons. It also stores successfully visited pages and caches style, script, image, and font resources, trimming its resource cache to 48 entries.

Page navigation uses a network-first strategy and falls back to the matching cached page, the cached home page, or a small 503 offline response. Cached resources can be shown while the Service Worker fetches updated copies. API requests and write operations are not queued for later synchronization, so offline mode supports previously cached reading rather than offline match editing.

### Additional interface work

- Bootstrap provides the responsive layout and navigation components.
- The theme toggle stores the selected light or dark theme in `localStorage`.
- Intro.js runs on the homepage and guides first-time visitors to team setup, the scoreboard, and rotation.
- Player radar charts visualize recorded actions, with text values also shown below the chart.
- The rotation screen supports importing a lineup, rotating, swapping positions, and managing substitutes.

## Application Structure

```text
VolleyMaster/
├── app.py                         # Flask application, routes, scoring logic, search index
├── database.db                    # Local SQLite database
├── init_db.py                     # Schema creation, migrations, default match, rule seeds
├── seed_data.py                   # Sample teams, rosters, matches, and score events
├── requirements.txt               # Python dependencies
├── README.md                      # Project documentation
├── rules/
│   └── FIVB-Volleyball_Rules2025_2028-EN-v05.pdf  # Included rules reference
├── static/
│   ├── background/
│   │   ├── background_01.png        # Background variants
│   │   ├── background_02.png
│   │   ├── background_03.png
│   │   ├── background_04.png
│   │   └── background_05.png
│   ├── icons/
│   │   ├── volleyball-192.png      # PWA install icon
│   │   ├── volleyball-512.png      # PWA install icon
│   │   └── volleymaster-mark.svg   # Vector brand mark
│   ├── court-bg.jpg                # Court artwork
│   ├── manifest.json               # PWA metadata and install icons
│   ├── script.js                   # Scoreboard, teams, rotation, charts, and UI behavior
│   ├── style.css                   # Application styles and responsive layouts
│   └── sw.js                       # App-shell, page, and resource caching
└── templates/
    ├── index.html                  # Home page and feature overview
    ├── layout.html                 # Shared navigation, theme setup, and CDN scripts
    ├── rotation.html               # Full-court lineup and rotation interface
    ├── rules.html                  # Rules search results and pagination
    ├── scoreboard.html             # Live match scoring interface
    ├── stats.html                  # Player report and radar chart
    ├── team_detail.html            # Team roster and coach management
    └── teams.html                  # Team list and management
```

### Main pages and routes

| Route | Purpose |
| --- | --- |
| `/` | Home page and onboarding |
| `/teams` | Team list and team creation |
| `/team/<team_id>` | Team roster, coaches, and player management |
| `/scoreboard` | Live match scoring and set controls |
| `/rotation` | Court lineup, rotations, and substitutions |
| `/players/<player_id>/stats` | Player statistics report |
| `/rules` | Searchable, paginated rule reference |
| `/rules/pdf` | Included FIVB rules PDF |

The database contains teams, players, coaches, matches, score events, and rules. `init_db.py` creates or migrates the schema and adds built-in rule records. `app.py` also initializes the database when the application starts.

## How to Run

### Prerequisites

- Python 3 with `venv` and `pip` available.
- A modern browser. Service Workers and the PWA install experience work on `localhost` or a secure HTTPS origin.
- Internet access for the CDN-hosted Bootstrap, Chart.js, Intro.js, particles.js, and font assets.

Run the following commands from the project root, where `app.py` and `requirements.txt` are located.

### 1. Create and activate a virtual environment

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

After activation, `python` and `pip` refer to the virtual environment.

### 2. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Initialize the database and add sample data

```bash
python init_db.py
python seed_data.py
```

`init_db.py` creates or updates `database.db`, adds the rules reference records, and ensures a default match exists. `seed_data.py` creates five demo teams with 12 players each, sample coaches, matches, and player event records. Re-running it removes those five named demo teams and their related players, coaches, matches, and score events before recreating them. Teams with other names remain in the database.

The application also runs database initialization when Flask starts, but running the two commands above makes the setup steps explicit and prepares the sample data before opening the site.

For a custom Flask session key, set `FLASK_SECRET_KEY` before starting the server.

**PowerShell**

```powershell
$env:FLASK_SECRET_KEY = "replace-with-a-private-random-value"
```

**macOS or Linux**

```bash
export FLASK_SECRET_KEY="replace-with-a-private-random-value"
```

### 4. Start the development server

Either command starts the Flask development server:

```bash
flask --app app run --debug
```

or:

```bash
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in a browser. The server uses the local `database.db` file beside the Python source files.

## CS50 Academic Honesty

This project was completed as part of CS50x. All code is my own original work unless otherwise cited.

## Acknowledgments

- CS50x for the course structure and project-based learning framework.
- The FIVB for the volleyball rules reference included in `rules/`.
- The Flask and SQLite communities for the web framework and embedded database.
- The Bootstrap, Chart.js, Intro.js, and particles.js projects for the interface libraries used by VolleyMaster.
- The open-source community for documentation, examples, and browser APIs that informed the implementation.
