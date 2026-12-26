"""Keeps the detector's results in InfluxDB and passes on what a person should hear about.

Results and events are written in batches; if the database is away they wait here and are written when it returns. Notifications go to NOTIFY_URL as JSON with a plain
`text` line. Cautions and drift are only recorded: they start preparations or a look at the baseline, not a phone call.
"""
import json
import os
import queue
import threading
import time
import urllib.request
from pathlib import Path

import broker

INFLUX = os.environ.get("INFLUX", "http://influxdb:8086") + "/api/v2/write?org=bvib&bucket=bvib&precision=ms"
NOTIFY = os.environ.get("NOTIFY_URL", "")
TOKEN = (broker.SECRETS / "influx.token").read_text().strip()
STATUS = {"learning": 0, "normal": 1, "caution": 2, "alarm": 3, "sensor problem": 4, "no data": 5}
points, notes = queue.Queue(), queue.Queue()


def tag(s):
    return str(s).replace("\\", "").replace(" ", r"\ ").replace(",", r"\,").replace("=", r"\=")


def text(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', r"\"").replace("\n", " ") + '"'


def line(measurement, machine, fields, t):
    f = ",".join(f"{k}={v}" for k, v in fields.items() if v is not None)
    return f"{measurement},machine={tag(machine)} {f} {int(1000 * t)}"


def result_line(r):
    c, n = r.get("counts") or {}, r.get("scored") or 0
    rate = lambda k: float(1000 * c.get(k, 0) / n) if n else None  # noqa: E731
    return line("result", r["machine"], {"status": f"{STATUS[r['status']]}i", "rms_times": r["rms_times"], "line_db": r["line_db"], "drift_times": r.get("drift_times"), "behind_s": float(r["behind_s"]), "cpu_ms": float(r["cpu_ms"]),
                                         "rec": f"{r['rec']}i", "hours": float(r["hours"]), "cautions_per_1000": rate("caution"), "alarms_per_1000": rate("alarm")}, r["sent"] + r["behind_s"])


def worth_a_call(event):
    return event == "alarm" or event.startswith(("sensor problem", "stream stopped", "unreadable"))


def on_message(client, _, msg):
    try:
        if "/detector/" in msg.topic:
            word, who = msg.payload.decode(), msg.topic.rsplit("/", 1)[1]
            points.put(line("event", who, {"what": text("detector " + word)}, time.time()))
            if word == "offline" and not msg.retain:
                notes.put({"machine": who, "event": "detector offline", "text": f"Detector {who} has stopped. No machine it watches is protected until it is back."})
            return
        r = json.loads(msg.payload)
        if msg.topic.endswith("/state"):
            points.put(result_line(r))
        else:
            points.put(line("event", r["machine"], {"what": text(r["event"]), "rec": f"{r['rec']}i" if "rec" in r else None}, r["time"]))
            if r["event"] == "stream stopped":  # or the dashboard would go on showing the last status
                points.put(line("result", r["machine"], {"status": "5i"}, r["time"]))
            if worth_a_call(r["event"]):
                notes.put({"machine": r["machine"], "event": r["event"], "text": f"{r['machine']}: {r['event']}" + (f" at recording {r['rec']}" if "rec" in r else "")})
    except (KeyError, ValueError) as e:
        print("skipped", msg.topic, repr(e), flush=True)


def post(url, body, **headers):
    urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=5).read()


def keep_trying(url, body, what, **headers):
    wait = 1
    while True:
        try:
            return post(url, body, **headers)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:  # it will never be accepted
                return print(what, "refused:", e.code, e.read()[:200], flush=True)
        except OSError:
            pass
        print(what, "not reachable, waiting", flush=True)
        time.sleep(wait)
        wait = min(30, 2 * wait)


def write():
    while True:
        batch = [points.get()]
        time.sleep(0.5)
        while len(batch) < 5000 and not points.empty():
            batch.append(points.get())
        keep_trying(INFLUX, "\n".join(batch).encode(), "database", Authorization=f"Token {TOKEN}")


def notify():
    while True:
        n = notes.get()
        print("notify:", n["text"], flush=True)
        if NOTIFY:
            keep_trying(NOTIFY, json.dumps(n).encode(), "notification address", **{"Content-Type": "application/json"})


if __name__ == "__main__":
    for f in (write, notify):
        threading.Thread(target=f, daemon=True).start()
    c = broker.client("watcher", "recorder", clean_session=False)
    c.on_message = on_message
    c.on_connect = lambda c, *_: c.subscribe([("bvib/+/state", 1), ("bvib/+/event", 1), ("bvib/detector/+", 1)])
    c.connect_async(broker.HOST, broker.PORT, keepalive=10)
    c.loop_forever(retry_first_connection=True)
