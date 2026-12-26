# Examples

Standalone scripts for the timeBuzzer device that use the package or
the hardware directly:

- **`timebuzzer_led_dial.py`** — Demo: the dial position is mapped
  absolutely onto an HSV color and sent to the LED; touch and button
  events are printed. Imports `timebuzzer.i18n` (output in German or
  English; switching via `--lang` is not integrated — set the language
  via the `TIMEBUZZER_LANG` environment variable).
- **`midi_probe.py`** — Protocol research: sends defined test commands
  (program-change sweep, note, control change, SysEx, clock) to the
  device and listens for replies for 10 seconds. Needs a mode
  argument, e.g. `python examples/midi_probe.py cc 80 42`.
- **`timebuzzer_colors.json`** — Sample palette config (13 colors) for
  the CLI, e.g.
  `timebuzzer-selector dial --config examples/timebuzzer_colors.json`.

Requirement: the package installed (`pip install .`), since
`timebuzzer_led_dial.py` imports `timebuzzer.i18n`.

---

# Beispiele

Eigenständige Skripte rund um das timeBuzzer-Gerät, die das Package
bzw. die Hardware direkt nutzen:

- **`timebuzzer_led_dial.py`** — Demo: Drehrad-Stellung wird absolut auf
  eine HSV-Farbe abgebildet und auf die LED gesendet; Touch- und
  Taster-Ereignisse werden ausgegeben. Importiert `timebuzzer.i18n`
  (Ausgaben in Deutsch/Englisch, Umschaltung per `--lang` nicht
  integriert — Sprache via `TIMEBUZZER_LANG`-Umgebungsvariable).
- **`midi_probe.py`** — Protokoll-Recherche: sendet definierte Test-
  Kommandos (Programmwechsel-Sweep, Note, Control Change, SysEx, Clock)
  an das Gerät und lauscht 10 Sekunden auf Antworten. Braucht ein
  Mode-Argument, z. B. `python examples/midi_probe.py cc 80 42`.
- **`timebuzzer_colors.json`** — Beispiel-Paletten-Config (13 Farben)
  für die CLI, z. B.
  `timebuzzer-selector dial --config examples/timebuzzer_colors.json`.

Voraussetzung: das Package installiert (`pip install .`), da
`timebuzzer_led_dial.py` `timebuzzer.i18n` importiert.
