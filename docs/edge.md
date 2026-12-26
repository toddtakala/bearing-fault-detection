# The alarm as a live service (Phase 6)

The Phase 2 alarm runs in a container held to 1 CPU and 1 GB of memory, fed one recording at a time through an MQTT broker. The broker and detector run on a laptop, and the sender runs
on that laptop or on another machine on the local network.
Nothing here says how a real gateway would perform: the limits cap CPU time and memory, but a laptop core is faster than a gateway's.

Code: `src/bvib/stream.py` (the detector's logic), `edge/` (detector service, sender, Dockerfile, broker settings, compose file). Checks: `tests/test_stream.py`,
`scripts/check_stream.py`, `scripts/check_container.py`, `scripts/check_first_start.py`, `scripts/gate.py`.

    python scripts/export_machines.py                                   # limits and settings for 27 machines
    edge/make_secrets.sh 192.0.2.10                                  # certificates and passwords; use this machine's address
    docker compose -f edge/compose.yaml --profile tools build
    docker compose -f edge/compose.yaml up -d
    docker compose -f edge/compose.yaml run --rm sender xjtu-1_1 --period 0.5
    docker compose -f edge/compose.yaml logs -f detector inbox          # events, and the notifications sent

The dashboard is at http://localhost:3000 (user `admin`, password in `edge/secrets/grafana.password`).

With the sender on another machine that has Docker:

    LISTEN=192.0.2.10 docker compose -f edge/compose.yaml up -d      # opens port 8883 on that address
    edge/deploy_sender.sh other-machine Bearing1_1                      # image, two secret files and the recordings
    LISTEN=192.0.2.10 python scripts/check_container.py other-machine      # streams from there, and breaks things

## How it works

- **Sender:** plays the life tests from disk, one recording per message, at any speed. If the broker is away it keeps recordings in memory and sends them in order later.
- **Broker:** Mosquitto. It keeps recordings for a detector that is away, up to 2 GB. It listens on this machine only, unless `LISTEN` says otherwise.
- **Security:** every connection is encrypted and needs a password. The sender can only send recordings, the detector can only read them and write results, and a third login can only watch. Passwords are made on the spot, and never
  enter Git or an image. Tried and refused: no password, a wrong one, no encryption, and a sender forging a result.
- **Detector:** learns each machine's baseline from its first recordings, then applies the Phase 2 limits. High vibration alone is a caution. Vibration and the fault line together are an alarm, as Phase 5 advises.
- **Nothing lost in a crash:** a recording is acknowledged only once the detector's state is on disk. If it dies first, the broker sends the recording again, and repeats are dropped.
- **Sensor checks:** missing samples, a flat sensor, clipping, or values that aren't numbers. Such a recording is reported and not scored.
- **Recorder:** writes every result and event to InfluxDB, and sends a notification for an alarm, a sensor problem, a stopped stream or a stopped detector. Cautions and drift are recorded and shown, but don't notify anyone.
- **Silence is reported.** If a machine sends nothing for three periods, the detector says the stream has stopped. If the detector dies, the broker says so.

## Does it give the same answers as the offline analysis?

Every life-test recording, 47,060 across 27 machines, was fed through the streaming code, with a restart every 200 recordings (`reports/tables/stream_check.csv`).
**The first alarm is on the same recording for all 27.** The status differs on one recording: the clipping check refused one from IMS bearing 3-3, near the end of its test, that the offline analysis had scored.
Limits for each XJTU-SY bearing were learned without it.

## What happens when things break?

XJTU-SY bearing 1_1 was streamed from a server on the same network to the broker and detector on the laptop. Recordings came every 0.3 s, and things were broken on purpose three times (`reports/tables/container_check_remote.csv`):

| Test | What happened |
|---|---|
| Detector's network cut for 6 s | The broker held the recordings. All were processed on return |
| Detector killed for 3 s | The broker announced "offline". Once started again, it read its state and carried on |
| Sender's network cut for 6 s | "Stream stopped" after about 2.5 s. The sender kept its recordings and sent them on return |

**All 123 recordings were answered once, in order, with the same results as an undisturbed run.** The alarm came at recording 78, as offline. The same test with everything on the laptop gives the same result (`container_check.csv`).

**Who gets the blame for a cut?** The detector needs 10 to 15 s to notice that its own connection is gone. At 0.3 s a recording it wrongly reported "stream stopped" when it was the one cut off. At 8 s a recording, with a 30 s cut, it didn't:
the broker marked the detector offline after 15 s and no machine was blamed (`container_check_remote_slow.csv`). The real pace is a recording a minute, so this should hold there too.

Each recording took about 3 ms of processing (4.5 ms at the 99th percentile), and the container's memory peaked at 80 MB. On one machine the answer came 7 ms after sending. Across the network it was about 60 to 70 ms,
but that includes any difference between the two machines' clocks, which wasn't measured. The timing results proper are below.

## Results, dashboard and notifications

The Grafana dashboard shows each machine's status, its vibration and fault line, drift, alarm rate, response time and a list of events. A machine that stops sending is shown as "no data", because its last status would look like health.

- Three bearings were streamed at once and the database was stopped for 6 s partway. All 1,147 results were stored, because the recorder keeps them and tries again.
- **Notifications go to a stand-in on the same machine.** `edge/inbox.py` prints what it is sent. Set `NOTIFY_URL` to use a real service that accepts JSON. None has been tried.
- A bearing hovering around its limit notifies again each time it goes back into alarm. XJTU-SY 2_3 did so six times in that run.
- Grafana contacted grafana.com for plugin updates the first time it ran. Update checks are now off and its container can't look up internet addresses.

`python scripts/check_first_start.py` checks that nothing is lost when nobody is listening yet: 20 recordings sent before the detector and recorder had ever run, then 30 more while the detector was stopped. All 50 results were stored.

## Does normal running drift?

The limits are relative to a baseline learned at the start, so a baseline that goes stale spoils them. The detector takes the median RMS of the last 50 normal recordings and reports drift when it is more than half the caution limit away from the baseline, up or down.

**It reported drift on 14 of the 27 bearings before any damage began** (7 of 12 on IMS, 7 of 15 on XJTU-SY; `reports/tables/stream_check.csv`). So drift is common in healthy running and, on its own, is not a sign of a fault. Treat it as a prompt to look at the baseline.
The rule was set once and not tuned. The detector doesn't relearn the baseline by itself, since that could hide slow damage.

## What stops a worse detector from being released?

`.github/workflows/tests.yml` runs on every push. It runs the tests, then `scripts/gate.py`, then the streaming tests inside the detector image at 1 CPU and 1 GB. A detector that fails any of them shows as a failed check. The image isn't published anywhere.

The gate repeats the Phase 2 evaluation through the streaming code. The raw recordings are too big for Git, so it uses a 770 kB table of the two indicators for every recording (`data/gate/indicators.parquet`).

| Target | XJTU-SY, 15 held-out bearings | IMS, limits from XJTU-SY only |
|---|---|---|
| Failures caught by a caution | at least 14 | at least 4 of 4 |
| Failures caught by an alarm | at least 13 | at least 4 of 4 |
| False cautions per 1,000 healthy recordings | at most 2.36 | |
| False alarms | at most 0.95 per 1,000 | none |

- The targets are what Phase 2 achieved, so a release can match it or do better.
- **The shipped limits must equal the held-out ones,** so a limit learned from the bearing it is judged on is refused.
- It was tried on two deliberate mistakes and refused both: one limit raised by 10%, and an alarm that acts on a single recording instead of the middle of five.
- The table holds indicators already computed, so the gate can't see a change in how they are computed. A test with fixed numbers catches that instead.
- Tests that need the raw or processed data skip themselves there, including the one that checks the diagnosis splits for shared bearings. They run only on a machine with the data.

## ARM

The image also builds for 64-bit ARM, and the streaming tests pass in it, at 1 CPU and 1 GB. That was under emulation on the x86 laptop, so it shows that the software works on ARM and says nothing about speed. Nothing here has run on real ARM hardware.

    docker run --privileged --rm tonistiigi/binfmt --install arm64      # emulation, until the next restart
    docker buildx build --platform linux/arm64 -f edge/Dockerfile --target detector-test -t bvib-detector-test:arm64 --load .
    docker run --rm --platform linux/arm64 --cpus 1 --memory 1g bvib-detector-test:arm64

## Against ISO 13374

ISO 13374 describes condition monitoring as six blocks. The service covers four of them, and health assessment in part.

| Block | Here |
|---|---|
| Data acquisition | `edge/sender.py` plays recordings from disk in place of a sensor |
| Data manipulation | RMS and the 2–6 kHz envelope fault line, in `stream.indicators` |
| State detection | Baseline, caution and alarm limits, sensor checks, drift |
| Health assessment | Partly: the alarm says a race is damaged. It doesn't name which one, though Phase 3 can |
| Prognostic assessment | Not in the service. Phase 4 found that hours left can't be forecast on a new rig |
| Advisory generation | Notifications, and "prepare at the caution, change at the alarm" from Phase 5 |

## How much can one container carry?

`edge/load.py` plays the first 20 recordings of XJTU-SY 1_1 as 6,000 made-up machines, about 262 kB each. `scripts/capacity.py` runs the tests. The rule was fixed first: a setting keeps up when every recording of a steady 20 s
run is answered within a second of the last one being sent. A burst measures the most it can answer, three times, and the steady run starts at 95% of the middle value. That first steady run kept up every time, so the true limit lies
between the two.

| CPU limit | Most in a burst, per second | Kept up with, per second | Slowest answer | CPU time each |
|---|---|---|---|---|
| 1 core | 424 | 402 | 0.07 s | 2.4 ms |
| 0.5 | 201 | 191 | 0.11 s | 2.7 ms |
| 0.25 | 98 | 93 | 0.25 s | 2.8 ms |
| 0.1 | 34 | 32 | 0.59 s | 3.4 ms |

- **CPU gives out first in the container,** and capacity follows the limit almost in proportion.
- **At a recording a minute per machine, 1 core works out to about 24,000 machines** and 0.1 core to about 1,900. This is arithmetic from the rates above. The test itself used 6,000 names, and a real plant's machines don't take turns politely.
- **The smallest memory limit that kept up was 96 MB,** at 1 core and 200 recordings a second, with delays of up to 1.4 s. 128 MB showed no strain. At 80 MB the container was killed for lack of memory partway, and at 64 MB before it answered anything.
- **From another machine, the network gives out first.** With the load on a second machine, 157 recordings a second (41 MB/s) kept up, while the sender already ran 3% behind its schedule. A plain file copy between the same two
  machines managed 34 MB/s, so the path between them is the limit and not the detector. Sending only the features instead of raw vibration would remove it.
- **One burst at 0.1 CPU got no answers at all.** The detector was still starting, and the broker keeps recordings only for a detector it has met before. That run is left out of the table.

Conditions: a laptop with a Ryzen AI 9 HX 370, plugged in, "performance" power profile, otherwise idle, processor 52 to 73 °C and 4.1 GHz throughout. **These are laptop figures.** A gateway's core is slower, so they don't predict a real device. The full
log is in `reports/tables/capacity_*.csv`.

## Known limits

- **At a pace faster than about 5 s a recording, a cut in the detector's own network is blamed on the machine** (above).
- After a cut, the detector can take up to 10 s to reconnect, because it waits longer between tries.
- The certificate names the laptop's current address. If that changes, `make_secrets.sh` must be run again.
- Mosquitto warns that a future version will insist on stricter ownership of its password file.
- The broker saves waiting recordings to disk once a minute, so a power cut there can lose up to a minute of them.
- Results the recorder is holding for a database that is away are in memory, and are lost if the recorder also stops.

## Not done

- A notification through a real phone or chat service.
