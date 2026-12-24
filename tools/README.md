# Web installer releases

The repository serves `docs/` as static GitHub Pages content. The installer uses Web Serial over HTTPS. It fetches the release from the same origin, checks SHA-256 before connecting to the bootloader, checks chip and memory, then waits for confirmation of the physical panel. The ESP32 stub verifies each written part with MD5. The installer does not request a full flash erase. Only install on a compatible panel.

## Package a release

1. Start from a clean checkout without `firmware/include/station.h`. Follow the [firmware build instructions](../firmware/README.md) with the public defaults. Do not package flash dumps or locally configured builds.
2. Copy `bootloader.bin`, `partitions.bin` and `firmware.bin` from `firmware/.pio/build/crow/` to `docs/firmware/`. Copy the same framework's `tools/partitions/boot_app0.bin` from the PlatformIO Arduino-ESP32 package. Check the offsets against the upload recipe before changing the build target.
3. From the repo root, run `python tools/manifest.py 1.1.0` with the intended version and `node tools/test-installer.mjs` with Node 22 or later. The test uses the shipped files and a simulated serial device. Scan the staged contents for sensitive material, including embedded compiler paths. Test on a spare display before distributing hardware changes.
4. Keep the four files, manifest, installer and source together in the release commit. Check the deployed hashes after GitHub Pages builds.

| Component | Offset |
| --- | --- |
| ESP32-S3 bootloader | 0x0000 |
| Partition table | 0x8000 |
| Initial OTA selection | 0xe000 |
| Field Notes application | 0x10000 |

## Browser dependencies

To regenerate the bundled JavaScript and notices, run `npm ci --ignore-scripts` then `node build.mjs` in `tools/bundle/`. The bundle requires no runtime CDN. Keep the lockfile and [license notices](../docs/vendor/LICENSES.txt) with it.

## USB setup

The page identifies firmware over the serial port before sending a profile. The protocol uses hex for framing, not encryption. Use a trusted local USB connection. Wi-Fi credentials are stored in the ESP32's persistent settings. Do not share raw flash backups. The setup page does not send settings to a web server or request Raspberry Pi credentials.
