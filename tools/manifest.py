"""Index the four public build artifacts. Run from the repo root after copying the files."""
from pathlib import Path
from hashlib import sha256
import json
import sys

root = Path(__file__).resolve().parents[1]
folder = root / "docs" / "firmware"
if (root / "firmware/include/station.h").exists():
    raise SystemExit("Remove any local station.h and rebuild with the public defaults first.")
layout = [("bootloader.bin", 0, 0x8000), ("partitions.bin", 0x8000, 4096),
          ("boot_app0.bin", 0xe000, 8192), ("firmware.bin", 0x10000, 0x640000)]
parts = []
for name, address, limit in layout:
    data = (folder / name).read_bytes()
    if not 0 < len(data) <= limit or b"/Users/" in data or b"\\Users\\" in data or b"/home/" in data:
        raise SystemExit("Unexpected file size or local path in " + name)
    if name in ("bootloader.bin", "firmware.bin"):
        if data[:1] != b"\xe9" or data[12:14] != b"\x09\x00" or data[3] >> 4 != 4:
            raise SystemExit("Expected a 16 MB ESP32-S3 image")
    if name == "firmware.bin" and not all(x in data for x in (b"FIELDNOTES 1", b"SETUP1 OK", b"birdnetpi.local")):
        raise SystemExit("Missing public defaults or USB provisioning support")
    parts.append(dict(file=name, address=address, size=len(data), sha256=sha256(data).hexdigest()))
manifest = dict(version=sys.argv[1], chip="ESP32-S3", parts=parts)
(folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
