# Run the display service on your BirdNET Pi

The Pi renders each 800 × 480 JPEG. The screen only needs Wi-Fi and power after setup. You can also use the same interface in a browser.

## Before installation

Use the account that runs [BirdNET-Pi Enhanced](https://github.com/zach7036/BirdNET-Pi-Enhanced-Version) on Raspberry Pi OS, with Python 3.10 or newer. The display reads the `detections` table from the station's SQLite database and requests visits and image metadata from its HTTP API. Check that these commands show a database file and a JSON response with a `visits` array:

```sh
ls -lh "$HOME/BirdNET-Pi/scripts/birds.db"
curl -fsS http://127.0.0.1/api/v1/detections/visits | head -c 300
```

An empty array is fine on a quiet day. If you see a login page or 404, check the API route before proceeding. Original BirdNET-Pi installations without these endpoints need a compatible API.

## Install

On the Pi, clone the repository if you haven't already. Run the remaining commands from its root in Bash. Use an empty destination directory to avoid overwriting an existing installation. The display has its own Python environment and opens the database in read-only mode.

```sh
git clone https://github.com/KMX415/BirdNet-Field-Notes.git
cd BirdNet-Field-Notes
```

```sh
sudo apt update
sudo apt install -y python3-venv fonts-dejavu-core
mkdir -p "$HOME/birdpanel"
cp station/{panel.py,index.html,requirements.txt} "$HOME/birdpanel/"
python3 -m venv "$HOME/birdpanel/.venv"
"$HOME/birdpanel/.venv/bin/python" -m pip install -r "$HOME/birdpanel/requirements.txt"
```

If needed, create `~/birdpanel/station.env` **before** starting the service. Use one setting per line, no `export`. Omit any setting to use its default.

| Setting | Default | Purpose |
| --- | --- | --- |
| `BIRDNET` | `http://127.0.0.1` | Station URL, without `/api/v1` |
| `BIRDNET_DB` | `~/BirdNET-Pi/scripts/birds.db` | Local database path, absolute or starting with `~/` |
| `BIND` | `0.0.0.0` | IPv4 interface to listen on |
| `PORT` | `8787` | TCP port, which must match the firmware |

The preview and images are visible without a password to anyone who can reach this port. Keep it on a trusted LAN. Photo downloads use the station's Wikimedia or Flickr image URLs. If a picture is unavailable, the screen still shows the bird's name and confidence.

## Start at boot

The user service runs as your regular account. Linger lets it run after you log out and start after a reboot. Run the `systemctl --user` commands in your own login session.

```sh
mkdir -p "$HOME/.config/systemd/user"
cp station/birdpanel.service "$HOME/.config/systemd/user/"
sudo loginctl enable-linger "$(id -un)"
systemctl --user daemon-reload
systemctl --user enable --now birdpanel.service
systemctl --user status birdpanel.service --no-pager
```

Open `http://<pi-address>:8787/` from a browser on the same network. Tap a visit, then tap the photo to return. The current frame is at `/frame/0` and the four earlier visits are at `/frame/1` through `/frame/4`. The display polls for new results after BirdNET has analyzed and saved audio. A score is the best confidence for that visit. The Pi's local time zone determines the date.

## Troubleshooting

- To check the renderer, open `http://<pi-address>:8787/frame/0` directly. For a 503, confirm the database path, API, fonts and service logs with `journalctl --user -u birdpanel -n 30 --no-pager`.
- **CHECK PI** means the service could not confirm both `birdnet_recording` and `birdnet_analysis` are active. **LISTENING** only reflects service state.
- After changing `station.env`, use `systemctl --user restart birdpanel`. To stop the display service and remove automatic startup, run `systemctl --user disable --now birdpanel`.
- To run the synthetic checks from the repository root, use `"$HOME/birdpanel/.venv/bin/python" -m unittest discover -s station`. They use temporary data and do not connect to BirdNET.
