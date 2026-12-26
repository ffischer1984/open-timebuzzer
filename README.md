# timeBuzzer

Python SDK and CLI for the **timeBuzzer** MIDI LED device — a
game-controller style module with a rotary dial, a touch surface, a
push button and three RGB LEDs. The device speaks plain MIDI Control
Change messages on channel 11. 

It's for this hardware: [timeBuzzer](https://timebuzzer.com/de/preise/). This SDK is written in Python 3.9+
https://pypi.org/project/open-timebuzzer/
## Features

- Typed, dependency-light SDK: `Color` / `ColorPalette`,
  `ControlMessage`, `DialDecoder` and the `TimeBuzzerDevice` MIDI
  transport.
- Command line interface `timebuzzer-selector` with `list`, `set`,
  `dial` (palette selection via the rotary dial) and `sniff`
  subcommands.
- Localized CLI output (German default, English via `--lang en` or
  `TIMEBUZZER_LANG=en`).

## Installation

```bash
pip install open-timebuzzer
```

Requires Python 3.9+; `mido` is installed automatically.

## Command line

```bash
timebuzzer-selector list                                     # show the palette
timebuzzer-selector set "#0077be"                            # set the LED color
timebuzzer-selector dial --config colors.json --log log.txt  # dial selection + logging
timebuzzer-selector sniff 5                                  # dump incoming MIDI
```

## Python usage

```python
from timebuzzer import Color, ColorPalette, TimeBuzzerDevice

palette = ColorPalette.default()
with TimeBuzzerDevice() as device:
    device.send_color(palette.by_index(0))
    for event in device:
        print(event)
```

## Protocol overview

- All traffic: Control Change messages on MIDI channel 11.
- Device → host: dial position CC 80 (0..127), touch surface CC 81,
  push button CC 82 (value 127 = pressed).
- Host → device (LEDs): three consecutive CCs per LED starting at 70
  (R, G, B); 8-bit color channels are halved to 7-bit MIDI values.

## Development

```bash
python -m venv .venv
.venv/bin/pip install .
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests
```

API documentation is generated from the docstrings with
[pdoc](https://pdoc.dev): `pdoc --output-dir site timebuzzer`.

## License

MIT
