"""Download CWRU and Paderborn into data/raw/, a few files at a time; finished files are skipped.

    python scripts/download_data.py cwru
    python scripts/download_data.py paderborn
    python scripts/download_data.py femto

CWRU: file numbers are read from the four official download pages.
Paderborn: the university's server is the original. This uses the Zenodo copy (record 15845309), which lacks
bearing KA08, and checks each file against Zenodo's MD5. The original license is CC BY-NC 4.0.
FEMTO: NASA's link is closed, so this takes a GitHub mirror of the IEEE PHM 2012 challenge files as one archive (about 750 MB)
and unpacks it, refusing any path that would land outside data/raw/femto.
"""
import hashlib
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
CWRU = "https://engineering.case.edu/bearingdatacenter/"
CWRU_PAGES = ["normal-baseline-data", "12k-drive-end-bearing-fault-data",
              "48k-drive-end-bearing-fault-data", "12k-fan-end-bearing-fault-data"]
ZENODO = "https://zenodo.org/api/records/15845309"
FEMTO = "https://codeload.github.com/Lucky-Loek/ieee-phm-2012-data-challenge-dataset/tar.gz/refs/heads/master"


def get(url):
    return urllib.request.urlopen(url, timeout=120)


def fetch(job):
    url, dest, size, md5 = job
    if dest.exists() and (size is None or dest.stat().st_size == size):
        return dest.name, "kept"
    part = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(3):
        try:
            digest, n = hashlib.md5(), 0
            with get(url) as r, open(part, "wb") as f:
                expected = size or int(r.headers["Content-Length"])
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    digest.update(chunk)
                    n += len(chunk)
            if n != expected:
                raise OSError(f"{n} bytes, expected {expected}")
            if md5 and digest.hexdigest() != md5:
                raise OSError("MD5 mismatch")
            part.rename(dest)
            return dest.name, "ok"
        except OSError as e:
            error = e
    return dest.name, f"FAILED: {error}"


def cwru_jobs():
    urls = set()
    for page in CWRU_PAGES:
        html = get(CWRU + page).read().decode("utf-8", "replace")
        urls |= set(re.findall(r'https://engineering\.case\.edu/sites/default/files/\d+\.mat', html))
    return [(u, RAW / "cwru" / u.rsplit("/", 1)[1], None, None) for u in sorted(urls)]


def paderborn_jobs():
    files = json.load(get(ZENODO))["files"]
    return [(f["links"]["self"], RAW / "paderborn" / f["key"], f["size"], f["checksum"].removeprefix("md5:"))
            for f in files]


def femto():
    import tarfile
    dest = RAW / "femto"
    dest.mkdir(parents=True, exist_ok=True)
    if not (dest / "femto.tar.gz").exists():                       # the mirror sends no length, so the archive is checked by opening it
        part = dest / "femto.tar.gz.part"
        with get(FEMTO) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        part.rename(dest / "femto.tar.gz")
    with tarfile.open(dest / "femto.tar.gz") as t:
        t.extractall(dest, filter="data")
    print("femto:", sum(1 for _ in dest.rglob("acc_*.csv")), "vibration files")


if __name__ == "__main__":
    name = sys.argv[1]
    if name == "femto":
        femto()
        sys.exit()
    jobs = {"cwru": cwru_jobs, "paderborn": paderborn_jobs}[name]()
    (RAW / name).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(fetch, jobs))
    bad = [r for r in results if r[1].startswith("FAILED")]
    print(f"{name}: {len(results) - len(bad)} of {len(results)} files present")
    for r in bad:
        print(*r)
    sys.exit(bool(bad))
