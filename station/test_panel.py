"""Offline checks using a synthetic SQLite station and a loopback HTTP server."""
import datetime as dt
import io
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import requests
from PIL import Image, ImageFont

import panel


class StationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = Path(folder.name) / "test station #1.db"
        self.writer = sqlite3.connect(db)
        self.addCleanup(self.writer.close)
        self.writer.execute("CREATE TABLE detections (Date TEXT, Sci_Name TEXT)")
        self.visits = []
        self.station = panel.Station()
        for name, value in (
            ("DB", db),
            ("station", self.station),
            ("get", lambda path: {"visits": self.visits}),
            ("services_active", lambda: True),
            ("photo", lambda name: None),
        ):
            self.replace(name, value)
        if not panel.FONT_DIR.exists():
            self.replace("font", lambda size, style: ImageFont.load_default(size=size))

    def replace(self, name, value):
        item = patch.object(panel, name, value)
        item.start()
        self.addCleanup(item.stop)

    def add_visit(self, name, hour):
        today = dt.date.today().isoformat()
        self.writer.execute("INSERT INTO detections VALUES (?, ?)", (today, name))
        self.writer.commit()
        self.visits.append(dict(date=today, species=name, sci_name=name, seconds_ago=100,
                                last_time=f"{hour:02}:00:00", best_confidence=.82))
        self.station.checked = -2

    def test_new_visit_and_read_only_database(self):
        empty = self.station.frame(0)
        self.add_visit("Bird A", 5)
        self.add_visit("Bird B", 7)
        self.add_visit("Bird A", 6)
        latest = self.station.frame(0)
        self.assertNotEqual(empty, latest)
        self.assertEqual(self.station.visits[0]["species"], "Bird B")
        self.assertEqual(self.station.today, {"species": 2, "detections": 3})
        self.assertNotEqual(latest, self.station.frame(1))
        conn = panel.connect()
        self.addCleanup(conn.close)
        with self.assertRaises(sqlite3.OperationalError):
            conn.execute("DELETE FROM detections")

    def test_panel_http_contract(self):
        self.add_visit("Bird A", 5)
        server = panel.ThreadingHTTPServer(("127.0.0.1", 0), panel.Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        self.assertEqual(requests.get(base, timeout=5).status_code, 200)
        self.assertEqual(requests.get(base + "/frame/5", timeout=5).status_code, 404)
        # Freeze only the clock label so crossing a minute cannot change the ETag.
        with patch.object(panel.dt, "datetime", wraps=dt.datetime) as clock:
            clock.now.return_value = clock.fromisoformat("2026-01-01T12:00:00")
            url = base + "/frame/0"
            result = requests.get(url, timeout=5)
            self.assertEqual(result.headers["Content-Type"], "image/jpeg")
            self.assertLess(len(result.content), 256000)
            with Image.open(io.BytesIO(result.content)) as image:
                self.assertEqual(image.size, (800, 480))
                image.verify()
            headers = {"If-None-Match": result.headers["ETag"]}
            self.assertEqual(requests.get(url, headers=headers, timeout=5).status_code, 304)


if __name__ == "__main__":
    unittest.main()
