"""The detector as a service: recordings in from MQTT, results and events out.

  bvib/<machine>/raw     in   one recording per message (bvib.stream.pack)
  bvib/<machine>/state   out  latest result, retained
  bvib/<machine>/event   out  things worth telling someone: caution, alarm, sensor problem, stream stopped or back
  bvib/detector/<id>     out  "online" or "offline", retained; the broker says "offline" for it if it dies

A recording is acknowledged only after its state is on disk, so a crash loses nothing: the broker sends it again, and a repeat is recognized and dropped.
"""
import json
import os
import signal
import threading
import time
from pathlib import Path

import broker
from bvib import stream

ME = os.environ.get("DETECTOR_ID", "detector")
TOPIC = os.environ.get("MACHINES", "+")  # one machine's name, or + for all
STATE = Path(os.environ.get("STATE_DIR", "/state"))
QUIET = float(os.environ.get("QUIET_PERIODS", 3))  # say the stream has stopped after this many recording periods without one
CONFIG = json.loads(Path(os.environ.get("CONFIG", "/config/machines.json")).read_text())
monitors, heard, quiet, lock = {}, {}, set(), threading.Lock()


def say(client, machine, what, **more):
    msg = {"time": time.time(), "machine": machine, "event": what} | more
    client.publish(f"bvib/{machine}/event", json.dumps(msg), qos=1)
    print(json.dumps(msg), flush=True)


def monitor(machine, run):
    """The machine's monitor. A new run (a new bearing) starts from nothing; otherwise carry on from disk."""
    m = monitors.get(machine)
    if m is None or m.s.get("run") != run:
        f = STATE / f"{machine}.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        m = monitors[machine] = stream.Monitor(CONFIG[machine], old if old.get("run") == run else None)
        m.s["run"] = run
    return m


def save(machine, s):
    tmp = STATE / f"{machine}.tmp"
    tmp.write_text(json.dumps(s))
    tmp.replace(STATE / f"{machine}.json")  # never leaves half a file


def on_message(client, _, msg):
    t0, c0 = time.time(), time.process_time()
    machine = msg.topic.split("/")[1]
    try:
        h, x = stream.unpack(msg.payload)
        m = monitor(machine, h["run"])
        r = m.step(h["rec"], x)
    except Exception as e:  # a bad message must not stop the other machines, or be sent for ever
        say(client, machine, f"unreadable message: {type(e).__name__}: {e}")
        client.ack(msg.mid, msg.qos)
        return
    with lock:
        heard[machine] = (time.time(), h["period_s"])
        back = machine in quiet
        quiet.discard(machine)
    if back:
        say(client, machine, "stream is back", rec=h["rec"])
    if r:
        for e in r["events"]:
            say(client, machine, e, rec=h["rec"], hours=h["hours"])
        now = time.time()
        r |= {"machine": machine, "run": h["run"], "hours": h["hours"], "sent": h["sent"], "behind_s": round(now - h["sent"], 4), "work_ms": round(1000 * (now - t0), 2), "cpu_ms": round(1000 * (time.process_time() - c0), 2)}
        save(machine, m.s)
        client.publish(f"bvib/{machine}/state", json.dumps(r), qos=1, retain=True)
    client.ack(msg.mid, msg.qos)


def on_connect(client, _, flags, why, *__):
    if why.is_failure:
        print("refused:", why, flush=True)
        return
    client.subscribe(f"bvib/{TOPIC}/raw", qos=1)
    client.publish(f"bvib/detector/{ME}", "online", qos=1, retain=True)
    print("connected", flush=True)


def watch(client, stop):
    """Notice machines that have gone quiet. Silence must not look like health."""
    while not stop.wait(0.5):
        (STATE / "alive").touch()
        if not client.is_connected():
            with lock:  # nobody can be heard: don't blame the machines
                for k, (_, p) in heard.items():
                    heard[k] = (time.time(), p)
            continue
        with lock:
            late = [k for k, (t, p) in heard.items() if k not in quiet and time.time() - t > max(2, QUIET * p)]
            quiet.update(late)
        for k in late:
            say(client, k, "stream stopped", last_rec=monitors[k].s["last"])


def main():
    c = broker.client("detector", ME, clean_session=False, manual_ack=True)
    c.on_connect, c.on_message = on_connect, on_message
    c.on_disconnect = lambda *a: print("disconnected", flush=True)
    c.will_set(f"bvib/detector/{ME}", "offline", qos=1, retain=True)
    stop = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: (stop.set(), c.disconnect()))
    c.connect_async(broker.HOST, broker.PORT, keepalive=10)
    threading.Thread(target=watch, args=(c, stop), daemon=True).start()
    c.loop_forever(retry_first_connection=True)


if __name__ == "__main__":
    main()
