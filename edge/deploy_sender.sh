#!/bin/sh
# Puts the sender on another machine over SSH: image, its two secret files, and the recordings of the bearings named.
#   edge/deploy_sender.sh other-machine Bearing1_1 [Bearing2_4 ...]
# Everything lands in ~/bvib-sender there, plus the image bvib-sender and the Docker network bvib-net.
set -eu
host=$1; shift
cd "$(dirname "$0")/.."
ssh "$host" 'umask 077; mkdir -p bvib-sender/secrets bvib-sender/raw; docker network inspect bvib-net >/dev/null 2>&1 || docker network create bvib-net >/dev/null'
rsync -a edge/secrets/ca.crt edge/secrets/sender.password "$host:bvib-sender/secrets/"
for b in "$@"; do
    d=$(cd data/raw && find xjtu -type d -name "$b")
    rsync -aR "data/raw/./$d" "$host:bvib-sender/raw/"
done
# The container runs as another user, so the recordings must be readable; ~/bvib-sender itself stays closed to others there.
ssh "$host" 'chmod -R a+rX bvib-sender/raw'
docker save bvib-sender | gzip -1 | ssh "$host" 'docker load'
