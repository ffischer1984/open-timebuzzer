# AGENTS.md

Guidance for AI coding agents working in this repository.

## Project

timeBuzzer — Python SDK and CLI for the timeBuzzer MIDI LED device:
a game-controller style module with a rotary dial, a touch surface, a
push button and three RGB LEDs, speaking plain MIDI Control Change
messages.

## Repository layout

- `src/timebuzzer/` — the package (src layout):
  - `protocol.py` — protocol constants, `ControlMessage`, `DialDecoder`
    (deliberately free of third-party dependencies)
  - `color.py` — `Color`, `ColorPalette` (JSON palettes)
  - `device.py` — `TimeBuzzerDevice` (mido transport), `DeviceNotFoundError`
  - `i18n.py` — de/en message catalog (`tr`, `set_lang`, `get_lang`, `LANGS`)
  - `cli.py` + `__main__.py` — the `timebuzzer-selector` CLI
    (`list`, `set`, `dial`, `sniff`)
- `tests/test_timebuzzer.py` — unittest suite (stdlib only)
- `examples/` — standalone scripts: `midi_probe.py` (protocol research),
  `timebuzzer_led_dial.py` (dial→HSV demo), `timebuzzer_colors.json`
  (sample palette config); see `examples/README.md`
- `pyproject.toml` — setuptools config (src layout); console script
  `timebuzzer-selector = timebuzzer.cli:main`
- `.venv/` — project virtualenv (Python 3.14, `mido` installed; no
  setuptools/pytest inside)
- `dist/` — build artifacts (wheel + sdist, current); the release
  pipeline rebuilds them from scratch on every release

## Commands

Always use the project virtualenv (`.venv/bin/python`); nothing is
installed system-wide.

- Run tests: `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests`
- Reinstall after source changes:
  `.venv/bin/pip install . --force-reinstall --no-deps`
- Rebuild the wheel: `.venv/bin/pip wheel . --no-deps -w dist/`
- Run the CLI: `.venv/bin/timebuzzer-selector list`
  (equivalently `.venv/bin/python -m timebuzzer list`)

## Device access

No timeBuzzer hardware is attached in this environment. Device commands
exit cleanly with `error: ...` and exit code 1; test those paths with
`unittest.mock` (see `DeviceTest`) rather than expecting MIDI ports.
Importing the package must never open MIDI ports.

## Protocol cheat sheet

- All communication: Control Change messages on MIDI channel 11.
- Device → host: dial position CC 80 (0..127), touch surface CC 81,
  push button CC 82 (value 127 = pressed).
- Host → device (LEDs): three consecutive CCs per LED starting at 70
  (R, G, B); 8-bit color channels are halved (`>> 1`) to 7-bit MIDI
  values, matching the original software.

## Conventions

- Python >= 3.9 compatible: PEP 585 generics (`list[Color]`) are fine,
  but use `Optional[...]` instead of `X | Y` in evaluated positions.
- Docstrings: English pydoc, Google style (Args/Returns/Raises) with
  Sphinx roles (`:class:`, `:data:`, `:mod:`).
- i18n: every user-facing string goes through `tr("key", ...)` from
  `timebuzzer.i18n`. German is the default language; English is selected
  via `--lang en` or `TIMEBUZZER_LANG=en`. Every key needs an entry in
  both languages — `I18nTest.test_catalog_is_complete_and_used` fails on
  dead or missing keys. Templates support format specifiers
  (`{position:3d}`). argparse help text stays German because the
  language is chosen at parse time.
- Tests: stdlib `unittest` only (pytest is not installed); no network
  access, no MIDI hardware required.

## Release

- The version lives in `pyproject.toml` and must match
  `timebuzzer.__version__` — the release pipeline fails fast on drift.
- Push to `main` (or trigger `.github/workflows/release.yml` manually):
  the pipeline runs the tests, creates the tag `v<version>` (only if
  that tag does not exist yet), builds the sdist + wheel, uploads them
  to PyPI via Trusted Publishing (OIDC, no token), and renders the pdoc
  site to GitHub Pages. If the tag already exists, the pipeline is a
  no-op.
- One-time setup: register the repository as a PyPI trusted publisher
  for the `timebuzzer` project (workflow `release.yml`, environment
  field empty) and set repo Settings → Pages → Source to
  "GitHub Actions".
- Retrying a failed release: delete the `v<version>` tag and re-run
  the workflow (PyPI rejects re-uploads of the same version).
