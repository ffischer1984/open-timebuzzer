"""Command line interface for the timeBuzzer device.
This is a standalone CLI Tool for https://timebuzzer.com/pricing/
Implements the ``timebuzzer-selector`` entry point declared in
``pyproject.toml`` (``timebuzzer.cli:main``).  Four subcommands are
available:

* ``list`` -- show the configured color palette;
* ``set``  -- turn the device LED to a color given by name, ``#rrggbb``
  hex code or ``"r,g,b"`` triplet;
* ``dial`` -- select palette colors with the rotary dial (direction
  aware, jitter filtered) and log button presses;
* ``sniff`` -- dump the raw MIDI messages reported by the device.

Examples::

    timebuzzer-selector list
    timebuzzer-selector set "#0077be"
    timebuzzer-selector dial --config colors.json --log presses.txt
    timebuzzer-selector sniff 5
"""
import argparse
import sys
import time
from pathlib import Path
from typing import Optional, Sequence

from timebuzzer import __version__
from timebuzzer.color import Color, ColorPalette
from timebuzzer.device import (
    DEFAULT_DEVICE_NAME,
    DeviceNotFoundError,
    TimeBuzzerDevice,
)
from timebuzzer.i18n import LANGS, set_lang, tr
from timebuzzer.protocol import DEFAULT_DEADBAND, DialDecoder


def _load_palette(args) -> ColorPalette:
    """Return the palette from ``--config`` or the built-in default."""
    if args.config is not None:
        return ColorPalette.from_json(args.config)
    return ColorPalette.default()


def _resolve_color(alias: str, palette: ColorPalette) -> Color:
    """Resolve a color alias to a concrete :class:`Color`.

    Resolution order: palette name (case-insensitive), ``#rrggbb`` hex
    code, ``"r,g,b"`` triplet.  Unknown aliases fall through to
    :meth:`ColorPalette.resolve`, which raises a :exc:`ValueError`
    carrying the closest palette colors as suggestions.

    Args:
        alias: the user supplied color alias.
        palette: the palette to look names up in.

    Returns:
        The resolved color.

    Raises:
        ValueError: if the alias cannot be resolved.
    """
    text = alias.strip()
    for color in palette:
        if color.name.lower() == text.lower():
            return color
    try:
        return Color.from_hex(text, text)
    except ValueError:
        pass
    parts = [part.strip() for part in text.split(",")]
    if len(parts) == 3:
        try:
            r, g, b = (int(part) for part in parts)
        except ValueError:
            pass
        else:
            return Color(text, r, g, b)
    return palette.resolve(alias)


def _cmd_list(args) -> int:
    """Print the color palette.  Returns the process exit code."""
    palette = _load_palette(args)
    source = (str(args.config) if args.config is not None
              else tr("cli.builtin_palette"))
    print(tr("cli.colors_from", num=len(palette), source=source))
    for i, color in enumerate(palette):
        print(tr("cli.color_line", index=i, name=color.name,
                 hex=color.hex))
    return 0


def _cmd_set(args) -> int:
    """Turn the device LED to the given color.  Returns exit code."""
    palette = _load_palette(args)
    color = _resolve_color(args.color, palette)
    with TimeBuzzerDevice(args.device) as device:
        device.send_color(color, led=args.led)
    print(tr("cli.led_set", led=args.led, hex=color.hex))
    return 0


def _cmd_dial(args) -> int:
    """Select colors with the dial and log button presses.  Exit code.

    Every dial movement of at least ``--deadband`` units advances the
    palette slot by one (cyclically) and updates the LED; every button
    press prints the current color and optionally appends it to the
    ``--log`` file.
    """
    palette = _load_palette(args)
    decoder = DialDecoder(args.deadband)
    slot = 0
    color = palette.by_index(slot)

    header = tr("cli.dial_loaded", num=len(palette),
                deadband=decoder.deadband)
    if args.log is not None:
        header += tr("cli.dial_logging", log=args.log)
    print(header)
    with TimeBuzzerDevice(args.device) as device:
        print(tr("color_selector.startup", index=slot, name=color.name,
                 hex=color.hex))
        device.send_color(color, led=args.led)
        print(tr("color_selector.hint"))
        print(tr("color_selector.ctrl_c") + "\n")
        try:
            for event in device:
                if event.is_dial():
                    step = decoder.feed(event.value)
                    if step is not None:
                        slot = (slot + step) % len(palette)
                        color = palette.by_index(slot)
                        device.send_color(color, led=args.led)
                        print(tr("color_selector.color_selected",
                                 index=slot, name=color.name,
                                 hex=color.hex))
                elif event.is_button_active():
                    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
                    if args.log is not None:
                        with open(args.log, "a", encoding="utf-8") as fh:
                            fh.write(f"{stamp}  {color.hex}  ({color.name})\n")
                    print(tr("color_selector.logged", time=stamp,
                             name=color.name, hex=color.hex))
        except KeyboardInterrupt:
            print("\n" + tr("color_selector.quit"))
    return 0


def _cmd_sniff(args) -> int:
    """Dump the raw MIDI messages reported by the device.  Exit code."""
    print(tr("sniff.sniffing", seconds=args.seconds))
    started = time.monotonic()
    device = TimeBuzzerDevice(args.device)
    device.open(need_output=False)
    try:
        port = device.input_port
        while time.monotonic() - started < args.seconds:
            for msg in port.iter_pending():
                print(f"[{time.monotonic() - started:7.3f}s] {msg!r}")
            time.sleep(0.005)
    finally:
        device.close()
    return 0


def _build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with all subcommands.

    The help texts are in German because the language is selected at
    parse time (``--lang``); runtime output is translated via
    :func:`timebuzzer.i18n.tr`.
    """
    lang_opts = argparse.ArgumentParser(add_help=False)
    lang_opts.add_argument(
        "--lang", choices=LANGS, default=None,
        help="UI-Sprache (Standard: Deutsch, oder --lang en)")

    device_opts = argparse.ArgumentParser(add_help=False)
    device_opts.add_argument(
        "--device", default=DEFAULT_DEVICE_NAME, metavar="NAME",
        help="Teilstring der MIDI-Port-Namen des Geräts "
             "(Standard: %(default)s)")

    palette_opts = argparse.ArgumentParser(add_help=False)
    palette_opts.add_argument(
        "--config", type=Path, default=None, metavar="PATH",
        help="JSON-Farbbibliothek (Standard: eingebaute Palette)")

    parser = argparse.ArgumentParser(
        prog="timebuzzer",
        description="Steuert und inspiziert ein timeBuzzer MIDI-LED-Gerät.",
    )
    parser.add_argument(
        "--version", action="version",
        version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND",
                                required=True)

    sub.add_parser(
        "list", parents=[palette_opts, lang_opts],
        help="Farbbibliothek anzeigen").set_defaults(func=_cmd_list)

    p = sub.add_parser(
        "set", parents=[palette_opts, device_opts, lang_opts],
        help="LED auf eine Farbe setzen")
    p.add_argument(
        "color", metavar="COLOR",
        help='Farbname, "#rrggbb"-Hexcode oder "r,g,b"-Triplett')
    p.add_argument(
        "--led", type=int, default=0, metavar="N",
        help="LED-Index 0..2 (Standard: %(default)s)")
    p.set_defaults(func=_cmd_set)

    p = sub.add_parser(
        "dial", parents=[palette_opts, device_opts, lang_opts],
        help="Farben per Drehrad wählen und Tastendrücke loggen")
    p.add_argument(
        "--deadband", type=int, default=DEFAULT_DEADBAND, metavar="N",
        help="minimale Drehrad-Bewegung für einen Schritt "
             "(Standard: %(default)s)")
    p.add_argument(
        "--log", type=Path, default=None, metavar="PATH",
        help="jeden Tastendruck an diese Logdatei anhängen")
    p.add_argument(
        "--led", type=int, default=0, metavar="N",
        help="LED-Index 0..2 (Standard: %(default)s)")
    p.set_defaults(func=_cmd_dial)

    p = sub.add_parser(
        "sniff", parents=[device_opts, lang_opts],
        help="rohe MIDI-Nachrichten des Geräts ausgeben")
    p.add_argument(
        "seconds", nargs="?", type=float, default=10.0,
        help="Laufzeit in Sekunden (Standard: %(default)s)")
    p.set_defaults(func=_cmd_sniff)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI and return the process exit code.

    Args:
        argv: the argument list without the program name; defaults to
            ``sys.argv[1:]``.

    Returns:
        ``0`` on success, ``1`` on a device, file or color error, ``2``
        on invalid command line usage (raised by argparse).
    """
    args = _build_parser().parse_args(argv)
    set_lang(args.lang)
    try:
        return args.func(args)
    except (DeviceNotFoundError, OSError, ValueError) as exc:
        print(tr("cli.error", exc=exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
