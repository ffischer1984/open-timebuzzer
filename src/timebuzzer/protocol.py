"""MIDI protocol constants and message model for the timeBuzzer device.

The device communicates over plain MIDI Control Change messages on
:data:`CHANNEL`.  The hardware reports its rotary dial, touch surface and
push button through three input control changes, and expects the host to
drive its LEDs through three consecutive control changes per LED.

This module is deliberately free of third-party dependencies: it models
the protocol only.  MIDI transport lives in :mod:`timebuzzer.device`.
"""
from dataclasses import dataclass
from typing import Optional

__all__ = [
    "CHANNEL",
    "POSITION_CC",
    "TOUCH_CC",
    "PRESS_CC",
    "PRESS_ACTIVE",
    "LED_BASE_CC",
    "LED_COUNT",
    "MAX_VALUE",
    "DEFAULT_DEADBAND",
    "ControlMessage",
    "DialDecoder",
]

#: MIDI channel used for all communication with the device.
CHANNEL = 11

#: Control change number that reports the rotary dial position (0..127).
POSITION_CC = 80

#: Control change number that reports the touch surface state.
TOUCH_CC = 81

#: Control change number that reports the push-button state.
PRESS_CC = 82

#: Control change value at which the push-button counts as pressed.
PRESS_ACTIVE = 127

#: First control change number of the first LED; every LED takes three
#: consecutive control changes for its R, G and B component.
LED_BASE_CC = 70

#: Number of RGB LEDs on the device.
LED_COUNT = 3

#: Largest value that fits into one MIDI data byte (0..127).
MAX_VALUE = 127

#: Default rotary-dial deadband: movements smaller than this many units
#: are treated as jitter and do not change the selected slot.
DEFAULT_DEADBAND = 2


@dataclass(frozen=True)
class ControlMessage:
    """A single MIDI Control Change message received from the device.

    Attributes:
        control: the control change number; compare against
            :data:`POSITION_CC`, :data:`TOUCH_CC` or :data:`PRESS_CC`.
        value: the 7-bit data value (0..127).
    """

    control: int
    value: int

    def is_dial(self) -> bool:
        """Return True if this message reports a dial position."""
        return self.control == POSITION_CC

    def is_touch(self) -> bool:
        """Return True if this message reports the touch surface."""
        return self.control == TOUCH_CC

    def is_press(self) -> bool:
        """Return True if this message reports the push button."""
        return self.control == PRESS_CC

    def is_button_active(self) -> bool:
        """Return True if the message reports the button in the pressed
        state (control :data:`PRESS_CC` with value :data:`PRESS_ACTIVE`)."""
        return self.control == PRESS_CC and self.value == PRESS_ACTIVE


class DialDecoder:
    """Direction-aware incremental decoder for the rotary dial.

    The device reports the dial position as an absolute value 0..127 in a
    :data:`POSITION_CC` message.  Mapping that value straight onto a
    palette slot would make "one step back" ambiguous at the wrap-around
    boundary of the dial, so this decoder reports the *direction* of every
    meaningful movement instead:

    * the first value seen seeds the decoder and yields :data:`None`;
    * movements smaller than ``deadband`` units are jitter and yield
      :data:`None`;
    * any larger movement yields ``+1`` (clockwise) or ``-1``
      (counter-clockwise).

    Callers map the returned steps onto their own cyclic option space::

        decoder = DialDecoder(deadband=2)
        step = decoder.feed(msg.value)
        if step is not None:
            slot = (slot + step) % len(palette)

    Attributes:
        deadband: minimum movement (in dial units) that counts as a step;
            always at least 1.
    """

    def __init__(self, deadband: int = DEFAULT_DEADBAND) -> None:
        self.deadband = max(1, int(deadband))
        self._last_value: Optional[int] = None

    def feed(self, value: int) -> Optional[int]:
        """Feed one raw dial value into the decoder.

        Args:
            value: the raw dial position (0..127); out-of-range values are
                clamped before evaluation.

        Returns:
            ``+1`` for a clockwise step, ``-1`` for a counter-clockwise
            step, or :data:`None` when the movement was the initial
            sample or stayed below the deadband.
        """
        value = max(0, min(MAX_VALUE, value))
        if self._last_value is None:
            self._last_value = value
            return None
        delta = value - self._last_value
        if abs(delta) < self.deadband:
            return None  # below the deadband: jitter, ignore
        self._last_value = value
        return 1 if delta > 0 else -1

    def reset(self) -> None:
        """Forget the last accepted value; the next :meth:`feed` re-seeds."""
        self._last_value = None

    def __repr__(self) -> str:
        return (f"DialDecoder(deadband={self.deadband}, "
                f"last_value={self._last_value!r})")
