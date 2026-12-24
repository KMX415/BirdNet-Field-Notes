# Projects behind BirdNet Field Notes

## Bird identification and station

- [BirdNET](https://birdnet.cornell.edu/) and [BirdNET-Analyzer](https://github.com/birdnet-team/BirdNET-Analyzer) provide the identification technology behind the station.
- [Patrick McGuire’s BirdNET-Pi](https://github.com/mcguirepr89/BirdNET-Pi) brought local detection to the Raspberry Pi. [Nachtzuster’s fork](https://github.com/Nachtzuster/BirdNET-Pi) continued the project.
- [BirdNET-Pi Enhanced by zach7036](https://github.com/zach7036/BirdNET-Pi-Enhanced-Version) is the station used for this build. Field Notes reads its SQLite detection history and uses its `/api/v1/detections/visits` and `/api/v1/image/` routes. See the [Enhanced migration guide](https://zach7036.github.io/BirdNET-Pi-Enhanced-Version/migrate.html) if you have an older station.
- [Raspberry Pi OS](https://www.raspberrypi.com/software/operating-systems/) runs the station. [Python](https://www.python.org/), [SQLite](https://sqlite.org/), [Pillow](https://python-pillow.org/), [Requests](https://requests.readthedocs.io/), [DejaVu fonts](https://dejavu-fonts.github.io/) and [systemd](https://systemd.io/) power the display service.

## Display and development tools

- [Elecrow CrowPanel Advance 7-inch product page](https://www.elecrow.com/crowpanel-advance-7-hmi-esp32-ai-display-800x480-ai-ips-touch-screen.html), [hardware wiki](https://www.elecrow.com/wiki/ESP32_Display-7.0_inch%28Advance_Series%29wiki.html), [vendor examples](https://github.com/Elecrow-RD/CrowPanel-Advance-7-HMI-ESP32-S3-AI-Powered-IPS-Touch-Screen-800x480) and [V1.3–V1.5 pin mapping](https://github.com/Elecrow-RD/CrowPanel-Advance-7-HMI-ESP32-S3-AI-Powered-IPS-Touch-Screen-800x480/blob/master/example/V1.3_and_V1.4_and_V1.5/Arduino/lesson-03/BigInch_LVGL/LovyanGFX_Driver.h).
- [PlatformIO](https://platformio.org/) with [pioarduino 54.03.21](https://github.com/pioarduino/platform-espressif32/releases/tag/54.03.21), [Arduino-ESP32](https://github.com/espressif/arduino-esp32), [LovyanGFX](https://github.com/lovyan03/LovyanGFX), [esptool](https://github.com/espressif/esptool), [Click](https://click.palletsprojects.com/) and [pySerial](https://pyserial.readthedocs.io/) build, flash and configure the panel.

## LCD driver

[Field Notes' RGB driver](../firmware/src/field_rgb.c) is based on [ESP-IDF at 858a988d6e](https://github.com/espressif/esp-idf/blob/858a988d6eb90f54661abe282c523879c6ad0116/components/esp_lcd/rgb/esp_lcd_panel_rgb.c). The two accompanying headers come from that same revision. These files retain Espressif's copyright notices and [Apache 2.0 license](../firmware/src/esp-idf-LICENSE.txt).

On the test display the image showed horizontal streaks at regular row intervals. The local driver resets the buffer counter at frame boundaries, counts transfers, and restarts DMA only on a mismatch or explicit request. See Espressif’s fixes for [buffer index synchronization](https://github.com/espressif/esp-idf/commit/e047a35949fd34ce701a7839be8a8b7371666d5e) and [unexpected end-of-frame counts](https://github.com/espressif/esp-idf/commit/fd1b577c2c593e5de89de45d2a5e2543209e1021).

## Browser installer

The installer uses [Espressif's esptool-js](https://github.com/espressif/esptool-js) over [Web Serial](https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API). Its [self-hosted bundle and notices](vendor/LICENSES.txt) include pako, atob-lite and js-md5. The [build recipe](../tools/README.md) uses esbuild. Prebuilt boot and application images include compiled components of Arduino-ESP32, ESP-IDF and LovyanGFX, which retain their upstream terms.

## Images and licensing

The [screenshot](field-notes.jpg) includes [Poecile-atricapilla-001.jpg by Mdf](https://commons.wikimedia.org/wiki/File:Poecile-atricapilla-001.jpg) from Wikimedia Commons, scaled with blurred side extensions. The screenshot is distributed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Other photos are fetched at runtime through the station's [Wikimedia Commons](https://commons.wikimedia.org/) or [Flickr](https://www.flickr.com/) image provider. Their individual licenses apply.

The [MIT license](../LICENSE) covers original Field Notes code. This independent display project does not distribute BirdNET models, station software, or recordings.
