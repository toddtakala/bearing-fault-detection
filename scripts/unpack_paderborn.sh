#!/usr/bin/env bash
# Unpack every Paderborn archive into data/raw/paderborn/unpacked/, eight at a time (needs bsdtar).
set -euo pipefail
cd "$(dirname "$0")/../data/raw/paderborn"
mkdir -p unpacked
printf '%s\n' *.rar | xargs -P 8 -I{} bsdtar -xf {} -C unpacked
for d in unpacked/*/; do echo "$(basename "$d") $(find "$d" -name '*.mat' | wc -l)"; done
