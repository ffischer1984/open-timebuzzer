"""Unit tests for the timebuzzer SDK and CLI.

Run from the project root with the package importable, e.g.::

    PYTHONPATH=src python -m unittest discover -s tests -v
"""
import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest import mock

from timebuzzer import (
    Color,
    ColorPalette,
    ControlMessage,
    DialDecoder,
    DeviceNotFoundError,
    TimeBuzzerDevice,
    __version__,
)
from timebuzzer import cli, protocol
from timebuzzer.i18n import _TRANSLATIONS, get_lang, set_lang, tr


class ColorTest(unittest.TestCase):
    """Tests for :class:`timebuzzer.color.Color`."""

    def test_from_hex(self):
        color = Color.from_hex("ocean", "#0077be")
        self.assertEqual((color.r, color.g, color.b), (0, 119, 190))
        self.assertEqual(color.hex, "#0077be")
        self.assertEqual(str(color), "#0077be")

    def test_from_hex_without_hash(self):
        self.assertEqual(Color.from_hex("x", "ff0000").hex, "#ff0000")

    def test_from_hex_wrong_length(self):
        with self.assertRaises(ValueError):
            Color.from_hex("x", "#12345")

    def test_from_hex_invalid_digits(self):
        with self.assertRaises(ValueError):
            Color.from_hex("x", "#gggggg")

    def test_channel_range_validation(self):
        for channel in (-1, 256):
            with self.assertRaises(ValueError):
                Color("x", channel, 0, 0)
            with self.assertRaises(ValueError):
                Color("x", 0, channel, 0)
            with self.assertRaises(ValueError):
                Color("x", 0, 0, channel)

    def test_midi_components_scale_to_7_bit(self):
        self.assertEqual(
            Color("x", 255, 254, 1).midi_components(), (127, 127, 0))

    def test_is_immutable(self):
        color = Color("x", 1, 2, 3)
        with self.assertRaises(FrozenInstanceError):
            color.r = 9  # type: ignore[misc]


class ColorPaletteTest(unittest.TestCase):
    """Tests for :class:`timebuzzer.color.ColorPalette`."""

    def setUp(self):
        self.palette = ColorPalette([
            Color.from_hex("red", "#ff0000"),
            Color.from_hex("blue", "#0000ff"),
        ])

    def test_container_protocol(self):
        self.assertEqual(len(self.palette), 2)
        self.assertEqual([c.name for c in self.palette], ["red", "blue"])
        self.assertEqual(self.palette[0].name, "red")
        self.assertIn("ColorPalette(", repr(self.palette))

    def test_empty_palette_rejected(self):
        with self.assertRaises(ValueError):
            ColorPalette([])

    def test_default_palette(self):
        palette = ColorPalette.default()
        self.assertEqual(len(palette), 10)
        self.assertIn("dark", palette.names)

    def test_contains_is_case_insensitive(self):
        self.assertIn("RED", self.palette)
        self.assertNotIn("green", self.palette)

    def test_source_for_hit_and_miss(self):
        self.assertEqual(self.palette.source_for("BLUE").name, "blue")
        # unknown names fall back to the first color
        self.assertEqual(self.palette.source_for("nope").name, "red")

    def test_by_index_wraps_around(self):
        self.assertEqual(self.palette.by_index(2).name, "red")
        self.assertEqual(self.palette.by_index(-1).name, "blue")

    def test_index_of(self):
        self.assertEqual(self.palette.index_of("bLuE"), 1)
        with self.assertRaises(ValueError):
            self.palette.index_of("green")

    def test_names(self):
        self.assertEqual(self.palette.names, ["red", "blue"])

    def test_resolve_exact_name(self):
        self.assertEqual(self.palette.resolve("RED").hex, "#ff0000")

    def test_resolve_suggests_for_hex(self):
        with self.assertRaises(ValueError) as ctx:
            self.palette.resolve("#ff0001")
        message = str(ctx.exception)
        self.assertIn("did you mean", message)
        self.assertIn("red = #ff0000", message)

    def test_resolve_suggests_for_triplet(self):
        with self.assertRaises(ValueError) as ctx:
            self.palette.resolve("1,1,1")
        self.assertIn("did you mean", str(ctx.exception))

    def test_resolve_unknown_plain_name(self):
        with self.assertRaises(ValueError) as ctx:
            self.palette.resolve("nope")
        self.assertIn("not in color list", str(ctx.exception))

    def test_from_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "colors.json"
            path.write_text(json.dumps({
                "colors": [{"name": "ocean", "hex": "#0077be"}],
                "deadband": 5,
                "cc_gap": 3,
            }), encoding="utf-8")
            palette = ColorPalette.from_json(path)
        self.assertEqual(palette.names, ["ocean"])

    def test_from_json_without_colors(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "colors.json"
            path.write_text('{"colors": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                ColorPalette.from_json(path)

    def test_from_json_missing_file(self):
        with self.assertRaises(OSError):
            ColorPalette.from_json("/nonexistent/colors.json")

    def _dialog(self, data):
        tmp = tempfile.TemporaryDirectory()
        path = Path(tmp.name) / "presets.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        self.addCleanup(tmp.cleanup)
        return path

    def test_from_dialog_list_form(self):
        path = self._dialog([{"name": "PLA", "hex": "#ffffff"}])
        self.assertEqual(ColorPalette.from_dialog_path(path).names, ["PLA"])

    def test_from_dialog_nested_mapping_form(self):
        path = self._dialog({"colors": {"PLA": "#ffffff"}})
        self.assertEqual(ColorPalette.from_dialog_path(path).names, ["PLA"])

    def test_from_dialog_bare_mapping_form(self):
        path = self._dialog({"PLA": "#ffffff"})
        self.assertEqual(ColorPalette.from_dialog_path(path).names, ["PLA"])

    def test_from_dialog_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            ColorPalette.from_dialog_path("/nonexistent/presets.json")


class ProtocolTest(unittest.TestCase):
    """Tests for :mod:`timebuzzer.protocol`."""

    def test_control_message_construction(self):
        # Regression: a hand-written __init__ once shadowed the
        # dataclass-generated constructor and broke keyword creation.
        msg = ControlMessage(control=protocol.POSITION_CC, value=42)
        self.assertEqual(msg.control, 80)
        self.assertEqual(msg.value, 42)

    def test_event_flags(self):
        dial = ControlMessage(protocol.POSITION_CC, 10)
        touch = ControlMessage(protocol.TOUCH_CC, 1)
        press = ControlMessage(protocol.PRESS_CC, protocol.PRESS_ACTIVE)
        self.assertTrue(dial.is_dial())
        self.assertFalse(dial.is_touch())
        self.assertTrue(touch.is_touch())
        self.assertTrue(press.is_press())
        self.assertTrue(press.is_button_active())

    def test_button_active_requires_press_value(self):
        msg = ControlMessage(protocol.PRESS_CC, 0)
        self.assertTrue(msg.is_press())
        self.assertFalse(msg.is_button_active())

    def test_constants(self):
        self.assertEqual(protocol.CHANNEL, 11)
        self.assertEqual(protocol.LED_COUNT, 3)
        self.assertEqual(protocol.MAX_VALUE, 127)
        self.assertEqual(protocol.DEFAULT_DEADBAND, 2)
        self.assertEqual(protocol.LED_BASE_CC, 70)


class DialDecoderTest(unittest.TestCase):
    """Tests for :class:`timebuzzer.protocol.DialDecoder`."""

    def test_first_feed_seeds_without_step(self):
        decoder = DialDecoder()
        self.assertIsNone(decoder.feed(50))

    def test_jitter_below_deadband_ignored(self):
        decoder = DialDecoder()
        decoder.feed(50)
        self.assertIsNone(decoder.feed(51))  # delta 1 < deadband 2

    def test_steps_up_and_down(self):
        decoder = DialDecoder()
        decoder.feed(50)
        self.assertEqual(decoder.feed(53), 1)
        self.assertEqual(decoder.feed(51), -1)

    def test_deadband_boundary_counts_as_step(self):
        decoder = DialDecoder(deadband=2)
        decoder.feed(10)
        self.assertEqual(decoder.feed(12), 1)  # delta == deadband

    def test_deadband_at_least_one(self):
        self.assertEqual(DialDecoder(deadband=0).deadband, 1)

    def test_reset_reseeds(self):
        decoder = DialDecoder()
        decoder.feed(50)
        decoder.reset()
        self.assertIsNone(decoder.feed(60))

    def test_out_of_range_values_clamped(self):
        decoder = DialDecoder()
        decoder.feed(0)
        self.assertEqual(decoder.feed(200), 1)  # clamped to 127


class DeviceTest(unittest.TestCase):
    """Tests for :class:`timebuzzer.device.TimeBuzzerDevice` (mocked)."""

    PORT = "timeBuzzer MIDI 1"

    def _open_device(self):
        """Open a device with fully mocked mido ports."""
        in_port = mock.MagicMock()
        out_port = mock.MagicMock()
        patches = [
            mock.patch("timebuzzer.device.mido.get_input_names",
                       return_value=[self.PORT]),
            mock.patch("timebuzzer.device.mido.open_input",
                       return_value=in_port),
            mock.patch("timebuzzer.device.mido.get_output_names",
                       return_value=[self.PORT]),
            mock.patch("timebuzzer.device.mido.open_output",
                       return_value=out_port),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return in_port, out_port

    def test_open_without_ports_raises(self):
        with mock.patch("timebuzzer.device.mido.get_input_names",
                        return_value=[]):
            with self.assertRaises(DeviceNotFoundError):
                TimeBuzzerDevice().open()

    def test_send_color_emits_scaled_cc_messages(self):
        _, out_port = self._open_device()
        with TimeBuzzerDevice() as device:
            device.send_color(Color("t", 255, 128, 0), led=1)
        calls = out_port.send.call_args_list
        self.assertEqual(len(calls), 3)
        for call, control, value in zip(calls, (73, 74, 75), (127, 64, 0)):
            msg = call.args[0]
            self.assertEqual(msg.type, "control_change")
            self.assertEqual(msg.channel, protocol.CHANNEL)
            self.assertEqual(msg.control, control)
            self.assertEqual(msg.value, value)

    def test_send_color_rejects_unknown_led(self):
        self._open_device()
        with TimeBuzzerDevice() as device:
            with self.assertRaises(ValueError):
                device.send_color(Color("t", 0, 0, 0), led=protocol.LED_COUNT)

    def test_events_yield_only_control_changes(self):
        in_port, _ = self._open_device()
        in_port.__iter__.return_value = iter([
            mock.MagicMock(type="control_change", control=80, value=7),
            mock.MagicMock(type="note_on", note=60),
            mock.MagicMock(type="control_change", control=82, value=127),
        ])
        with TimeBuzzerDevice() as device:
            events = list(device.events())
        self.assertEqual([(e.control, e.value) for e in events],
                         [(80, 7), (82, 127)])

    def test_close_is_idempotent(self):
        in_port, out_port = self._open_device()
        device = TimeBuzzerDevice()
        device.open()
        device.close()
        device.close()
        self.assertTrue(in_port.close.called)
        self.assertTrue(out_port.close.called)

    def test_use_without_open_raises(self):
        device = TimeBuzzerDevice()
        with self.assertRaises(RuntimeError):
            device.send_color(Color("t", 0, 0, 0))
        with self.assertRaises(RuntimeError):
            list(device.events())


class I18nTest(unittest.TestCase):
    """Tests for :mod:`timebuzzer.i18n`."""

    def setUp(self):
        self.addCleanup(set_lang, "de")

    def test_default_language_is_german(self):
        set_lang(None)
        self.assertEqual(get_lang(), "de")

    def test_set_lang_and_tr(self):
        set_lang("en")
        self.assertEqual(get_lang(), "en")
        self.assertEqual(tr("color_selector.quit"), "Stopped.")

    def test_env_var_override(self):
        set_lang("de")
        with mock.patch.dict(os.environ, {"TIMEBUZZER_LANG": "en"}):
            set_lang(None)
        self.assertEqual(get_lang(), "en")

    def test_unknown_language_falls_back_to_german(self):
        set_lang("xx")
        self.assertEqual(get_lang(), "de")

    def test_format_specifiers(self):
        self.assertEqual(tr("sniff.sniffing", seconds=10.0),
                         "Sniffe 10s ...")
        self.assertEqual(
            tr("led_dial.dial_changed", position=42, hex="#2a00ff"),
            "Drehrad: Stellung  42 -> #2a00ff")

    def test_unknown_key_returns_key(self):
        self.assertEqual(tr("does.not.exist"), "does.not.exist")

    def test_missing_placeholder_stays_literal(self):
        text = tr("color_selector.logged", time="T")
        self.assertIn("{name}", text)
        self.assertIn("{hex}", text)

    def test_catalog_is_complete_and_used(self):
        """Every catalog key exists in both languages and is used by a
        source file; every tr() call in the sources has a catalog key."""
        root = Path(__file__).resolve().parent.parent
        sources = sorted((root / "src" / "timebuzzer").glob("*.py"))
        sources += sorted((root / "examples").glob("*.py"))
        used = set()
        for path in sources:
            text = path.read_text(encoding="utf-8")
            used |= set(re.findall(r'(?<![\w.])tr\(\s*"([^"]+)"', text))
        self.assertTrue(used, "keine tr()-Aufrufe gefunden")
        for key in used:
            self.assertIn(key, _TRANSLATIONS["de"], f"fehlt in de: {key}")
            self.assertIn(key, _TRANSLATIONS["en"], f"fehlt in en: {key}")
        for key in _TRANSLATIONS["de"]:
            self.assertIn(key, used, f"ungutzter Key: {key}")
        self.assertEqual(set(_TRANSLATIONS["de"]), set(_TRANSLATIONS["en"]))


class CliTest(unittest.TestCase):
    """Tests for :mod:`timebuzzer.cli` (no MIDI hardware required)."""

    def setUp(self):
        # cli.main() calls set_lang(args.lang); None falls back to the
        # TIMEBUZZER_LANG env var, so drive the tests through it.
        env = mock.patch.dict(os.environ, {"TIMEBUZZER_LANG": "en"})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(set_lang, "de")

    def test_list_default_german_by_default(self):
        # Without the env var the CLI output is German (catalog default).
        with mock.patch.dict(os.environ):
            os.environ.pop("TIMEBUZZER_LANG", None)
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli.main(["list"])
        self.assertEqual(rc, 0)
        self.assertIn("10 Farben aus eingebauter Standard-Palette",
                      out.getvalue())

    def test_list_default_palette(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli.main(["list"])
        self.assertEqual(rc, 0)
        self.assertIn("10 colors from built-in default palette",
                      out.getvalue())
        self.assertIn("high green", out.getvalue())

    def test_list_from_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "colors.json"
            path.write_text(json.dumps(
                {"colors": [{"name": "ocean", "hex": "#0077be"}]}),
                encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli.main(["list", "--config", str(path)])
        self.assertEqual(rc, 0)
        self.assertIn("ocean", out.getvalue())
        self.assertIn("#0077be", out.getvalue())

    def test_set_unknown_color_fails_cleanly(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = cli.main(["set", "definitely-not-a-color"])
        self.assertEqual(rc, 1)
        self.assertIn("error:", err.getvalue())

    def test_lang_flag_overrides_env_var(self):
        # --lang en must win over TIMEBUZZER_LANG=de.
        with mock.patch.dict(os.environ, {"TIMEBUZZER_LANG": "de"}):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli.main(["list", "--lang", "en"])
        self.assertEqual(rc, 0)
        self.assertIn("10 colors from", out.getvalue())
        self.assertEqual(get_lang(), "en")

    def test_help_exits_zero(self):
        out = io.StringIO()
        with redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        for command in ("list", "set", "dial", "sniff"):
            self.assertIn(command, out.getvalue())

    def test_missing_command_exits_two(self):
        with self.assertRaises(SystemExit) as ctx:
            cli.main([])
        self.assertEqual(ctx.exception.code, 2)

    def test_version(self):
        out = io.StringIO()
        with redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(__version__, out.getvalue())

    def test_module_version_matches_package(self):
        self.assertEqual(__version__, "1.0.0")


if __name__ == "__main__":
    unittest.main()
