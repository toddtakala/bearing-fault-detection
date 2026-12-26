#!/usr/bin/env bash
# Download the six XJTU-SY archive parts from the authors' Google Drive into data/raw/xjtu/, three at a time.
# Links: https://biaowang.tech/xjtu-sy-bearing-datasets/   Finished parts are skipped.
set -euo pipefail
cd "$(dirname "$0")/../data/raw/xjtu"
fetch() {
  f="XJTU-SY_Bearing_Datasets.part$1.rar"
  [ -s "$f" ] && { echo "$f kept"; return; }
  curl -fsSL --retry 3 -o "$f.tmp" "https://drive.usercontent.google.com/download?id=$2&export=download&confirm=t"
  [ "$(head -c 4 "$f.tmp")" = "Rar!" ] || { echo "$f is not a RAR file (Drive quota page?)"; return 1; }
  mv "$f.tmp" "$f"; echo "$f $(stat -c %s "$f")"
}
export -f fetch
xargs -P 3 -n 2 bash -c 'fetch "$0" "$1"' <<'IDS'
01 1ATvZuD6j3bPxhyR07Zm-PURmOC4b4uRn
02 162KvWNIpBGtd7EDWo4yP1j5XsaoNHOYU
03 1NvzrGW-KOSy48OZmiFxlE3TPV4CKAcw0
04 1VuQ5-mK11p1S2pTxUZaH_IxOwUlsmN0S
05 1WH4OU4MLaMGQkbh6DghxPA5Dwvsq8tEf
06 1wzQzQUx6-J8DuGczT81OkrkTgOUwL-I_
IDS
