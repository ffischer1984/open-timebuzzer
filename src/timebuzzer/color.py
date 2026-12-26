"""Color model and palette handling for the timeBuzzer LED hardware.

A :class:`Color` is an immutable 8-bit RGB value with a human readable
name.  A :class:`ColorPalette` is an ordered, cyclic collection of named
colors that can be loaded from JSON configuration files.
"""
import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Union

__all__ = ["Color", "ColorPalette"]


@dataclass(frozen=True)
class Color:
    """An immutable RGB color with a human readable name.

    The color is stored as three 8-bit channels (0..255).  For MIDI
    transmission the channels are scaled down to 7-bit values by
    :meth:`midi_components`, matching the behavior of the original
    software.

    Attributes:
        name: the human readable name of the color.
        r: the red channel (0..255).
        g: the green channel (0..255).
        b: the blue channel (0..255).

    Raises:
        ValueError: if any channel is outside 0..255.
    """

    name: str
    r: int
    g: int
    b: int

    def __post_init__(self) -> None:
        for label, channel in (("r", self.r), ("g", self.g), ("b", self.b)):
            if not 0 <= channel <= 255:
                raise ValueError(
                    f"color component {label} must be in 0..255, got {channel}")

    def __str__(self) -> str:
        return self.hex

    @property
    def hex(self) -> str:
        """The color as a lowercase ``#rrggbb`` string."""
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"

    @classmethod
    def from_hex(cls, name: str, hex_color: str) -> "Color":
        """Parse a color from a ``#rrggbb`` string.

        The leading ``#`` is optional.

        Args:
            name: the name to assign to the parsed color.
            hex_color: six hexadecimal digits, optionally prefixed ``#``.

        Returns:
            The parsed :class:`Color`.

        Raises:
            ValueError: if the string is not a valid hex color.
        """
        text = hex_color.strip().lstrip("#")
        if len(text) != 6:
            raise ValueError(
                f"invalid hex color {hex_color!r}: expected 6 hex digits")
        try:
            r = int(text[0:2], 16)
            g = int(text[2:4], 16)
            b = int(text[4:6], 16)
        except ValueError:
            raise ValueError(
                f"invalid hex color {hex_color!r}: not a hexadecimal number")
        return cls(name, r, g, b)

    def midi_components(self) -> tuple:
        """Return the three 7-bit MIDI channel values (0..127).

        Each 8-bit channel is divided by two, as the original software
        does before sending the components as Control Change values.

        Returns:
            A ``(r, g, b)`` tuple of 7-bit values.
        """
        return (self.r >> 1, self.g >> 1, self.b >> 1)


class ColorPalette:
    """An ordered, cyclic list of named colors.

    The palette is typically loaded from a JSON configuration file::

        {
          "colors": [
            {"name": "ocean", "hex": "#0077be"}
          ]
        }

    The optional ``deadband`` and ``cc_gap`` keys are accepted but
    ignored here; they configure dial behavior, not the palette.

    A palette must contain at least one color.

    Raises:
        ValueError: if the palette is empty.
    """

    def __init__(self, colors: Iterable[Color]) -> None:
        self._colors = list(colors)
        if not self._colors:
            raise ValueError("a color palette must contain at least one color")

    # -- container protocol ------------------------------------------------
    def __len__(self) -> int:
        return len(self._colors)

    def __iter__(self):
        return iter(self._colors)

    def __getitem__(self, index: int) -> Color:
        return self._colors[index]

    def __contains__(self, alias: object) -> bool:
        """Return True if a color with the given name exists.

        The comparison is case-insensitive.
        """
        return any(c.name.lower() == str(alias).lower()
                   for c in self._colors)

    def __repr__(self) -> str:
        return f"ColorPalette({self._colors!r})"

    # -- construction -------------------------------------------------------
    @classmethod
    def default(cls) -> "ColorPalette":
        """A palette with the names used in the original LED dialog."""
        return cls([
            Color.from_hex("high green", "#00ff00"),
            Color.from_hex("low green", "#00ff00"),
            Color.from_hex("greenish CYAN", "#00ff7f"),
            Color.from_hex("extreme CYAN", "#00ffff"),
            Color.from_hex("lighter or BLUISH CYAN", "#00ffff"),
            Color.from_hex("high blue CYAN", "#00ffff"),
            Color.from_hex("save blue", "#0000ff"),
            Color.from_hex("save ORCE", "#0000ff"),
            Color.from_hex("high blue", "#0000ff"),
            Color.from_hex("dark", "#080808"),
        ])

    @classmethod
    def from_json(cls, path: Union[Path, str]) -> "ColorPalette":
        """Build a palette from a JSON color file.

        Args:
            path: path to the JSON file described in the class docstring.

        Returns:
            The loaded :class:`ColorPalette`.

        Raises:
            OSError: if the file cannot be read.
            ValueError: if the file holds no colors or an invalid color.
        """
        path = Path(path)
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        colors = cls._colors_from_entries(data.get("colors", []))
        if not colors:
            raise ValueError(f"no colors found in {path}")
        return cls(colors)

    @classmethod
    def from_dialog_path(cls, path: Union[Path, str]) -> "ColorPalette":
        """Parse colors from a saved WLED color-preset file.

        The dialog saves each color with a name (e.g. "PLA") and formats
        the color as ``#RRGGBB``.  Both a plain JSON list and a JSON
        object are understood::

            [
              {"name": "PLA", "hex": "#ffffff"}
            ]

            {"colors": {"PLA": "#ffffff"}}

        Args:
            path: path to the preset file.

        Returns:
            The loaded :class:`ColorPalette`.

        Raises:
            FileNotFoundError: if the file does not exist.
            ValueError: if the file holds no colors or an invalid color.
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"file not found: {path}")

        data = json.loads(path.read_text(encoding="utf-8"))

        colors: list = []
        if isinstance(data, list):
            colors = cls._colors_from_entries(data)
        elif isinstance(data, dict):
            nested = data.get("colors", data)
            if isinstance(nested, dict):
                # {"colors": {"PLA": "#ffffff"}} or a bare name->hex map
                colors = [Color.from_hex(name, str(value))
                          for name, value in nested.items()]
            elif isinstance(nested, list):
                colors = cls._colors_from_entries(nested)

        if not colors:
            raise ValueError(f"no colors found in {path}")
        return cls(colors)

    @staticmethod
    def _colors_from_entries(entries: Iterable[dict]) -> list:
        """Build colors from ``{"name": ..., "hex": ...}`` mappings."""
        return [
            Color.from_hex(str(entry.get("name", "unknown")),
                           str(entry.get("hex", "#ff0000")))
            for entry in entries
        ]

    # -- lookup -------------------------------------------------------------
    def source_for(self, name: str) -> Color:
        """Return the color with the given name.

        The comparison is case-insensitive.  If the name is unknown the
        first color of the palette is returned instead; use
        :meth:`resolve` for strict lookup with suggestions.
        """
        for color in self._colors:
            if color.name.lower() == name.lower():
                return color
        return self._colors[0]

    def by_index(self, index: int) -> Color:
        """Return the color at a position, with wrap-around.

        Negative indices and positions beyond the palette length wrap
        around cyclically.
        """
        return self._colors[index % len(self._colors)]

    def index_of(self, alias: str) -> int:
        """Return the position of a color by name.

        Args:
            alias: the color name; the comparison is case-insensitive.

        Returns:
            The index of the first matching color.

        Raises:
            ValueError: if no color carries the given name.
        """
        for i, color in enumerate(self._colors):
            if color.name.lower() == alias.lower():
                return i
        raise ValueError(f"{alias!r} not in color list")

    @property
    def names(self) -> list:
        """A list of all color names in the palette."""
        return [c.name for c in self._colors]

    def resolve(self, alias: object) -> Color:
        """Return the palette color matching ``alias``.

        An exact, case-insensitive name match wins.  If ``alias`` instead
        reads as an ``"r,g,b"`` triplet or a ``#rrggbb`` hex code and no
        name matches, the error message suggests the closest palette
        colors for each reading.

        Args:
            alias: a color name, hex code or RGB triplet.

        Returns:
            The matching :class:`Color`.

        Raises:
            ValueError: if no palette color matches.
        """
        if alias in self:
            return self.source_for(str(alias))

        text = str(alias).strip()
        suggestions = self._suggestions(text)
        if suggestions:
            raise ValueError(
                f"{alias!r} is not in the palette "
                f"(did you mean one of these?)\n"
                + "\n".join(f"  {s}" for s in suggestions))

        raise ValueError(
            f"{alias!r} not in color list {self.names}")

    def _suggestions(self, text: str) -> list:
        """Suggest palette colors for an unknown alias.

        The alias is re-read as an ``"r,g,b"`` triplet and as a hex
        color; for each readable interpretation the closest palette
        color is reported.

        Args:
            text: the stripped alias string.

        Returns:
            A list of human readable suggestion lines (possibly empty).
        """
        suggestions = []

        # Reading 1: an "r,g,b" triplet.
        if "," in text:
            try:
                r, g, b = (int(part.strip(), 10)
                           for part in text.split(","))
                suggestions.append(self._describe_nearest(r, g, b))
            except ValueError:
                pass

        # Reading 2: a "#rrggbb" hex color.
        hex_part = text.lstrip("#")
        if len(hex_part) == 6:
            try:
                r = int(hex_part[0:2], 16)
                g = int(hex_part[2:4], 16)
                b = int(hex_part[4:6], 16)
                suggestions.append(self._describe_nearest(r, g, b))
            except ValueError:
                pass

        return suggestions

    def _describe_nearest(self, r: int, g: int, b: int) -> str:
        """Describe the palette color closest to the given 8-bit RGB."""
        color, distance = self._nearest(r, g, b)
        return f"(d={distance // 256}) {color.name} = {color.hex}"

    def _nearest(self, r: int, g: int, b: int) -> tuple:
        """Return the palette color closest to the given 8-bit RGB.

        Args:
            r: the red channel (0..255).
            g: the green channel (0..255).
            b: the blue channel (0..255).

        Returns:
            A ``(color, squared_distance)`` pair; the distance is the
            squared Euclidean distance in RGB space.
        """
        best = None
        for color in self._colors:
            dist = ((color.r - r) ** 2 + (color.g - g) ** 2
                    + (color.b - b) ** 2)
            if best is None or dist < best[0]:
                best = (dist, color)
        distance, color = best
        return color, distance
