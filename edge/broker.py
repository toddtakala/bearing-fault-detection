"""An MQTT client with this project's encryption and login, from the environment."""
import os
from pathlib import Path

import paho.mqtt.client as mqtt

HOST, PORT = os.environ.get("BROKER", "broker"), int(os.environ.get("BROKER_PORT", 8883))
SECRETS = Path(os.environ.get("SECRETS", "/secrets"))


def client(user, client_id, **more):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, **more)
    c.tls_set(ca_certs=str(SECRETS / "ca.crt"))
    c.username_pw_set(user, (SECRETS / f"{user}.password").read_text().strip())
    c.reconnect_delay_set(1, 10)
    return c
