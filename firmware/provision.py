"""Save Wi-Fi settings on a flashed BirdPanel over a local USB serial port."""

import argparse
import getpass
import sys
import time
import warnings

import serial
from serial.tools import list_ports


def wait_for(port, markers, timeout):
    """Match device messages privately. Never forward serial output to the terminal."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        line = port.readline().strip()
        for marker in markers:
            if line.startswith(marker):
                return marker
    return None


def credentials():
    ssid = input("2.4 GHz Wi-Fi network name: ").encode("utf-8")
    # getpass normally falls back to echoing input when there is no terminal.
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("Wi-Fi password (blank for an open network): ").encode("utf-8")
    if not 1 <= len(ssid) <= 32 or len(key) > 64:
        raise ValueError("Use a 1–32 byte network name and a password of at most 64 bytes.")
    if any(b in ssid + key for b in (0, 9, 10, 13)):
        raise ValueError("The serial protocol cannot carry tabs, line breaks or NULs.")
    return b"JOIN " + ssid + b"\t" + key + b"\n"


def provision(device):
    packet = credentials()
    port = serial.Serial(baudrate=115200, timeout=0.3, write_timeout=3)
    port.port = device
    port.dtr = port.rts = False
    with port:
        port.reset_input_buffer()
        port.rts = True
        time.sleep(0.15)
        port.rts = False
        print("Waiting for BirdPanel. Press the display's reset button if needed.")
        if not wait_for(port, [b"BirdPanel ready / PSRAM "], 20):
            raise RuntimeError("No BirdPanel startup message. No settings sent. Check the port and firmware.")
        port.write(packet)
        port.flush()
        if wait_for(port, [b"Wi-Fi saved", b"Wi-Fi save failed"], 10) != b"Wi-Fi saved":
            raise RuntimeError("The display did not confirm that the Wi-Fi settings were saved.")
        print("Settings saved. Waiting for the display to reconnect.")
        if not wait_for(port, [b"Wi-Fi up "], 45):
            raise RuntimeError("Wi-Fi connection unconfirmed. Check the network name, password and signal.")
        print("Wi-Fi connected. Checking for an image from the Pi.")
        if not wait_for(port, [b"Frame 0 "], 60):
            raise RuntimeError("No image confirmed. Check the Pi address, display service and LAN access.")
        print("The display decoded a frame from the Pi.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="USB serial port. Omit to list available ports.")
    args = parser.parse_args()
    if not args.port:
        ports = list(list_ports.comports())
        if not ports:
            print("No serial ports found.")
        for port in ports:
            print(port.device, port.description)
        return 0
    try:
        provision(args.port)
    except getpass.GetPassWarning:
        print("Use an interactive terminal that can hide password entry.", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("Setup cancelled.", file=sys.stderr)
        return 1
    except (serial.SerialException, OSError):
        print("USB communication failed. Close any serial monitor and check the port.", file=sys.stderr)
        return 1
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
