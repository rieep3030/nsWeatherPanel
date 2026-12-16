import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import feed

NOW = datetime.fromisoformat("2026-12-16T11:00:00+09:00")
DATES = [f"2026-12-{day}T00:00:00+09:00" for day in range(16, 24)]


def fixture(source):
    places = [p for p in feed.LOCATIONS if p["source"] == source]

    def series(key, dates, **fields):
        areas = [{"area": {"code": p[key]}, **fields} for p in places]
        return {"timeDefines": dates, "areas": areas}

    short = [
        series("daily", [NOW.isoformat(), DATES[1]], weatherCodes=["200", "203"]),
        series("daily", [NOW.isoformat()], pops=["10"]),
        series("station", [DATES[0].replace("T00", "T09"), DATES[0], DATES[1],
                           DATES[1].replace("T00", "T09")], temps=["10", "10", "-1", "7"]),
    ]
    weekly = [
        series("weekly", DATES[1:], weatherCodes=["100"]*7, pops=[""]*7, reliabilities=[""]*7),
        series("station", DATES[1:], tempsMin=[""]*7, tempsMax=[""]*7),
    ]
    return [{"reportDatetime": NOW.isoformat(), "timeSeries": short}, {"timeSeries": weekly}]


class FeedTests(unittest.TestCase):
    def test_wire_format(self):
        data = {p["source"]: fixture(p["source"]) for p in feed.LOCATIONS}
        data["460100"][0]["timeSeries"][2]["areas"][1]["temps"] = ["24", "24", "19", "22"]
        raw = feed.generate(data, NOW)
        self.assertTrue(raw.endswith(b"\x1e\x1c\0"))
        files = {}
        for part in raw.decode().split("\x1c")[:-1]:
            header, body = part.split("\x1d")
            name, count, keys, end = header.split("\x1e")
            self.assertEqual(end, "")
            rows = [row.split("\x1f") for row in body.split("\x1e")[:-1]]
            self.assertEqual(len(rows), int(count))
            self.assertTrue(all(len(row) == len(keys.split("\x1f")) for row in rows))
            files[name] = rows
        self.assertEqual(len(files), 69)
        self.assertEqual(files["version"][0][0], "0.4.2")
        self.assertEqual([r[0] for r in files["jma.go.jp/forecast"]],
                         ("014100 012000 016000 020000 050000 040000 150000 170000 130000 "
                          "090000 200000 230000 270000 370000 320000 340000 390000 400000 "
                          "460100 460040 471000 474000").split())
        self.assertEqual(files["f_130000"], [
            ["2026-12-16T02:00:00.000Z", "200", "曇", "", "10"],
            ["2026-12-16T15:00:00.000Z", "203", "曇時々雨", "-1", "7"]])
        self.assertEqual(files["f_460040"][1][-2:], ["19", "22"])
        self.assertEqual(len(files["w_130000"]), 7)

    def test_evening(self):
        data = fixture("130000")
        temps = data[0]["timeSeries"][2]
        temps["timeDefines"] = temps["timeDefines"][2:]
        temps["areas"][0]["temps"] = ["2", "9"]
        _, parts = feed.forecasts(feed.LOCATIONS[8], data)
        self.assertIn("曇\x1f\x1f\x1e", parts[1])
        self.assertIn("曇時々雨\x1f2\x1f9", parts[1])

    def test_failed_build_keeps_previous_file(self):
        def incomplete(source):
            reports = fixture(source)
            reports[1]["timeSeries"][0]["areas"][0]["pops"].pop()
            return reports

        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "weather"
            output.write_bytes(b"previous")
            with self.assertRaises(ValueError):
                feed.build(output, incomplete)
            self.assertEqual(output.read_bytes(), b"previous")
