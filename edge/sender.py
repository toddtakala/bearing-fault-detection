"""Plays life-test recordings from disk as if a machine were running now, one MQTT message per recording.

    python sender.py xjtu-1_1 [more machines] --period 0.5 [--first 0] [--last 122]

--period is the seconds between recordings of each machine. The real ones are 60 s apart on XJTU-SY and 600 s on IMS. While the broker can't be reached, recordings wait
in memory and go out in order when it returns.
"""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor

import broker
from bvib import io, stream


def files(machine):
    rig, b = machine.split("-", 1)
    if rig == "xjtu":
        return io.xjtu_files(*map(int, b.split("_"))), io.load_xjtu, io.FS["xjtu"], lambda i, f: i / 60
    t, k = map(int, b.split("-"))
    fs = io.ims_files(t)
    start = io.ims_time(fs[0])
    return fs, lambda p: io.load_ims(p)[:, list(io.IMS_CHANNELS[t][k])], io.FS["ims"], lambda i, f: (io.ims_time(f) - start).total_seconds() / 3600


def play(client, machine, a, t0):
    paths, load, fs, hours = files(machine)
    for n, i in enumerate(range(a.first, min(a.last + 1, len(paths)))):
        x = load(paths[i])
        time.sleep(max(0, t0 + n * a.period - time.time()))
        h = {"rec": i, "run": a.run, "fs": fs, "hours": round(hours(i, paths[i]), 4), "period_s": a.period, "sent": time.time()}
        client.publish(f"bvib/{machine}/raw", stream.pack(h, x), qos=1)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("machines", nargs="+")
    p.add_argument("--period", type=float, default=1)
    p.add_argument("--first", type=int, default=0)
    p.add_argument("--last", type=int, default=10**9)
    p.add_argument("--run", default="1", help="change it to start a new bearing")
    a = p.parse_args()
    c = broker.client("sender", f"sender-{a.run}-{a.machines[0]}")
    c.max_queued_messages_set(0)
    c.on_connect = lambda _, __, ___, why, *____: print("connected" if not why.is_failure else f"refused: {why}", flush=True)
    c.on_disconnect = lambda *_: print("disconnected", flush=True)
    c.connect_async(broker.HOST, broker.PORT, keepalive=10)
    c.loop_start()
    t0 = time.time() + 0.5
    with ThreadPoolExecutor(len(a.machines)) as ex:
        jobs = [ex.submit(play, c, m, a, t0 + a.period * k / len(a.machines)) for k, m in enumerate(a.machines)]
    [j.result() for j in jobs]  # stops here with the error if any machine's recordings couldn't be read
    while c._out_messages:  # until the broker has acknowledged everything
        time.sleep(0.1)
    c.disconnect()
    print("sent", flush=True)
