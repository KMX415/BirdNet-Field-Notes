"""Render BirdNET-Pi Enhanced visits for an 800 × 480 touch display."""

import datetime as dt
import hashlib
import io
import os
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


BASE = os.getenv("BIRDNET", "http://127.0.0.1").rstrip("/")
DB = Path(os.getenv("BIRDNET_DB", "~/BirdNET-Pi/scripts/birds.db")).expanduser()
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
PREVIEW = Path(__file__).with_name("index.html")
PHOTO_HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org", "live.staticflickr.com"}
GREEN, WHITE, MUTED, INK = "#bcf19e", "#faf8e9", "#aec5bc", "#102824"


@lru_cache(maxsize=96)
def font(size, style):
    return ImageFont.truetype(str(FONT_DIR / f"DejaVu{style}.ttf"), size)


def get(path):
    response = requests.get(f"{BASE}/api/v1/{path}", timeout=5)
    response.raise_for_status()
    return response.json()


def fetch_photo(name):
    url = get("image/" + quote(name, safe=""))["data"]["image_url"]
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in PHOTO_HOSTS:
        raise ValueError("unsupported image source")
    with requests.get(
        url, timeout=6, allow_redirects=False, stream=True,
        headers={"User-Agent": "BirdPanel/1.0 (local BirdNET display)"},
    ) as response:
        if response.status_code != 200:
            raise ValueError("unavailable image")
        data = io.BytesIO()
        for chunk in response.iter_content(65536):
            if data.tell() + len(chunk) > 8 * 1024 * 1024:
                raise ValueError("image too large")
            data.write(chunk)
        data.seek(0)
        with Image.open(data) as source:
            if source.width * source.height > 16_000_000:
                raise ValueError("image dimensions too large")
            original = ImageOps.exif_transpose(source).convert("RGB")

    # Keep the complete bird in view. Extend narrow photos with a blurred background.
    backdrop = ImageOps.fit(original, (113, 63)).filter(ImageFilter.GaussianBlur(6))
    image = Image.blend(backdrop.resize((452, 252)), Image.new("RGB", (452, 252), INK), .35)
    subject = ImageOps.contain(original, image.size)
    image.paste(subject, ((452 - subject.width) // 2, (252 - subject.height) // 2))
    return image


photos = {}


def photo(name):
    if not name:
        return None
    if name in photos and time.monotonic() < photos[name][0]:
        return photos[name][1]
    try:
        image, ttl = fetch_photo(name), 86400
    except (requests.RequestException, ValueError, OSError, KeyError, TypeError,
            Image.DecompressionBombError) as exc:
        print("Photo unavailable:", type(exc).__name__, flush=True)
        image, ttl = None, 300
    photos[name] = (time.monotonic() + ttl, image)
    if len(photos) > 24:
        photos.pop(next(iter(photos)))
    return image


def age(visit):
    n = max(0, int(visit["seconds_ago"]))
    if n < 60:
        return "Just now"
    if n < 3600:
        return f"{n // 60} min ago"
    return f"{n // 3600} hr ago"


def clock(visit):
    return dt.datetime.strptime(visit["last_time"], "%H:%M:%S").strftime("%I:%M %p").lstrip("0")


def draw(visits, today, page, now, healthy):
    image = Image.new("RGB", (800, 480), INK)
    canvas = ImageDraw.Draw(image)

    def label(x, y, text, size, color=WHITE, style="Sans", width=800, anchor="lt"):
        while size > 11 and canvas.textlength(text, font=font(size, style)) > width:
            size -= 1
        canvas.text((x, y), text, font=font(size, style), anchor=anchor, fill=color)

    bold = "Sans-Bold"
    for i, h in enumerate([4, 10, 18, 8, 14, 5]):
        canvas.rounded_rectangle((24 + i * 5, 31 - h, 26 + i * 5, 31 + h), 1, GREEN)
    label(67, 20, "Field Notes", 25, WHITE, "Serif-Bold")
    color = GREEN if healthy else "#edb97e"
    canvas.ellipse((526, 26, 536, 36), color)
    label(546, 24, "LISTENING" if healthy else "CHECK PI", 14, color, bold)
    label(778, 20, now, 23, WHITE, bold, anchor="rt")
    canvas.line((22, 61, 778, 61), "#37524a")

    selected = page if page < len(visits) else 0
    visit = visits[selected] if visits else {}
    pic = photo(visit.get("sci_name"))
    mask = Image.new("L", (452, 252))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 451, 251), 18, 255)
    image.paste(pic or Image.new("RGB", (452, 252), "#23453b"), (22, 79), mask)
    if not pic:
        label(248, 192, "♪   ♫   ♪", 42, GREEN, anchor="mt")
    badge = "TODAY"
    if visit:
        badge = "JUST HEARD" if visit["seconds_ago"] < 60 else "LAST HEARD"
    if selected:
        badge = "EARLIER"
    canvas.rounded_rectangle((35, 92, 166, 123), 15, INK)
    label(100, 101, badge, 14, GREEN, bold, anchor="mt")
    label(23, 348, visit.get("species", "Waiting for birds"), 37, WHITE, "Serif-Bold", 453)
    label(24, 397, visit.get("sci_name", "No visits recorded today"), 20, MUTED, "SansMono-Oblique", 450)
    if visit:
        label(24, 443, clock(visit) + "   ·   " + age(visit), 18, WHITE, bold, 256)
        label(473, 443, f"{visit['best_confidence']:.0%} confidence", 17, GREEN, bold, 190, "rt")

    label(503, 82, "RECENT VISITS", 14, MUTED, bold)
    for i, item in enumerate(visits[1:5]):
        y = 105 + 80 * i
        if selected == i + 1:
            canvas.rounded_rectangle((494, y, 780, y + 76), 10, "#294c40")
        label(503, y + 13, item["species"], 22, WHITE, bold, 268)
        label(504, y + 45, clock(item), 16, MUTED)
        label(770, y + 45, f"{item['best_confidence']:.0%}", 17, GREEN, bold, anchor="rt")
        canvas.line((503, y + 76, 776, y + 76), "#365249")
    if len(visits) < 2:
        label(504, 135, "No earlier visits today", 17, MUTED)
    totals = f"{today['species']} species  ·  {today['detections']} calls today"
    label(503, 444, "‹  Back to latest" if selected else totals, 17, GREEN, bold, 274)

    # Match the ESP32 receive buffer even for unusually detailed photos.
    for quality in (90, 80, 65):
        output = io.BytesIO()
        image.save(output, "JPEG", quality=quality, subsampling=0)
        if output.tell() < 256000:
            return output.getvalue()
    raise ValueError("frame exceeds panel buffer")


def connect():
    return sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)


def services_active():
    try:
        return all(
            subprocess.run(["systemctl", "is-active", "--quiet", "birdnet_" + name],
                           timeout=2, check=False).returncode == 0
            for name in ("recording", "analysis")
        )
    except (OSError, subprocess.TimeoutExpired):
        return False


class Station:
    def __init__(self):
        self.lock = threading.Lock()
        self.key = None
        self.checked = 0
        self.frames = {}

    def update(self):
        # Cheap change detection between calls. Refresh periodically for edits
        # that don't affect rowids, and reset immediately at local midnight.
        today = dt.date.today().isoformat()
        with closing(connect()) as db:
            latest = db.execute("SELECT max(rowid) FROM detections").fetchone()[0]
        key = (latest, today, int(time.time() // 300))
        if key != self.key:
            visits = get("detections/visits")["visits"]
            rows = sorted((v for v in visits if v["date"] == today),
                          key=lambda v: v["last_time"], reverse=True)[:5]
            with closing(connect()) as db:
                count, species = db.execute(
                    "SELECT count(*),count(distinct Sci_Name) FROM detections WHERE Date=?",
                    (today,),
                ).fetchone()
            self.visits = rows
            self.today = {"species": species, "detections": count}
            self.captured = time.monotonic()
            self.key = key
            self.frames.clear()
        self.checked = time.monotonic()

    def frame(self, page):
        with self.lock:
            if self.key is None or time.monotonic() - self.checked > 1:
                self.update()
            now = dt.datetime.now().strftime("%I:%M %p").lstrip("0")
            elapsed = int(time.monotonic() - self.captured)
            rows = [dict(v, seconds_ago=v["seconds_ago"] + elapsed) for v in self.visits]
            key = (page, now, tuple(map(age, rows)))
            if key not in self.frames:
                if len(self.frames) >= 10:
                    self.frames.clear()
                self.frames[key] = draw(rows, self.today, page, now, services_active())
            return self.frames[key]


station = Station()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.partition("?")[0]
        if path == "/":
            body, kind = PREVIEW.read_bytes(), "text/html; charset=utf-8"
        elif path in {"/frame/0", "/frame/1", "/frame/2", "/frame/3", "/frame/4"}:
            try:
                body, kind = station.frame(int(path[-1])), "image/jpeg"
            except Exception as exc:
                print("Frame unavailable:", type(exc).__name__, flush=True)
                self.send_error(503)
                return
        else:
            self.send_error(404)
            return
        tag = '"' + hashlib.sha256(body).hexdigest() + '"'
        unchanged = self.headers.get("If-None-Match") == tag
        self.send_response(304 if unchanged else 200)
        self.send_header("ETag", tag)
        self.send_header("Cache-Control", "no-cache")
        if not unchanged:
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not unchanged:
            self.wfile.write(body)


if __name__ == "__main__":
    bind = os.getenv("BIND", "0.0.0.0")
    port = int(os.getenv("PORT", "8787"))
    with ThreadingHTTPServer((bind, port), Handler) as server:
        server.serve_forever()
