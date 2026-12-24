# Flash the 7-inch display

Use the **Advance ESP32-S3 800 × 480** model with 16 MB flash and 8 MB octal PSRAM. See [Elecrow’s revision guide](https://www.elecrow.com/wiki/ESP32_Display-7.0_inch%28Advance_Series%29wiki.html) before writing firmware. Flashing replaces the existing application. Save your current firmware first if you want to return to it.

## 1. Check the station

Finish the [Pi setup](../station/README.md) and open `http://<pi-address>:8787/` on the same network. Confirm that tapping a visit changes the picture. The display and Pi must be able to reach each other directly, even when connected to different Wi-Fi access points.

## 2. Configure the address

On the computer connected to the display, clone the project and enter the firmware folder.

```sh
git clone https://github.com/KMX415/BirdNet-Field-Notes.git
cd BirdNet-Field-Notes/firmware
```

Copy [include/station.example.h](include/station.example.h) to `include/station.h`. Set `BIRDPANEL_HOST` to your Pi's reserved LAN IPv4 address or a hostname the ESP32 can resolve. Leave off the scheme, port and trailing slash. Set `BIRDPANEL_PORT` separately if you changed it on the Pi. Without a local header the build tries `birdnetpi.local`.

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
