# Configuration Reference

All settings are managed in `/config.json`. The framework uses dot-notation access (e.g., `cfg.get("wifi.sta.ssid")`). Missing keys gracefully fall back to defaults.

> ⚠️ **Warning:** The web-based Settings page (`POST /api/settings`) **replaces the entire file**. Any key not present in the web form will be reset to its default. For surgical updates, use `POST /api/config` or edit the file directly.

## Core Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `app.mode` | string | `"streamer"` | `streamer`, `doorbell`, `motion`, `timelapse`, `tank_monitor`, or `setup`. |
| `board.variant` | string | `"ai_thinker"` | Hardware pin map variant. |
| `board.psram` | bool | `true` | Informational; required for high resolutions (XGA/HD). |

## Network (`wifi`)

| Key | Type | Default | Description |
|---|---|---|---|
| `wifi.mode` | string | `"sta"` | `sta` or `ap`. STA failure auto-falls back to AP. |
| `wifi.sta.ssid` | string | `""` | Required for Station mode. |
| `wifi.sta.password` | string | `""` | Required for Station mode. |
| `wifi.sta.hostname` | string | `"esp32cam"` | DHCP hostname. |
| `wifi.ap.ssid` | string | `"ESP32CAM-Stream"` | Fallback / Setup AP name. |

## Camera (`camera`)

| Key | Type | Default | Description |
|---|---|---|---|
| `camera.frame_size` | string | `"SVGA"` | `VGA` (640x480), `SVGA` (800x600), `XGA` (1024x768), `HD` (1280x720). |
| `camera.quality` | int | `12` | JPEG quality (1–63). **Lower number = better quality, larger file.** |

## Storage (`sd`)

| Key | Type | Default | Description |
|---|---|---|---|
| `sd.enabled` | bool | `true` | Master switch for SD card backup. |
| `sd.mount_point` | string | `"/sd"` | Filesystem mount path. |
| `sd.gallery_dir` | string | `"/sd/captures"` | Directory for saved images. |

## Notifications (`webhook` & `mqtt`)

| Key | Type | Default | Description |
|---|---|---|---|
| `webhook.enabled` | bool | `false` | Enable HTTP POST notifications. |
| `webhook.url` | string | `""` | Target URL. Prefer `http://` on local networks. |
| `mqtt.enabled` | bool | `false` | Enable MQTT v5 publishing. |
| `mqtt.broker` | string | `""` | Broker IP or hostname (e.g., `192.168.1.10`). |
| `mqtt.port` | int | `1883` | Broker port. |
| `mqtt.topic_prefix`| string | `"esp32cam"` | Base topic for all publications. |

## Time (`ntp`)

| Key | Type | Default | Description |
|---|---|---|---|
| `ntp.enabled` | bool | `true` | Sync system clock with `pool.ntp.org` after WiFi connects. |
| `ntp.timezone_offset`| int | `0` | Hours from UTC. *(Note: Currently logged, but filenames remain in UTC due to firmware limitations. See [KNOWN_ISSUES.md](KNOWN_ISSUES.md)).* |

## App-Specific Settings

### Motion Detection (`motion`)
- `motion.threshold` (int, default `1500`): Sensitivity. Lower = more sensitive.
- `motion.cooldown_seconds` (int, default `60`): Minimum seconds between alerts.

### Timelapse (`timelapse`)
- `timelapse.interval_seconds` (int, default `300`): Seconds between captures.

### Doorbell (`doorbell`)
- `doorbell.wake_gpio` (int/null, default `null`): `null` uses the RST button (recommended). Setting a pin enables deep-sleep wake, which is unstable on the lemariva firmware.

### Tank Monitor (`tank_monitor`)
- `tank_monitor.use_ultrasonic` (bool, default `false`): Enable HC-SR04 distance reading.
- `tank_monitor.sleep_mode` (string, default `"light"`): `"light"` (stable) or `"deep"` (firmware caveats apply).

### Battery Monitor (`battery`)
- `battery.enabled` (bool, default `false`): Requires external voltage divider.
- `battery.adc_pin` (int, default `35`): Input-only ADC1 pin.
- `battery.divider_ratio` (float, default `2.0`): e.g., 2.0 for two equal resistors.

## Complete Example

```json
{
  "app":  { "mode": "streamer" },
  "board": { "variant": "ai_thinker", "psram": true },
  "wifi": {
    "mode": "sta",
    "sta": { "ssid": "MyWiFi", "password": "secret", "hostname": "esp32cam",
             "reconnect": true, "reconnect_interval": 5 },
    "ap":  { "ssid": "ESP32CAM-Stream", "password": "", "channel": 1 }
  },
  "camera": { "frame_size": "SVGA", "quality": 12 },
  "led":    { "enabled": true, "gpio": 4, "flash_on_capture": false },
  "httpd":  { "enabled": true, "port": 80, "stream_enabled": true, "api_enabled": true },
  "sd":     { "enabled": true, "mount_point": "/sd", "gallery_dir": "/sd/captures" },
  "webhook":{ "enabled": false, "url": "http://192.168.0.35:8000/", "timeout": 10 },
  "mqtt":   { "enabled": true, "broker": "192.168.0.10", "port": 1883,
              "client_id": "esp32cam_01", "user": "", "password": "",
              "topic_prefix": "home/esp32cam", "device_name": "Front Door Cam" },
  "ntp":    { "enabled": true, "timezone_offset": -6 },
  "battery":{ "enabled": false, "adc_pin": 35, "divider_ratio": 2.0,
              "min_voltage": 3.0, "max_voltage": 4.2, "low_threshold": 20 },
  "motion": { "threshold": 1500, "cooldown_seconds": 60, "check_interval_ms": 500 },
  "timelapse": { "interval_seconds": 300 },
  "doorbell":  { "wake_gpio": null },
  "tank_monitor": { "use_ultrasonic": false, "sleep_seconds": 21600, "sleep_mode": "light" }
}
```
