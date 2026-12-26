#!/bin/sh
# Certificates and passwords for the broker, in edge/secrets (never committed, never copied into an image).
#   edge/make_secrets.sh 192.0.2.10      # this machine's address on the local network
# Running it again replaces them all, so every sender needs its files again.
set -eu
ip=${1:?give this machine\'s network address}
cd "$(dirname "$0")"
umask 077
rm -rf secrets && mkdir secrets && cd secrets
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 825 -subj "/CN=bvib test CA" -keyout ca.key -out ca.crt 2>/dev/null
openssl req -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -subj "/CN=bvib-broker" -keyout server.key -out server.csr 2>/dev/null
printf 'subjectAltName=IP:%s,DNS:broker,DNS:localhost' "$ip" > san
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 825 -extfile san -out server.crt 2>/dev/null
: > passwords
for who in sender detector watcher; do
    openssl rand -hex 24 > "$who.password"
    printf '%s:%s\n' "$who" "$(cat "$who.password")" >> passwords
done
for f in influx.token influx.password grafana.password; do openssl rand -hex 24 > "$f"; done
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/s" --entrypoint mosquitto_passwd eclipse-mosquitto:2 -U /s/passwords
rm san server.csr ca.srl
# The broker and the programs run as other users inside their containers. The folder itself stays closed to everyone else here.
chmod 644 ca.crt server.crt server.key passwords ./*.password influx.token
chmod 600 ca.key
chmod 700 .
echo "done: edge/secrets for $ip"
