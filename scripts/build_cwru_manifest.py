"""Read CWRU's download tables into data/cwru_manifest.csv: one row per file, with its fault, load and bearing.

`bearing` is the unit to split on: each end + fault type + size + outer race position is treated as one physical
bearing, reused at every load (and at both sampling rates for the drive end). CWRU doesn't publish serial numbers,
so this is an assumption, the same one made by Vieira et al. (MSSP 258, 2026, 114640).
"""
import csv
import re
import urllib.request
from pathlib import Path

BASE = "https://engineering.case.edu/bearingdatacenter/"
PAGES = {"normal-baseline-data": ("normal", None),   # rate confirmed in the audit
         "12k-drive-end-bearing-fault-data": ("DE", 12000),
         "48k-drive-end-bearing-fault-data": ("DE", 48000),
         "12k-fan-end-bearing-fault-data": ("FE", 12000)}
KIND = {"IR": "inner", "B": "ball", "OR": "outer"}

rows = []
for page, (end, fs) in PAGES.items():
    html = urllib.request.urlopen(BASE + page, timeout=60).read().decode("utf-8", "replace")
    links = re.findall(r'<a[^>]*href="[^"]*/(\d+)\.mat"[^>]*>(.*?)</a>', html, re.S)
    for number, label in links:
        label = re.sub(r"<[^>]+>|\s", "", label)
        if end == "normal":
            load = int(label.split("_")[1])
            rows.append((number, label, end, fs, "healthy", 0, "", load, "healthy"))
            continue
        kind, mils, clock, load = re.fullmatch(r"(IR|B|OR)(\d{3})(?:@(\d+))?_(\d)", label).groups()
        clock = clock or ""
        rows.append((number, label, end, fs, KIND[kind], int(mils), clock, int(load),
                     f"{end}-{kind}{mils}" + (f"@{clock}" if clock else "")))

assert len({r[0] for r in rows}) == len(rows), "a file number is listed twice"
out = Path(__file__).resolve().parents[1] / "data" / "cwru_manifest.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("file label fault_end fs fault mils clock load_hp bearing".split())
    w.writerows(sorted(rows, key=lambda r: int(r[0])))
print(len(rows), "files,", len({r[8] for r in rows}), "bearings")
