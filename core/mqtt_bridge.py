"""MQTT bridge for FocusDesk.

Subscribes to sensor topics, tracks per-sensor liveness, and publishes the
inferred state back to the broker.

Topics (all under the focusdesk/ prefix):

    focusdesk/<id>/noise      sensor readings, JSON {"value": .., "ts": ..} or a plain number
    focusdesk/<id>/lux
    focusdesk/<id>/presence
    focusdesk/<id>/state      published by the app: decisions and inferred context
    focusdesk/<id>/command    reserved for external threshold overrides

A sensor that has not published for `silence_s` seconds is considered
silent: its value disappears from the context and dependent rules stop
firing. Use `python sensor_publisher.py <scenario>` to feed the broker.
"""

import json
import threading
import time

import paho.mqtt.client as mqtt

BROKER = "localhost"
PORT = 1883
PREFIX = "focusdesk"
SENSORS = ("noise", "lux", "presence")


class MqttBridge:
    def __init__(self, broker=BROKER, port=PORT, device="desk1"):
        self.broker = broker
        self.port = port
        self.device = device
        self.connected = False
        self._values = {}
        self._last_seen = {}
        self._lock = threading.Lock()
        self._client = None

    # -- lifecycle ---------------------------------------------------
    def start(self):
        if self._client is not None:
            return
        try:
            self._client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2, client_id=f"focusdesk-app-{self.device}")
            self._client.on_connect = self._on_connect
            self._client.on_message = self._on_message
            self._client.connect_async(self.broker, self.port, keepalive=30)
            self._client.loop_start()
        except Exception:
            self._client = None
            self.connected = False

    def stop(self):
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            finally:
                self._client = None
                self.connected = False

    # -- callbacks ---------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = reason_code.is_failure is False
        if self.connected:
            for s in SENSORS:
                client.subscribe(f"{PREFIX}/+/{s}", qos=0)

    def _on_message(self, client, userdata, msg):
        sensor = msg.topic.rsplit("/", 1)[-1]
        if sensor not in SENSORS:
            return
        try:
            payload = msg.payload.decode()
            try:
                data = json.loads(payload)
                value = float(data["value"])
            except (ValueError, TypeError):
                value = float(payload)
        except (ValueError, KeyError):
            return
        with self._lock:
            self._values[sensor] = value
            self._last_seen[sensor] = time.time()

    # -- API ---------------------------------------------------------
    def latest(self, sensor, silence_s=15.0):
        """Return the reading, or None if missing or silent for too long."""
        with self._lock:
            seen = self._last_seen.get(sensor)
            if seen is None or time.time() - seen > silence_s:
                return None
            return self._values.get(sensor)

    def silent_sensors(self, silence_s=15.0):
        return [s for s in SENSORS if self.latest(s, silence_s) is None]

    def publish_state(self, ctx, decision):
        if self._client is None or not self.connected:
            return
        payload = json.dumps({
            "mode": decision["mode"],
            "dnd": decision["dnd"],
            "lamp": decision["lamp"],
            "alerts": [a["message"] for a in decision["alerts"]],
            "context": {
                "noise": ctx.get("noise"),
                "lux": ctx.get("lux"),
                "presence": ctx.get("presence"),
                "session_min": ctx.get("session_min"),
                "planned": ctx.get("planned"),
            },
            "ts": ctx.get("clock").isoformat() if ctx.get("clock") else None,
        }, ensure_ascii=False)
        self._client.publish(f"{PREFIX}/{self.device}/state", payload, qos=0)
