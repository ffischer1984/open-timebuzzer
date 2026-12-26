#!/usr/bin/env python3
"""Beispielprogramm für das timeBuzzer-Gerät.

Es zeigt die drei gewünschten Funktionen:
  1. LED einschalten   -> initiale Farbe senden (LED "an")
  2. Farbe einstellen  -> Drehrad (Position) -> Farbe -> LED
  3. Event feuern       -> Tasterdruck -> aktuelle Farbe + Zeitstempel

MIDI-Protokoll (aus der dekomprimierten buzzerHardware.jsuebernommen):
  Status-Byte 0xBB = Control Change auf Kanal 11.
  Datenbyte 1 = CC-Nummer, Datenbyte 2 = Wert.

  Gerät -> PC:
    [0xBB, 80, pos]   Drehrad: absolute Stellung 0..127
    [0xBB, 81, 0/1]   Touch-Fläche
    [0xBB, 82, 127]   Taster: 127 = gedrückt (PRESS_ACTIVE)

  PC -> Gerät (LED-Farbe), pro LED drei aufeinanderfolgende CCs:
    LED 0: CC 70=R, 71=G, 72=B
    LED 1: CC 73=R, 74=G, 75=B
    LED 2: CC 76=R, 77=G, 78=B
  Der Wert ist die Farbkomponente (0..255) geteilt durch 2 -> 0..127.
"""
import time

import mido
import colorsys

from timebuzzer.i18n import set_lang, tr

DEVICE = "timeBuzzer"

# --- Konstanten des Protokolls (Spiegel der JS- Konstanten) ---
CC_POSITION = 80   # Drehrad (Position)
CC_TOUCH = 81      # Touch-Fläche
CC_PRESS = 82      # Taster
PRESS_ACTIVE = 127  # Wert, bei dem der Taster als gedrückt gilt

LED_BASE = 70      # erste CC-Nummer je LED; pro LED +3 für R/G/B


def set_led_color(out, led, r, g, b):
    """Schreibt eine RGB-Farbe (je Kanal 0..255) auf die LED.

    Die Farbe wird auf 7-Bit-MIDI-Werte (0..127) skaliert (Wert = Farbe / 2),
    genau wie es die Original-Software tut.
    """
    for offset, component in enumerate((r, g, b)):
        out.send(mido.Message("control_change", channel=11,
                               control=LED_BASE + 3 * led + offset,
                               value=component >> 1))


def position_to_color(position):
    """Bildet die Drehrad-Stellung (0..127) auf eine Farbe am Farbkreis ab."""
    hue = (position % 128) / 128.0          # 0..1 als Tonwert
    r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
    return int(r * 255), int(g * 255), int(b * 255)


def color_hex(r, g, b):
    """Farbe als menschenlesbare HEX-Angabe (z. B. '#ff0000')."""
    return f"#{r:02x}{g:02x}{b:02x}"


def open_port(name, mode):
    """Öffnet den ersten MIDI-Port, dessen Name das Gerät enthält."""
    getter = mido.get_input_names if mode == "in" else mido.get_output_names
    for port in getter():
        if DEVICE in port:
            print(tr("led_dial.open", mode=mode, port=port))
            return (mido.open_input(port) if mode == "in"
                    else mido.open_output(port))
    print(tr("led_dial.no_port", mode=mode, device=DEVICE))
    return None


def main() -> int:
    set_lang(None)
    in_port = open_port(DEVICE, "in")
    out_port = open_port(DEVICE, "out")
    if in_port is None or out_port is None:
        return 1

    # Startfarbe festlegen, wenn kein Drehrad angeschlossen ist.
    position = 0
    r, g, b = position_to_color(position)
    set_led_color(out_port, 0, r, g, b)          # LED "einschalten"
    print(tr("led_dial.active", color=color_hex(r, g, b)))

    # Main-Loop: auf MIDI-Nachrichten des Geräts hören.
    print(tr("led_dial.wait"))
    try:
        while True:
            for msg in in_port.iter_pending():
                if msg.type != "control_change":
                    continue
                cc, value = msg.control, msg.value

                if cc == CC_POSITION:
                    # Drehrad gedreht -> neue Farbe aus der Stellung ableiten.
                    if value != position:
                        position = value
                        r, g, b = position_to_color(position)
                        set_led_color(out_port, 0, r, g, b)
                        print(tr("led_dial.dial_changed", position=position,
                                 hex=color_hex(r, g, b)))

                elif cc == CC_TOUCH:
                    # Touch-Fläche berührt / nicht berührt.
                    print(tr("led_dial.touch_active") if value
                          else tr("led_dial.touch_released"))

                elif cc == CC_PRESS:
                    # Taster gedrückt -> Event feuern (Farbe + Zeitstempel).
                    if value == PRESS_ACTIVE:
                        timestamp = time.time()
                        print(tr("led_dial.press", timestamp=timestamp,
                                 hex=color_hex(r, g, b)))
                    else:
                        print(tr("led_dial.release"))

            time.sleep(0.005)
    except KeyboardInterrupt:
        pass
    finally:
        in_port.close()
        out_port.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())