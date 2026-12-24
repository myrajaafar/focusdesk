"""MQTT sensor publisher for FocusDesk.

Publishes simulated sensor readings so the app can run in MQTT mode:

    python sensor_publisher.py normal
    python sensor_publisher.py noisy
    python sensor_publisher.py dark
    python sensor_publisher.py empty
    python sensor_publisher.py rising

Topics: focusdesk/desk1/noise | lux | presence
Payload: JSON {"value": <float>, "ts": <iso timestamp>} every second.
Stop with Ctrl+C. Requires a running Mosquitto broker on localhost:1883.
"""

import argparse
import json
import random
import time
from datetime import datetime

import paho.mqtt.client as mqtt

PREFIX = "focusdesk"
DEVICE = "desk1"

SCENARIOS = {
    "normal":  {"noise": (40, 55), "lux": (350, 500), "presence": 4},
    "noisy":   {"noise": (72, 88), "lux": (350, 500), "presence": 4},
    "dark":    {"noise": (40, 55), "lux": (60, 150),  "presence": 4},
    "empty":   {"noise": (30, 40), "lux": (50, 400),  "presence": 0},
    "rising":  {"noise": (40, 55), "lux": (350, 500), "presence": 4,
                "noise_climb": (0.8, 2.5)},   # noise climbs each tick
}


def walk(value, rng, lo, hi, step):
    target = (lo + hi) / 2.0
    value += (target - value) * 0.1 + rng.uniform(-step, step)
    return max(lo, min(hi, value))


def main():
    ap = argparse.ArgumentParser(description="FocusDesk sensor publisher")
    ap.add_argument("scenario", choices=sorted(SCENARIOS), default="normal",
                    nargs="?")
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--device", default=DEVICE)
    args = ap.parse_args()

    spec = SCENARIOS[args.scenario]
    rng = random.Random()
    noise, lux = 45.0, 400.0
    presence = spec.get("presence", 4)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id=f"focusdesk-sensors-{args.device}")
    client.connect(args.broker, args.port, keepalive=30)
    client.loop_start()

    base = f"{PREFIX}/{args.device}"
    print(f"publishing '{args.scenario}' to {base}/{{noise,lux,presence}} "
          f"on {args.broker}:{args.port} - Ctrl+C to stop")

    try:
        while True:
            noise = walk(noise, rng, *spec["noise"], step=1.5)
            if "noise_climb" in spec:
                noise = min(spec["noise"][1] + 15.0,
                            noise + rng.uniform(*spec["noise_climb"]))
            lux = walk(lux, rng, *spec["lux"], step=10.0)
            ts = datetime.now().isoformat(timespec="seconds")

            for topic, value in (("noise", round(noise, 1)),
                                 ("lux", round(lux, 0)),
                                 ("presence", int(presence))):
                client.publish(f"{base}/{topic}",
                               json.dumps({"value": value, "ts": ts}), qos=0)
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
