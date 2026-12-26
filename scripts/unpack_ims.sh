#!/usr/bin/env bash
# Unpack IMS.zip and its three RAR files into data/raw/ims/ (needs bsdtar, from the bvib environment).
set -euo pipefail
cd "$(dirname "$0")/../data/raw/ims"
bsdtar -xf IMS.zip --exclude '__MACOSX*'
for n in 1st 2nd 3rd; do mkdir -p "$n"; bsdtar -xf "IMS/${n}_test.rar" -C "$n" & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
find 1st 2nd 3rd -type d | while read -r d; do echo "$d $(find "$d" -maxdepth 1 -type f | wc -l)"; done
