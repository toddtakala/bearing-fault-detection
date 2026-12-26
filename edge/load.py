"""Load for the capacity test: many made-up machines, all playing recordings of XJTU-SY 1_1, sent at a steady total rate or all at once.

    python load.py --machines 6000 --rate 100 --seconds 20 --run a      # 100 recordings a second, spread over the machines
    python load.py --machines 6000 --burst 2000 --run b                 # as fast as the broker takes them
Prints one line of JSON: how many were sent, and how fast.
"""
import argparse
import json
import multiprocessing as mp
import time

import broker
from bvib import io, stream


def work(k, a, t0, out):
    xs = [io.load_xjtu(p) for p in io.xjtu_files(1, 1)[:20]]
    c = broker.client("sender", f"load-{a.run}-{k}")
    c.max_inflight_messages_set(50)
    c.connect(broker.HOST, broker.PORT)
    c.loop_start()
    n = a.burst or int(a.rate * a.seconds)
    time.sleep(max(0, t0 - time.time()))
    late = 0
    for i in range(k, n, a.procs):
        if a.rate:
            wait = t0 + i / a.rate - time.time()
            late = max(late, -wait)
            time.sleep(max(0, wait))
        while len(c._out_messages) > 100:
            time.sleep(0.002)
        rec = i // a.machines
        h = {"rec": rec, "run": a.run, "fs": 25600, "hours": rec / 60, "period_s": 600, "sent": time.time()}
        c.publish(f"bvib/load-{i % a.machines}/raw", stream.pack(h, xs[rec % 20]), qos=1)
    while c._out_messages:
        time.sleep(0.005)
    out.put((time.time(), late))
    c.disconnect()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--machines", type=int, required=True)
    p.add_argument("--rate", type=float, default=0)
    p.add_argument("--seconds", type=float, default=20)
    p.add_argument("--burst", type=int, default=0)
    p.add_argument("--procs", type=int, default=4)
    p.add_argument("--run", required=True)
    a = p.parse_args()
    q, t0 = mp.Queue(), time.time() + 3
    ps = [mp.Process(target=work, args=(k, a, t0, q)) for k in range(a.procs)]
    [x.start() for x in ps]
    r = [q.get() for _ in ps]
    n, end = a.burst or int(a.rate * a.seconds), max(e for e, _ in r)
    print(json.dumps({"sent": n, "t0": t0, "took_s": round(end - t0, 2), "per_s": round(n / (end - t0), 1), "worst_late_s": round(max(l for _, l in r), 3)}))
