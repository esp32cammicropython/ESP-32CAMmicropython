# API Reference

Base URL: `http://<device-ip>/`

All endpoints are unauthenticated. See the [Security Notice](../README.md#security-notice).

---

## HTML Pages

| Route | Description |
|---|---|
| `GET /` | Control panel: system diagnostics, actions, LED controls, OTA upload, reboot |
| `GET /stream` | Stream viewer with silent snapshot button |
| `GET /gallery` | Thumbnail grid, per-image delete, delete-all |
| `GET /settings` | Full configuration editor |

---

## Images

### `GET /mjpeg`
Raw MJPEG stream. `Content-Type: multipart/x-mixed-replace; boundary=frame`. Blocks the single-threaded server until the client disconnects.

```html
<img src="http://192.168.0.14/mjpeg">
```

### `GET /capture`
Returns a single JPEG **and** saves it to the gallery as `snapshot_*.jpg`.

```bash
curl http://192.168.0.14/capture -o snap.jpg
```

### `GET /api/snap`
Capture + save to SD, returns a small JSON status. **No image transferred** — designed for the stream page where the server must be freed quickly.

```json
{ "status": "saved", "file": "/sd/captures/snapshot_20261206_143022.jpg" }
```

---

## Status & Diagnostics

### `GET /api/status`
```json
{ "camera_initialized": true, "led_available": true, "led_on": false }
```

### `GET /api/diagnostics`
```json
{
  "uptime_seconds": 9245,
  "uptime_str": "2h 34m",
  "ram": { "free_bytes": 128000, "free_kb": 125.0,
           "allocated_bytes": 96000, "total_bytes": 224000,
           "percent_used": 42.9 },
  "sd":  { "mounted": true, "free_str": "2.3 GB", "total_str": "14.8 GB",
           "free_bytes": 2469606195, "total_bytes": 15891378176,
           "percent_used": 84.5 },
  "wifi":{ "connected": true, "mode": "sta", "ip": "192.168.0.14",
           "rssi": null, "rssi_str": "N/A" }
}
```

### `GET /api/battery`
```json
{ "enabled": true, "voltage": 4.05, "percentage": 88, "low": false }
```

### `GET /api/config`
The complete current configuration as JSON.

---

## Control

### `POST /api/led`
```bash
curl -X POST http://192.168.0.14/api/led \
  -H 'Content-Type: application/json' \
  -d '{"action":"flash"}'
```
Actions: `on`, `off`, `flash`, `blink`. Response: `{"status":"ok","action":"flash"}`

### `POST /api/config`
Merge-style update using dot-notation keys, then persist.
```bash
curl -X POST http://192.168.0.14/api/config \
  -H 'Content-Type: application/json' \
  -d '{"motion.threshold": 2500, "camera.quality": 10}'
```

### `POST /api/settings`
Replaces `/config.json` wholesale with the posted JSON, then reboots.

### `POST /api/reboot`
```json
{ "status": "ok", "message": "Rebooting" }
```

---

## Gallery Management

### `GET /api/delete?file=<name>`
Delete one image.

### `GET /api/delete?all=1`
Delete every `.jpg` in the gallery directory.

---

## OTA Upload

### `POST /api/upload`
`multipart/form-data` with a single `file` field. Saves to `/<filename>`.

```bash
curl -X POST http://192.168.0.14/api/upload -F "file=@config.json"
```

> ### ⚠️ Critical limitation
> The server reads a **single 4096-byte buffer**. Files larger than ~3.5 KB are **silently truncated**.
> 
> **Safe to upload:** `config.json`, small helper scripts.
> **Never upload:** `httpd.py`, `main.py`, or any library module.

---

## MQTT Interface

Topics are `<mqtt.topic_prefix>/<suffix>`.

| Topic | Payload | Content-Type | Emitted by |
|---|---|---|---|
| `<prefix>/image` | Raw binary JPEG | `image/jpeg` | all capture apps |
| `<prefix>/event` | `{"event":"doorbell_ring","timestamp":...}` | `application/json` | doorbell |
| `<prefix>/sensor` | `{"distance_cm":42.5,"timestamp":...}` | `application/json` | tank_monitor |
| `<prefix>/state` | `ON` / `OFF` | — | doorbell |
| `<prefix>/motion_state` | `ON` / `OFF` | — | motion |

### Subscribing from the command line
```bash
# Watch JSON telemetry
mosquitto_sub -h test.mosquitto.org -t "home/esp32cam/#" -v

# Save one image to disk
mosquitto_sub -h test.mosquitto.org -t "home/esp32cam/image" -C 1 > doorbell.jpg
```

---

## Webhook Payloads

`POST` to `webhook.url`, `Content-Type: application/json`.

**Doorbell**
```json
{ "device": "esp32cam-doorbell", "event": "doorbell_ring",
  "timestamp": 1765000000, "image_base64": "/9j/4AAQ..." }
```

**Motion**
```json
{ "device": "esp32cam-motion", "event": "motion_detected",
  "timestamp": 1765000000, "image_base64": "/9j/4AAQ..." }
```

**Tank**
```json
{ "device": "esp32cam-tank", "event": "tank_check",
  "timestamp": 1765000000, "distance_cm": 42.5,
  "image_base64": "/9j/4AAQ..." }
```

**Timelapse**
```json
{ "device": "esp32cam-timelapse", "event": "timelapse_frame",
  "timestamp": 1765000000, "image_base64": "/9j/4AAQ..." }
```
