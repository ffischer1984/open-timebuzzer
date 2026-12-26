#!/usr/bin/env python3
"""Sendet definierte MIDI-Kommandos an ein Gerät und lauscht auf Antworten.

Wird für die Protokoll-Recherche des timeBuzzer genutzt.
"""
import sys
import time

import mido

PORT = "timeBuzzer"


def send(out, *msgs):
    for m in msgs:
        out.send(m)
    out.flush() if hasattr(out, "flush") else None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    mode = sys.argv[1]

    in_port = mido.open_input(PORT)
    out_port = mido.open_output(PORT)

    if mode == "pc":
        # Program Change: alle 128 Programmwechsel senden, dann 10s lauschen
        for pc in range(128):
            send(out_port, mido.Message("program_change", channel=11, program=pc))
            time.sleep(0.05)
    elif mode == "note":
        # Note an: Kanal 11, Note 60 an
        send(out_port, mido.Message("note_on", channel=11, note=60, velocity=127))
    elif mode == "noteoff":
        send(out_port, mido.Message("note_off", channel=11, note=60, velocity=0))
    elif mode == "cc":
        # CC senden: param 1 = CC-Nr, param 2 = Wert
        cc, val = int(sys.argv[2]), int(sys.argv[3])
        send(out_port, mido.Message("control_change", channel=11, control=cc, value=val))
    elif mode == "sysex":
        # Rohe SysEx-Payload senden (hex, ohne F0/fi)
        data = bytes.fromhex(sys.argv[2].replace(" ", ""))
        send(out_port, mido.Message("sysex", data=data))
    elif mode == "clock":
        # 10s lang MIDI-Taktcontinue als Test
        t_end = time.monotonic() + 10
        while time.monotonic() < t_end:
            send(out_port, mido.Message("clock"))
            time.sleep(0.01)

    # 10 Sekunden lauschen, was das Gerät antwortet
    t0 = time.monotonic()
    while time.monotonic() - t0 < 10:
        for msg in in_port.iter_pending():
            print(f"[{time.monotonic()-t0:6.3f}s] {msg!r}")
        time.sleep(0.005)

    in_port.close()
    out_port.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())