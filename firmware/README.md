# Flash the 7-inch display

Use the **Advance ESP32-S3 800 × 480** model with 16 MB flash and 8 MB octal PSRAM. See [Elecrow’s revision guide](https://www.elecrow.com/wiki/ESP32_Display-7.0_inch%28Advance_Series%29wiki.html) before writing firmware. Flashing replaces the existing application. Save your current firmware first if you want to return to it.

**[Open the USB installer](https://kmx415.github.io/BirdNet-Field-Notes/)** in desktop Chrome or Edge. The steps below cover the manual PlatformIO route. Both routes use the same firmware. For packaging and validation, see the [web release notes](../tools/README.md).

## 1. Check the station

Finish the [Pi setup](../station/README.md) and open `http://<pi-address>:8787/` on the same network. Confirm that tapping a visit changes the picture. The display and Pi must be able to reach each other directly, even when connected to different Wi-Fi access points.

## 2. Configure the address

On the computer connected to the display, clone the project and enter the firmware folder.

```sh
git clone https://github.com/KMX415/BirdNet-Field-Notes.git
cd BirdNet-Field-Notes/firmware
```

Copy [include/station.example.h](include/station.example.h) to `include/station.h`. Set `BIRDPANEL_HOST` to your Pi's reserved LAN IPv4 address or a hostname the ESP32 can resolve. Leave off the scheme, port and trailing slash. Set `BIRDPANEL_PORT` separately if you changed it on the Pi. Without a local header the initial default is `birdnetpi.local` on port 8787.

The browser stores the station address and Wi-Fi settings together in nonvolatile flash. Saved settings take precedence over build defaults after an update. To change the station address, use the browser setup step again. The Python helper changes only the Wi-Fi settings and keeps the current address.

Your local header is ignored by Git. **Keep Wi-Fi credentials out of the source files.** They are entered after flashing, and the display does not need an SSH login.

## 3. Build and upload

Use a Python virtual environment on the computer. In Windows PowerShell, activate it with `.venv\Scripts\Activate.ps1`. On Linux or macOS, use `source .venv/bin/activate`.

```sh
python -m venv .venv
# Activate the environment as described above, then run
python -m pip install -r requirements.txt
python provision.py
python -m platformio run
```

Plug in the USB **data** cable and run `python provision.py` again to identify the new serial port. Close any serial monitor. Substitute that port for `PORT` in both commands below.

```sh
python -m platformio run --target upload --upload-port PORT
python provision.py --port PORT
```

The helper checks for the Field Notes startup message before sending the settings. Enter the 2.4 GHz network name and password in the interactive terminal. The password prompt hides input. The display stores settings in flash and reboots. Wait for confirmation that it decoded a frame. Repeat the second command to change networks.

## Using the screen

Tap a recent visit to inspect it. Tap the large photo to return or wait 20 seconds. A blank visit list is normal before the first detection of the day. If the station is unavailable, check the preview URL, the Pi's address, and whether the network isolates wireless clients.

The panel uses a 16 MHz pixel clock and two 10-row buffers. Its serial diagnostics at 115200 baud report 48 blocks per full scan. A rising recovery count can help diagnose a shifting picture. See the [driver notes](../docs/credits.md) before changing the timings.

Keep device flash dumps private. They can contain saved network settings.

## USB setup protocol

Use 115200 baud and LF-terminated lines. Send `INFO1` and wait for an exact `FIELDNOTES 1` line before sending settings. Ignore unrelated diagnostics. A busy display can take several seconds to respond.

```text
SETUP1 <host-hex> <decimal-port> <ssid-hex> <password-hex-or-dash>
```

Encode each text field as UTF-8 bytes followed by hexadecimal encoding. Use a literal `-` for an open network. Supply an ASCII hostname or IPv4 address, port 1–65535, a 1–32 byte network name, and a password of at most 64 bytes. Do not include NUL, tab or line breaks. Hex encoding is reversible, so keep the serial message private.

The display replies `SETUP1 ERROR` if it rejects the message or cannot verify the saved settings. A `SETUP1 OK` reply confirms storage and precedes a reboot. Watch for `Wi-Fi up ` and then `Frame 0 ` to verify the connection and the first decoded image. Older `JOIN` clients still work.
