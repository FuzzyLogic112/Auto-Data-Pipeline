import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests

import crawler


HEADER = "Date,Temperature_C,WindSpeed_kmh"
ROW = "2026-06-10 08:15:00,15.2,0.0"


class CrawlerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "weather_data.csv"
        self.weather = {"time": "2026-06-10T08:15", "temperature": 15.2, "windspeed": 0.0}
        get = patch("crawler.requests.get")
        self.get = get.start()
        self.addCleanup(get.stop)
        self.get.return_value.json.return_value = {"current_weather": self.weather}

    def test_rerun_preserves_distinct_observations_on_same_day(self):
        crawler.main(self.path)
        self.weather["time"] = "2026-06-10T08:30"
        crawler.main(self.path)
        self.weather.update(time="2026-06-10T08:15", temperature=20.0)
        crawler.main(self.path)
        self.assertEqual(self.path.read_text().splitlines(), [HEADER, ROW, ROW.replace("08:15", "08:30")])

    def test_empty_file_gets_header(self):
        self.path.touch()
        crawler.main(self.path)
        self.assertEqual(self.path.read_text().splitlines(), [HEADER, ROW])

    def test_legacy_time_and_missing_final_newline(self):
        legacy = "2026-06-10T08:15,15.2,0.0"
        self.path.write_text(f"{HEADER}\n{legacy}")
        crawler.main(self.path)
        self.weather["time"] = "2026-06-10T08:30"
        crawler.main(self.path)
        self.assertEqual(self.path.read_text().splitlines(), [HEADER, legacy, ROW.replace("08:15", "08:30")])

    def test_invalid_values_leave_file_unchanged(self):
        self.path.write_text(HEADER)
        for key, value in [("temperature", None), ("windspeed", float("nan")), ("windspeed", False)]:
            with self.subTest(key=key, value=value), patch.dict(self.weather, {key: value}):
                with self.assertRaises(ValueError):
                    crawler.main(self.path)
                self.assertEqual(self.path.read_text(), HEADER)

    def test_http_error_does_not_create_file(self):
        self.get.return_value.raise_for_status.side_effect = requests.HTTPError("503")
        with self.assertRaises(requests.HTTPError):
            crawler.main(self.path)
        self.assertFalse(self.path.exists())
        self.assertGreater(self.get.call_args.kwargs["timeout"], 0)

    def test_unexpected_header_is_not_appended_to(self):
        self.path.write_text("Date,Other\n")
        with self.assertRaises(ValueError):
            crawler.main(self.path)
        self.assertEqual(self.path.read_text(), "Date,Other\n")
