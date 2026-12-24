# BirdNet Field Notes

**[Install from your browser →](https://kmx415.github.io/BirdNet-Field-Notes/)** &nbsp; · &nbsp; [Set up your Pi](station/README.md) &nbsp; · &nbsp; [Build from source](firmware/README.md)

See which bird just called without opening your phone. BirdNet Field Notes turns a 7-inch Elecrow touchscreen into a live display for [BirdNET-Pi Enhanced](https://github.com/zach7036/BirdNET-Pi-Enhanced-Version).

![Field Notes showing a Black-capped Chickadee, four recent visits, and today's totals](docs/field-notes.jpg)

<sub>Screenshot from the running station. Black-capped Chickadee photo by [Mdf via Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Poecile-atricapilla-001.jpg), resized with blurred side panels. This screenshot is shared under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).</sub>

## At a glance

The latest visitor gets the big photo, common and scientific names, time last heard, and best confidence for that visit. Tap one of the four earlier visits to see it up close. Tap the photo to go back, or wait 20 seconds for the latest bird to return.

**Just heard** changes to **Last heard** after a minute. During quiet spells, the timestamp tells you exactly how old the sighting is. Daily totals count species and detections. BirdNET does the listening and identification on the Raspberry Pi. The display checks for updates about every two seconds after BirdNET saves a result.

## Hardware

- **[Elecrow CrowPanel Advance 7-inch ESP32-S3, 800 × 480, with acrylic case on Amazon](https://link.amazon/B06PQTVfB)** (affiliate link). As an Amazon Associate I earn from qualifying purchases.
- A Raspberry Pi running [BirdNET-Pi Enhanced](https://github.com/zach7036/BirdNET-Pi-Enhanced-Version) with a working microphone. The original build used a Pi 4 and USB lavalier microphone.
- A USB data cable for flashing and a suitable power supply for the display. The panel uses 2.4 GHz Wi-Fi and needs a network path to the Pi.

Check the board before flashing. This build targets the **Advance ESP32-S3 N16R8** with 16 MB flash, 8 MB octal PSRAM, GT911 touch and the V1.3–V1.5 wiring described in [Elecrow’s board guide](https://www.elecrow.com/wiki/ESP32_Display-7.0_inch%28Advance_Series%29wiki.html). Other 7-inch models, including ESP32-P4 displays, can have different wiring.

## Get started

1. **On the Pi**, follow the [station setup guide](station/README.md). The small Python service reads the local detection database in read-only mode and gets visits and photo information from the Enhanced API.
2. **Try it in a browser** at `http://<your-pi-address>:8787/`. Click an earlier visit and check that the photo changes. You can use this view before buying a display.
3. **On your computer**, open the [USB installer](https://kmx415.github.io/BirdNet-Field-Notes/) in desktop Chrome or Edge. Connect the display with a USB data cable, choose **Connect display**, select its serial port, confirm the model and click **Install firmware**. This replaces its current firmware. Save a backup first if you want to restore it later.
4. **Choose Wi-Fi & Pi**. Enter your Pi’s LAN address, the service port (normally 8787), and your 2.4 GHz Wi-Fi settings. Keep USB connected until the installer reports a picture from the Pi. Settings go to the display over USB and are stored on the device. You can repeat this step without reflashing a panel running the web installer firmware.
5. **Put the panel where you’ll see it.** Once provisioned, it needs only power and Wi-Fi. The Pi stays on and continues running BirdNET.

The browser installer includes prebuilt firmware. No Arduino IDE or PlatformIO is needed for this route. If Web Serial is unavailable, use the [manual firmware and Wi-Fi guide](firmware/README.md).

The Pi renders an 800 × 480 JPEG. The ESP32 sends the previous image’s ETag so unchanged frames cost only a short HTTP response. Bird photos come from the station’s configured provider and may need internet access. Run the service on a trusted local network. It serves the display over HTTP without a login.

## Compatibility and credits

The [Enhanced version](https://github.com/zach7036/BirdNET-Pi-Enhanced-Version) provides the visits and image endpoints this project uses. An older BirdNET-Pi installation may need the [Enhanced migration guide](https://zach7036.github.io/BirdNET-Pi-Enhanced-Version/migrate.html). Installing Field Notes itself does not migrate your data or install a bird identification model.

Thanks to [BirdNET](https://birdnet.cornell.edu/), [BirdNET-Analyzer](https://github.com/birdnet-team/BirdNET-Analyzer), [Patrick McGuire’s original BirdNET-Pi](https://github.com/mcguirepr89/BirdNET-Pi), [Nachtzuster’s fork](https://github.com/Nachtzuster/BirdNET-Pi), and [zach7036’s Enhanced version](https://github.com/zach7036/BirdNET-Pi-Enhanced-Version).

See [hardware references, software dependencies, and driver credits](docs/credits.md). Original Field Notes code is [MIT licensed](LICENSE). The included Espressif driver and headers retain [Apache 2.0](firmware/src/esp-idf-LICENSE.txt). Photos and upstream projects retain their own licenses.
