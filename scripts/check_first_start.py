"""Checks that recordings sent while nobody is listening are kept: before the detector's and recorder's first ever start, and again while the detector is stopped.

    python scripts/check_first_start.py

Uses its own new set of containers (named after the time, on 127.0.0.2) next to any that are running, stops them at the end and deletes nothing.
"""
import os
import subprocess
import sys
import time

NAME = f"bvibcheck{int(time.time())}"
COMPOSE = ["docker", "compose", "-p", NAME, "-f", "edge/compose.yaml"]
ENV = os.environ | {"LISTEN": "127.0.0.2"}
QUERY = 'from(bucket:"bvib") |> range(start:-1h) |> filter(fn:(r) => r._measurement == "result" and r._field == "rec") |> count() |> keep(columns:["_value"])'


def sh(*a):
    r = subprocess.run(a, env=ENV, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{' '.join(a[:9])}\n{r.stderr[-800:]}")
    return r.stdout + r.stderr


def stored(want, what):
    """Waits up to 30 s for that many results in the database, then a moment more in case there are too many."""
    n, end = 0, time.time() + 30
    while n < want and time.time() < end:
        time.sleep(1)
        r = subprocess.run(["docker", "exec", f"{NAME}-influxdb-1", "sh", "-c", f"influx query -o bvib -t $(cat /secrets/influx.token) --raw '{QUERY}'"], capture_output=True, text=True).stdout
        n = sum(int(x) for line in r.splitlines() if (x := line.rsplit(",", 1)[-1].strip()).isdigit())
    print("ok  " if n == want else "FAIL", f"{what}: {n} of {want} results stored", flush=True)
    return n == want


def main():
    send = lambda n, run: sh(*COMPOSE, "run", "sender", "xjtu-1_1", "--period", "0.05", "--last", str(n - 1), "--run", run)  # noqa: E731
    everything = ["up", "-d", "detector", "recorder", "inbox", "influxdb"]
    sh(*COMPOSE, "up", "-d", "broker", "session")
    time.sleep(2)
    send(20, "first")
    sh(*COMPOSE, "up", "-d", "detector")
    time.sleep(3)
    sh(*COMPOSE, *everything)
    good = stored(20, "sent before the detector and recorder had ever run")
    sh(*COMPOSE, "stop", "-t", "3", "detector")
    send(30, "second")
    sh(*COMPOSE, *everything)
    good &= stored(50, "30 more sent while the detector was stopped")
    sh(*COMPOSE, *everything)
    time.sleep(3)
    n = sh("docker", "logs", f"{NAME}-detector-1").count("disconnected")
    print("ok  " if n == 1 else "FAIL", f"'up' again on a running system leaves the detector alone: disconnected {n} time(s), 1 of them the stop above")
    sh(*COMPOSE, "stop", "-t", "3")
    sys.exit(not (good and n == 1))


if __name__ == "__main__":
    main()
