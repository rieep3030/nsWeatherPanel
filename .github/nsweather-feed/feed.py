"""気象庁の府県天気予報・週間天気予報を nsWeatherPanel 用に変換する。"""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9))
FS, GS, RS, US = map(chr, range(28, 32))
LABELS = json.loads((ROOT / "labels.json").read_text(encoding="utf-8"))
with (ROOT / "locations.csv").open(encoding="utf-8") as stream:
    LOCATIONS = list(csv.DictReader(stream))


def utc(t):
    if t.tzinfo is None:
        raise ValueError("timezone required")
    return t.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def table(name, columns, rows):
    keys = columns.split()
    body = []
    for row in rows:
        if len(row) != len(keys) or any(set(value) & set(FS + GS + RS + US + "\0") for value in row):
            raise ValueError(f"invalid row in {name}")
        body.append(US.join(row) + RS)
    header = RS.join([name, str(len(rows)), US.join(keys), ""])
    return header + GS + "".join(body) + FS


def series(report, area, *fields):
    for item in report["timeSeries"]:
        for data in item["areas"]:
            if data["area"]["code"] == area and fields[0] in data:
                dates = map(datetime.fromisoformat, item["timeDefines"])
                return list(zip(dates, *(data[k] for k in fields), strict=True))
    raise ValueError(f"missing {area} {fields}")


def forecasts(loc, reports):
    short, week = reports
    daily = series(short, loc["daily"], "weatherCodes")
    rain = series(short, loc["daily"], "pops")
    temps = series(short, loc["station"], "temps")
    weekly = series(week, loc["weekly"], "weatherCodes", "reliabilities", "pops")
    ranges = series(week, loc["station"], "tempsMin", "tempsMax")
    if len(daily) < 2 or not rain or not temps or len(weekly) != 7:
        raise ValueError(f"incomplete forecast for {loc['name']}")

    # 日中の発表では当日最高が 09時、00時の順で重複する。
    by_time = {(t.astimezone(JST).date(), t.astimezone(JST).hour): v for t, v in temps}
    days = []
    for i, (t, code) in enumerate(daily[:2]):
        date = t.astimezone(JST).date()
        low = by_time.get((date, 0), "") if i else ""
        high = by_time.get((date, 9), "")
        days.append([utc(t), code, LABELS[code], low, high])

    week_rows = []
    for (t, code, rel, pop), (date, low, high) in zip(weekly, ranges, strict=True):
        if t != date:
            raise ValueError("weekly dates disagree")
        week_rows.append([utc(t), code, LABELS[code], rel, pop, low, high])

    office = loc["office"]
    index = [office, loc["name"], utc(datetime.fromisoformat(short["reportDatetime"])),
             "f_" + office, "r_" + office, "w_" + office]
    return index, [
        table(index[4], "date pops", [[utc(t), p] for t, p in rain]),
        table(index[3], "date wC w mT MT", days),
        table(index[5], "date wC w rel pops mT MT", week_rows),
    ]


def generate(data, now):
    files = [table("meta", "updated contact", [[utc(now), ""]]),
             table("version", "ver date", [["0.4.2", "2023/03/11"]])]
    index = []
    for loc in LOCATIONS:
        row, parts = forecasts(loc, data[loc["source"]])
        index.append(row)
        files.extend(parts)
    files.append(table("jma.go.jp/forecast",
                       "officeCode name reportDatetime filename_Forecast filename_RainPops filename_Weekly",
                       index))
    return ("".join(files) + "\0").encode("utf-8")


def fetch(source):
    url = f"https://www.jma.go.jp/bosai/forecast/data/forecast/{source}.json"
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def build(output, loader=fetch):
    sources = dict.fromkeys(loc["source"] for loc in LOCATIONS)
    data = {source: loader(source) for source in sources}
    payload = generate(data, datetime.now(timezone.utc))
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".tmp")
    temp.write_bytes(payload)
    temp.replace(output)


if __name__ == "__main__":
    build(ROOT / "public" / "weather")
