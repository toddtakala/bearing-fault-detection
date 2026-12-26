"""Breaks the running containers on purpose and checks that nothing is lost.

    python scripts/check_container.py                                     # everything on this machine
    LISTEN=192.0.2.10 python scripts/check_container.py other-machine        # the sender on another machine (edge/deploy_sender.sh first)
    LISTEN=192.0.2.10 python scripts/check_container.py other-machine slow   # a recording every 8 s, and only the detector's network cut

One bearing (XJTU-SY 1_1, 123 recordings, one every 0.3 s) is streamed. On the way the detector's network is cut, the detector is killed, and the sender is paused
(or, on another machine, its network is cut). Every result must then match a run that nothing happened to. Writes reports/tables/container_check[_remote][_slow].csv
(events) and leaves the containers running.
"""
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np
import pandas as pd

from bvib import io, stream

M = "xjtu-1_1"
HOST = next((a for a in sys.argv[1:] if a != "slow"), None)
SLOW = "slow" in sys.argv
PERIOD, LAST = (8, 11) if SLOW else (0.3, 122)
COMPOSE = ["docker", "compose", "-f", "edge/compose.yaml"]


def sh(*a, check=True):
    return subprocess.run(a, check=check, capture_output=True, text=True).stdout.strip()


def main():
    run = str(int(time.time()))
    sh(*COMPOSE, "up", "-d")
    time.sleep(3)
    box = sh(*COMPOSE, "ps", "-q", "detector")
    net = "bvib_default"
    got, t0 = [], time.time()
    sub = subprocess.Popen(["docker", "exec", sh(*COMPOSE, "ps", "-q", "broker"), "mosquitto_sub", "-h", "localhost", "-p", "8883", "--cafile", "/mosquitto/secrets/ca.crt", "-u", "watcher", "-P", (io.ROOT / "edge/secrets/watcher.password").read_text().strip(), "-q", "1", "-F", "%t %p", "-t", f"bvib/{M}/state", "-t", f"bvib/{M}/event", "-t", "bvib/detector/+"], stdout=subprocess.PIPE, text=True)
    threading.Thread(target=lambda: [got.append((time.time(), *line.strip().split(" ", 1))) for line in sub.stdout], daemon=True).start()
    name = f"bvib-sender-{run}"
    there = ["ssh", HOST] if HOST else []
    args = [M, "--period", str(PERIOD), "--last", str(LAST), "--run", run]
    start = [*there, "docker", "run", "--rm", "--name", name, "--network", "bvib-net", "-e", f"BROKER={os.environ['LISTEN']}", "-v", "./bvib-sender/raw:/app/data/raw:ro",
             *[v for f in ("ca.crt", "sender.password") for v in ("-v", f"./bvib-sender/secrets/{f}:/secrets/{f}:ro")], "bvib-sender", *args] if HOST else [*COMPOSE, "run", "--rm", "--name", name, "sender", *args]
    sender = subprocess.Popen(start, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    results = lambda: [json.loads(p) for _, t, p in list(got) if t.endswith("/state") and json.loads(p)["run"] == run]  # noqa: E731

    def until(rec):
        end = time.time() + 60 + 12 * PERIOD
        while not any(r["rec"] >= rec for r in results()):
            if time.time() > end or sender.poll():
                sys.exit(f"no result for recording {rec}; sender: {sender.stdout.read()[-600:] if sender.poll() else 'still running'}")
            time.sleep(0.05)

    log = []
    def act(what, *cmd):
        log.append((time.time(), "test", what))
        sh(*cmd)

    until(2 if SLOW else 25)
    act("detector's network cut", "docker", "network", "disconnect", net, box)
    time.sleep(30 if SLOW else 6)
    act("detector's network restored", "docker", "network", "connect", net, box)
    if not SLOW:
        until(60)
        act("detector killed", "docker", "kill", "-s", "KILL", box)
        time.sleep(3)
        act("detector started", "docker", "start", box)
        until(90)
        if HOST:
            act("sender's network cut", *there, "docker", "network", "disconnect", "bvib-net", name)
            time.sleep(6)
            act("sender's network restored", *there, "docker", "network", "connect", "bvib-net", name)
        else:
            act("sender paused", "docker", "pause", name)
            time.sleep(5)
            act("sender resumed", "docker", "unpause", name)
    until(LAST)
    sender.wait(30)
    time.sleep(1)
    sub.terminate()

    r = pd.DataFrame(results())
    m = stream.Monitor(json.loads((io.ROOT / "edge/machines.json").read_text())[M])
    want = [m.step(i, stream.unpack(stream.pack({}, io.load_xjtu(p)))[1]) for i, p in enumerate(io.xjtu_files(1, 1)[:LAST + 1])]
    print("results", len(r), "| each recording once and in order:", r.rec.tolist() == list(range(LAST + 1)))
    d = r.drop_duplicates("rec").set_index("rec")
    print("same status:", all(d.status.get(w["rec"]) == w["status"] for w in want), "| largest RMS gap", np.nanmax([abs((d.rms_times.get(w["rec"]) or np.nan) - w["rms_times"]) for w in want if w["rms_times"]]),
          "| largest line gap dB", np.nanmax([abs((d.line_db.get(w["rec"]) or np.nan) - w["line_db"]) for w in want if w["line_db"]]))
    ev = [(t, "detector", json.loads(p)["event"] + (f" (recording {json.loads(p)['rec']})" if "rec" in json.loads(p) else "")) for t, k, p in got if k.endswith("/event")]
    ev += [(t, "broker", "detector " + p) for t, k, p in got if "/detector/" in k and t > log[0][0] - 1e-9]
    e = pd.DataFrame(sorted(log + ev), columns=["at_s", "who", "what"])
    e.at_s = (e.at_s - t0).round(1)
    e.to_csv(f"reports/tables/container_check{'_remote' if HOST else ''}{'_slow' if SLOW else ''}.csv", index=False)
    print(e.to_string())
    print("delay from sent to answered, s: median", r.behind_s.median(), "max", r.behind_s.max(), "| work ms median", r.work_ms.median(), "p99", r.work_ms.quantile(0.99), "| cpu ms median", r.cpu_ms.median())
    print(sh("docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}} {{.MemUsage}}"), "|", sh("docker", "inspect", "-f", "{{.State.Health.Status}} cpus={{.HostConfig.NanoCpus}} mem={{.HostConfig.Memory}} readonly={{.HostConfig.ReadonlyRootfs}} user={{.Config.User}}", box))
    print("sender said:", sender.stdout.read().split("\n"))
    print("peak memory MB:", int(sh("docker", "exec", box, "cat", "/sys/fs/cgroup/memory.peak")) / 1e6)


if __name__ == "__main__":
    main()
