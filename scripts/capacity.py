"""How much can one detector container carry? Needs Docker, edge/make_secrets.sh, and an otherwise idle, plugged-in machine.

    python scripts/capacity.py cpu | memory | network HOST

Fixed before running: a setting "keeps up" when every recording of a steady 20 s run is answered within a second of the last one being sent. For each limit, a burst
measures the most it can answer per second (three times), then steady runs at 95, 90, 80, 70... % of that look for the highest rate that keeps up. Writes reports/tables/capacity_<part>.csv.
"""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pandas as pd

from bvib import io

os.environ.setdefault("LISTEN", "127.0.0.1")
FILES = ["docker", "compose", "-f", "edge/compose.yaml", "-f", "edge/compose.load.yaml"]
N = 6000  # machines
CHIP = next(h for h in Path("/sys/class/hwmon").iterdir() if (h / "name").read_text().strip() == "k10temp")


def sh(*a, check=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"{a}: {r.stderr[-500:]}")
    return r.stdout.strip()


def hot():
    return int((CHIP / "temp1_input").read_text()) / 1000


def mhz():
    return max(int(p.read_text()) for p in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq")) / 1000


class Watch:
    """Counts the answers as they come, through the broker's watcher login."""

    def __init__(self):
        self.got = []
        box = sh(*FILES, "ps", "-q", "broker")
        self.p = subprocess.Popen(["docker", "exec", box, "mosquitto_sub", "-h", "localhost", "-p", "8883", "--cafile", "/mosquitto/secrets/ca.crt", "-u", "watcher", "-P", (io.ROOT / "edge/secrets/watcher.password").read_text().strip(),
                                   "-q", "0", "-F", "%p", "-R", "-t", "bvib/+/state"], stdout=subprocess.PIPE, text=True)
        threading.Thread(target=self.read, daemon=True).start()
        time.sleep(1)

    def read(self):
        for line in self.p.stdout:
            r = json.loads(line)
            self.got.append((time.time(), r["run"], r["sent"], r["behind_s"], r["cpu_ms"]))

    def of(self, run):
        return [g for g in list(self.got) if g[1] == run]


def fresh(cpus, memory):
    os.environ |= {"CPUS": str(cpus), "MEMORY": memory}
    sh(*FILES, "down", "-v")
    sh(*FILES, "up", "-d", "broker", "detector")
    box = sh(*FILES, "ps", "-aq", "detector")
    end = time.time() + 60  # recordings sent before it has ever subscribed are not kept for it (found at 0.1 CPU, where starting takes 10 s)
    while "connected" not in sh("docker", "logs", box) and time.time() < end and sh("docker", "inspect", "-f", "{{.State.Running}}", box) == "true":
        time.sleep(0.2)
    return box


def cgroup(box):
    f = lambda n: sh("docker", "exec", box, "cat", f"/sys/fs/cgroup/{n}", check=False)  # noqa: E731
    c = dict(l.split() for l in f("cpu.stat").splitlines())
    return int(c.get("usage_usec", 0)) / 1e6, int(f("memory.peak") or 0) / 1e6


def load(host, *args):
    run = args[args.index("--run") + 1]
    if host:
        cmd = ["ssh", host, "docker", "run", "--rm", "--network", "bvib-net", "-e", f"BROKER={os.environ['LISTEN']}", "-v", "./bvib-sender/raw:/app/data/raw:ro",
               *[v for f in ("ca.crt", "sender.password") for v in ("-v", f"./bvib-sender/secrets/{f}:/secrets/{f}:ro")], "--entrypoint", "python", "bvib-sender", "load.py", *args]
    else:
        cmd = [*FILES, "run", "--rm", "--entrypoint", "python", "sender", "load.py", *args]
    out = sh(*cmd)
    return json.loads(out.splitlines()[-1]) | {"run": run}


def trial(w, box, host, rate=0, burst=0, seconds=20):
    """One run. Rate is recordings a second; burst sends so many at once."""
    while hot() > 65:
        time.sleep(1)
    run, before, temp, top = f"r{time.time():.0f}", cgroup(box), hot(), [0.0, 0.0]
    done = threading.Event()

    def look():
        while not done.wait(0.5):
            top[:] = max(top[0], hot()), max(top[1], mhz())
    threading.Thread(target=look, daemon=True).start()
    s = load(host, "--machines", str(N), "--run", run, *(["--burst", str(burst)] if burst else ["--rate", str(rate), "--seconds", str(seconds)]))
    end = time.time() + (90 if burst else 1)
    while len(w.of(run)) < s["sent"] and time.time() < end:
        time.sleep(0.02)
    got = w.of(run)
    done.set()
    after = cgroup(box)
    alive = sh("docker", "inspect", "-f", "{{.State.Running}} {{.State.OOMKilled}}", box)
    t = [g[0] for g in got]
    k = len(t) // 10  # rate over the middle, once it is under way
    per_s = (len(t) - 2 * k) / (t[-k - 1] - t[k]) if len(t) > 100 else 0
    r = {"offered_per_s": rate or None, "sent": s["sent"], "sender_managed_per_s": s["per_s"], "answered": len(got), "answered_per_s": round(per_s, 1), "keeps_up": len(got) == s["sent"] if rate else None,
         "median_delay_s": sorted(g[3] for g in got)[len(got) // 2] if got else None, "worst_delay_s": max((g[3] for g in got), default=None), "cpu_s_per_recording": round((after[0] - before[0]) / max(1, len(got)), 5),
         "memory_peak_mb": round(after[1], 1), "running_oom": alive, "temp_start": temp, "temp_max": round(top[0], 1), "mhz_max": round(top[1])}
    print({k: v for k, v in r.items() if v is not None}, flush=True)
    end = time.time() + 60
    while alive.startswith("true") and len(w.of(run)) < s["sent"] and time.time() < end:  # let it finish before the next run
        time.sleep(0.1)
    return r


def setup():
    one = json.loads((io.ROOT / "edge/machines.json").read_text())["xjtu-1_1"]
    (io.ROOT / "edge/load-machines.json").write_text(json.dumps({f"load-{i}": one for i in range(N)}))
    print("profile", Path("/sys/firmware/acpi/platform_profile").read_text().strip(), "| plugged in", Path("/sys/class/power_supply/ACAD/online").read_text().strip(), "| load average", os.getloadavg()[0], flush=True)


def search(rows, w, box, host, tag, guess):
    burst = [trial(w, box, host, burst=int(max(150, guess * 6))) for _ in range(3)]
    rows += [tag | {"kind": "burst"} | b for b in burst]
    best = sorted(b["answered_per_s"] for b in burst)[1]
    for share in (0.95, 0.9, 0.8, 0.7, 0.6, 0.5):
        r = trial(w, box, host, rate=round(share * best, 1))
        rows.append(tag | {"kind": "steady"} | r)
        if r["keeps_up"]:
            break


if __name__ == "__main__":
    part, host = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None
    setup()
    rows = []
    if part == "cpu":
        for cpus, guess in ((1, 400), (0.5, 200), (0.25, 100), (0.1, 35)):
            box = fresh(cpus, "1g")
            print("== CPU", cpus, flush=True)
            search(rows, Watch(), box, host, {"cpus": cpus, "memory": "1g"}, guess)
    elif part == "memory":
        rate = float(sys.argv[2])
        host = None
        for memory in ("512m", "256m", "128m", "96m", "80m", "64m"):
            box = fresh(1, memory)
            print("== memory", memory, flush=True)
            rows.append({"cpus": 1, "memory": memory, "kind": "steady"} | trial(Watch(), box, None, rate=rate))
    elif part == "network":
        box = fresh(1, "1g")
        search(rows, Watch(), box, host, {"cpus": 1, "memory": "1g", "from": host}, 400)
    pd.DataFrame(rows).to_csv(f"reports/tables/capacity_{part}.csv", index=False)
    sh(*FILES, "down", "-v")
