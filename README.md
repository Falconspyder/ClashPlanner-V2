# ForgeLab / Clash Planner V2

A **fully automated offline strategy laboratory**, with a separate read-only resource companion. The world, sectors, caches, hazards, upgrade costs and outcomes in the simulator are original fictional data. Nothing connects to or controls Clash of Clans or another live game. No external model, AI service, account credentials or network connection is required at runtime.

## Quick start (Windows 10/11)

1. Extract the project ZIP to a normal writable folder. Install Python 3.12 (or Python 3.11+).
2. Double-click `run.bat`. It opens the local dashboard in your default browser.
3. Click **Start run** to simulate a batch, **Pause** to stop it, or **Step** to run one episode.
4. Keep the Python terminal open while a batch is running. Closing the browser does not stop a batch; closing the server does.
5. Use **Learning engine** to inspect candidate assessments and model corrections, **Simulation settings** to change resource weights and targets, and **History** to download all saved outcomes.

No pip dependencies are necessary for the core application.

## Modules

- **Fictional sector analysis**: each episode produces three schematic sectors containing randomly positioned synthetic resource caches and threats. A heuristic estimates strategy reward and duration.
- **Autonomous policy**: the contextual bandit chooses among three original strategies and learns a normalized correction to predicted weighted reward. Optional bounded exploration gathers observations. Turn learning off to use a frozen model. The algorithm is not a neural network, and no real-game predictions or success rates are claimed.
- **Crew allocator**: six synthetic crews, default target of five active and one free, asynchronous simulated completion times, budget constraints and a user-configurable reserve.
- **Barrier optimizer**: the simulated reserve-preserving budget upgrades barriers using remaining ore or energy. All costs and targets are fictional and editable.
- **Persistence and monitoring**: SQLite stores current state, learned observations and all outcomes. The dashboard displays recent outcomes, charts and active crew tasks. CSV exports the entire local history.
- **Read-only companion**: import a screenshot into the browser as a visual reference and manually enter numbers into a wall-budget calculator. The selected image remains in your browser, is not uploaded or automatically analyzed, and is never passed to a game-control interface. Example values are made up.

## Technical architecture

- Python standard library (HTTP server, SQLite, threading, dataclasses-free state dictionaries)
- Local web UI with HTML, CSS, vanilla JavaScript and Canvas schematic visualization
- The server binds only to loopback (127.0.0.1); no external network endpoints or telemetry
- A server-side bounded worker runs the simulator independently of the browser. Data is persisted in `data/state.sqlite3`; use the reset button to clear local simulation history.
- Original implementation. No third-party CoC bot source or proprietary game assets are included.

The local dashboard is intentionally browser-based rather than PySide6: this avoids a Qt install and helps the application work on ordinary Windows Python installations. No GPU or CUDA stack is necessary. YOLO and OCR are not integrated in V2; the simulator reads its own structured synthetic scenarios, and the separate companion uses manual entries for read-only screenshots.

## Launch manually

```
python app.py
python app.py --port 8765 --no-browser
```

The terminal prints the actual local URL. If the requested port is busy, the server picks a free loopback port. Use Ctrl+C in the terminal to shut it down.

## Validation

```
python -m unittest discover -s tests -v
```

29 unit/integration tests cover deterministic simulation, resource limits, maximum busy-crews constraint, budget calculation, learning, frozen learning, history limits, persistence, reset, autonomous run and pause. An optional developer UI smoke test is in `tests/ui_smoke.py` and requires Playwright and a local Chromium installation; it is not required to use the software. The optional UI smoke test was attempted, but the development environment had no working Chromium binary; browser rendering remains unverified on Windows.

## Important limitations

This is not an autoplay client for a commercial game. It does not install or drive Google Play Games, send mouse or keyboard input, use ADB, inspect game memory, load game templates, operate live accounts or emulate actual commercial-game combat. In addition, Windows-native execution has not been validated on your specific laptop. Simulation results are only useful for analyzing the fictional model's behavior; no guaranteed performance or improvement is asserted.

Supercell's fair-play rules prohibit live gameplay automation: https://supercell.com/en/safe-and-fair-play/
