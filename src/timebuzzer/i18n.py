"""Minimaler Sprachkatalog (de/en) fuer das timeBuzzer-Package und -Tools.

Bereitstellung:
  * Default-Sprache `de`, Uebberschreibung via Umgebungsvariable
    `TIMEBUZZER_LANG` (Wert `de` oder `en`).
  * Einmaliges Setzen per `set_lang()` vor der ersten Uebbersetzung.

Uebliche Konventionen fuer CLI-Tools: `--lang` / `--sprache`
(z.B. `timebuzzer-selector list --lang en`).

Beispiel:
    from timebuzzer.i18n import set_lang, tr

    set_lang("en")
    print(tr("color_selector.startup", index=0, name="red", hex="#ff0000"))
"""
from __future__ import annotations

import os

# Unterstuetzte Sprachen (Reihenfolge = Default-Sprache zuerst).
LANGS = ("de", "en")

_DEFAULT_LANG = "de"
_current = _DEFAULT_LANG

# --------------------------------------------------------------------------
# Uebersetzungstabelle
#
# Deutsch ist die Originalsprache. Da der Key gleichzeitig der originale
# deutsche Text ist, kann ein fehlender Schluessel noch immer korrekt
# ausgesagt werden.
#
# Structure: {"lang": {"key": "translation"}}
#
# Keys nach Consumer:
#   sniff.*            CLI "sniff"
#   led_dial.*         examples/timebuzzer_led_dial.py
#   color_selector.*   CLI "dial" (Farbselektion per Drehrad)
#   cli.*              CLI (list/set/dial)
# --------------------------------------------------------------------------

_TRANSLATIONS: dict = {
    "de": {
        # cli sniff
        "sniff.sniffing": "Sniffe {seconds:.0f}s ...",

        # examples/timebuzzer_led_dial.py
        "led_dial.open": "--> öffne {mode}-Port: {port}",
        "led_dial.no_port": "Kein {mode}-Port mit dem Namen '{device}' gefunden.",
        "led_dial.active": "LED eingeschaltet: {color}",
        "led_dial.wait": "Warte auf MIDI-Nachrichten (Strg-C zum Beenden) ...",
        "led_dial.dial_changed": "Drehrad: Stellung {position:3d} -> {hex}",
        "led_dial.touch_active": "Touch: berührt",
        "led_dial.touch_released": "Touch: gelöst",
        "led_dial.press": "Ereignis: Taster gedrückt um {timestamp:.3f} "
                        "-> Farbe {hex}",
        "led_dial.release": "Taster: gelöst",

        # cli dial
        "color_selector.startup": "-> LED startet mit [{index}] {name} {hex}",
        "color_selector.hint": "Drehrad drehen = Farbe wählen, Taster drücken = loggen.",
        "color_selector.ctrl_c": "Beenden mit Strg-C.",
        "color_selector.color_selected": "Farbe gewählt: [{index}] {name} {hex}",
        "color_selector.logged": "{time}  TASTER -> {name} {hex}  geloggt.",
        "color_selector.quit": "Beendet.",

        # cli.py
        "cli.colors_from": "{num} Farben aus {source}",
        "cli.builtin_palette": "eingebauter Standard-Palette",
        "cli.color_line": "  [{index:>2}] {name:<24} {hex}",
        "cli.led_set": "LED {led} -> {hex}",
        "cli.dial_loaded": "{num} Farben geladen, deadband = {deadband}",
        "cli.dial_logging": ", loggt nach {log}",
        "cli.error": "Fehler: {exc}",
    },

    "en": {
        # cli sniff
        "sniff.sniffing": "Sniffing {seconds:.0f}s ...",

        # examples/timebuzzer_led_dial.py
        "led_dial.open": "--> opening {mode} port: {port}",
        "led_dial.no_port": "No {mode} port with name '{device}' found.",
        "led_dial.active": "LED on: {color}",
        "led_dial.wait": "Waiting for MIDI messages (Ctrl-C to quit) ...",
        "led_dial.dial_changed": "Dial: position {position:3d} -> {hex}",
        "led_dial.touch_active": "Touch: pressed",
        "led_dial.touch_released": "Touch: released",
        "led_dial.press": "Event: button pressed at {timestamp:.3f} "
                        "-> color {hex}",
        "led_dial.release": "Button: released",

        # cli dial
        "color_selector.startup": "-> LED starts with [{index}] {name} {hex}",
        "color_selector.hint": "Turn the dial = pick a color, press the button = log.",
        "color_selector.ctrl_c": "Quit with Ctrl-C.",
        "color_selector.color_selected": "Color selected: [{index}] {name} {hex}",
        "color_selector.logged": "{time}  BUTTON -> {name} {hex}  logged.",
        "color_selector.quit": "Stopped.",

        # cli.py
        "cli.colors_from": "{num} colors from {source}",
        "cli.builtin_palette": "built-in default palette",
        "cli.color_line": "  [{index:>2}] {name:<24} {hex}",
        "cli.led_set": "LED {led} -> {hex}",
        "cli.dial_loaded": "{num} colors loaded, deadband = {deadband}",
        "cli.dial_logging": ", logging to {log}",
        "cli.error": "error: {exc}",
    },
}


def set_lang(lang: str | None) -> None:
    """Setzt die aktuell aktive Sprache um (`de`/`en` oder None=Default)."""
    global _current
    if lang is None:
        lang = os.environ.get("TIMEBUZZER_LANG", _DEFAULT_LANG)
    _current = lang if lang in _TRANSLATIONS else _DEFAULT_LANG


def get_lang() -> str:
    """Gibt die aktuell aktive Sprache zurueck (`de`/`en`)."""
    return _current


class _MissingKey(dict):
    """Dict-Wrapper, der unbekannte Platzhalter als Text stehen laesst."""

    def __missing__(self, key):
        return "{" + key + "}"


def tr(key, default=None, **kwargs) -> str:
    """Uebersetzt einen Schluessel aus dem Sprachkatalog.

    Platzhalter werden per ``str.format`` gefuellt; Format-Spezifikatoren
    wie ``{position:3d}`` oder ``{value:>3}`` funktionieren also.
    """
    lang = get_lang()
    table = _TRANSLATIONS.get(lang, {})
    template = table.get(key, default or key)

    if isinstance(template, str) and kwargs:
        template = template.format_map(_MissingKey(kwargs))
    return template


__all__ = ["set_lang", "get_lang", "tr", "LANGS"]
