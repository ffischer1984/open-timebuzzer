"""timeBuzzer -- Python SDK and CLI for the timeBuzzer MIDI LED device.

The timeBuzzer is a game-controller style device with a rotary dial, a
touch surface, a push button and three RGB LEDs.  It speaks plain MIDI
Control Change messages (see :mod:`timebuzzer.protocol`).

Quick start::

    from timebuzzer import Color, ColorPalette, TimeBuzzerDevice

    with TimeBuzzerDevice() as device:
        device.send_color(Color.from_hex("ocean", "#0077be"))

Command line::

    timebuzzer-selector list
    timebuzzer-selector set "#0077be"
    timebuzzer-selector dial --config colors.json
"""
from timebuzzer import device as device
from timebuzzer import i18n as i18n
from timebuzzer import protocol as protocol
from timebuzzer.color import Color, ColorPalette
from timebuzzer.device import DeviceNotFoundError, TimeBuzzerDevice
from timebuzzer.i18n import LANGS, get_lang, set_lang, tr
from timebuzzer.protocol import ControlMessage, DialDecoder

__version__ = "1.0.0"

__all__ = [
    "LANGS",
    "Color",
    "ColorPalette",
    "ControlMessage",
    "DialDecoder",
    "DeviceNotFoundError",
    "TimeBuzzerDevice",
    "device",
    "get_lang",
    "i18n",
    "protocol",
    "set_lang",
    "tr",
    "__version__",
]
