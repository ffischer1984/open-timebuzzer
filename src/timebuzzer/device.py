"""MIDI transport for the timeBuzzer device.

:class:`TimeBuzzerDevice` wraps the ``mido`` ports of a single device:
one input port that reports dial, touch and button events as
:class:`~timebuzzer.protocol.ControlMessage` values, and one output port
that drives the device LEDs.

Example::

    from timebuzzer import Color, TimeBuzzerDevice

    with TimeBuzzerDevice() as device:
        device.send_color(Color.from_hex("ocean", "#0077be"))
        for event in device:
            print(event)
"""
from collections.abc import Iterator
from typing import Any, Optional

import mido

from timebuzzer.color import Color
from timebuzzer.protocol import (
    CHANNEL,
    LED_BASE_CC,
    LED_COUNT,
    ControlMessage,
)

__all__ = ["DEFAULT_DEVICE_NAME", "DeviceNotFoundError", "TimeBuzzerDevice"]

#: Substring that identifies the device's MIDI port names.
DEFAULT_DEVICE_NAME = "timeBuzzer"


class DeviceNotFoundError(RuntimeError):
    """Raised when no MIDI port for a timeBuzzer device is available."""


class TimeBuzzerDevice:
    """A bidirectional connection to a single timeBuzzer device.

    The device exposes one MIDI input and one MIDI output port whose
    names contain :data:`DEFAULT_DEVICE_NAME`.  All communication uses
    plain Control Change messages on :data:`~timebuzzer.protocol.CHANNEL`.

    The instance can be used as a context manager; leaving the block
    closes both ports.  Iterating the device yields its incoming
    :class:`~timebuzzer.protocol.ControlMessage` events and blocks while
    waiting for the next message.

    Args:
        device_name: substring that must appear in the device's MIDI
            port names.
    """

    def __init__(self, device_name: str = DEFAULT_DEVICE_NAME) -> None:
        self._device_name = device_name
        self._in_port: Optional[Any] = None
        self._out_port: Optional[Any] = None

    @property
    def device_name(self) -> str:
        """The port-name substring this device looks for."""
        return self._device_name

    @property
    def input_port(self) -> Any:
        """The underlying ``mido`` input port (advanced use).

        Raises:
            RuntimeError: if the device has not been opened.
        """
        self._require("input")
        return self._in_port

    def open(self, *, need_output: bool = True) -> "TimeBuzzerDevice":
        """Open the device's MIDI ports.

        Args:
            need_output: also open the output port; pass :data:`False`
                for receive-only use (e.g. message sniffing).

        Returns:
            This device, for chaining.

        Raises:
            DeviceNotFoundError: if a required port is not available.
        """
        self._in_port = self._find_and_open(mido.get_input_names,
                                            mido.open_input, "input")
        if need_output:
            self._out_port = self._find_and_open(mido.get_output_names,
                                                 mido.open_output, "output")
        return self

    def close(self) -> None:
        """Close both ports.  Calling this more than once is harmless."""
        for port in (self._in_port, self._out_port):
            if port is not None:
                port.close()
        self._in_port = None
        self._out_port = None

    def __enter__(self) -> "TimeBuzzerDevice":
        return self.open()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def __iter__(self) -> Iterator[ControlMessage]:
        """Yield incoming control messages; see :meth:`events`."""
        return self.events()

    def events(self) -> Iterator[ControlMessage]:
        """Yield :class:`~timebuzzer.protocol.ControlMessage` events.

        Blocks while waiting for messages.  MIDI message types other
        than Control Change are silently ignored.

        Raises:
            RuntimeError: if the device has not been opened.
        """
        self._require("input")
        for msg in self._in_port:
            if msg.type == "control_change":
                yield ControlMessage(msg.control, msg.value)

    def send_color(self, color: Color, led: int = 0) -> None:
        """Send a color to one of the device LEDs.

        Each 8-bit channel is scaled to a 7-bit MIDI value (divided by
        two) and sent as three consecutive Control Change messages
        starting at ``LED_BASE_CC + 3 * led``, matching the original
        software.

        Args:
            color: the color to display.
            led: the LED index (0..:data:`~timebuzzer.protocol.LED_COUNT`-1).

        Raises:
            RuntimeError: if the device has not been opened with output.
            ValueError: if ``led`` is out of range.
        """
        self._require("output")
        if not 0 <= led < LED_COUNT:
            raise ValueError(f"led must be in 0..{LED_COUNT - 1}, got {led}")
        for offset, component in enumerate(color.midi_components()):
            self._out_port.send(mido.Message(
                "control_change", channel=CHANNEL,
                control=LED_BASE_CC + 3 * led + offset,
                value=component))

    # -- internals ----------------------------------------------------------
    def _find_and_open(self, name_getter, port_opener, kind: str) -> Any:
        """Open the first port whose name contains the device name."""
        names = name_getter()
        for name in names:
            if self._device_name in name:
                return port_opener(name)
        available = ", ".join(names) if names else "none"
        raise DeviceNotFoundError(
            f"no MIDI {kind} port containing "
            f"{self._device_name!r} found (available: {available})")

    def _require(self, kind: str) -> None:
        """Raise RuntimeError if the requested port direction is closed."""
        port = self._in_port if kind == "input" else self._out_port
        if port is None:
            raise RuntimeError(
                f"device is not open for {kind} (call open() first)")
