# Architecture & Developer Guide

## Design Principles

1. **The bootloader is permanent.** `main.py` dispatches; it never contains application logic. Adding a mode means adding a module and one `elif`.
2. **Hardware is abstracted.** Apps talk to `Board`, `Camera`, `LED`, `SDManager` — never raw pins.
3. **Fail reachable, not silent.** Any app exception is caught by the launcher and restarted as an AP-mode streamer *in the same boot*.
4. **Local storage is the source of truth.** Network delivery is best-effort; the SD card always gets the image first.
5. **Memory is the constraint.** Every design choice respects a few hundred KB of usable heap.

---

## Boot Sequence

```
Power / RST
   ↓
boot.py            (intentionally near-empty)
   ↓
main.py :: main()
   ├── Config().load()
   ├── config.json missing?  → mode = "setup"
   ├── mode needs WiFi but no SSID? → mode = "setup"
   ├── _load_app(mode)      (dynamic import)
   └── try: app.run(cfg)
       except: log CRITICAL → streamer_app.run(cfg) with wifi.mode="ap"
```

### Why `boot.py` is empty
Earlier revisions ran a boot counter in RTC memory and a deep-sleep soft-reset workaround there. On the lemariva firmware, `esp32.RTC` doesn't exist, so `boot.py` threw on every boot. Conclusion: **touch nothing in `boot.py`.**

---

## Mandatory Initialization Order

```
1. Board / LED           (cheap, no DMA)
2. Battery monitor       (ADC only)
3. WiFi  ────────────────► NTP sync (optional)
4. Diagnostics           (needs WiFi handle)
5. Camera  ──────────────► AFTER WiFi, always
6. HTTP server
```

Initializing the camera before WiFi causes DMA conflicts and hard faults on the lemariva firmware. Do not reorder.

---

## Module Map

### Core

| Module | Responsibility | Key API |
|---|---|---|
| `__init__.py` | Package exports | `Config`, `get_logger` |
| `log.py` | Timestamped leveled logging | `get_logger(name)` |
| `config.py` | Load/save JSON, dot access | `load()`, `save()`, `get(path, default)`, `set(path, value)` |
| `board.py` | Pin maps per variant | `Board(variant)` |
| `camera.py` | Sensor lifecycle + settings | `init(frame_size, quality)`, `capture()`, `deinit()` |
| `led.py` | Flash LED | `on()`, `off()`, `flash(ms)`, `blink(n)` |
| `wifi.py` | STA/AP, defensive connect, NTP hook | `start_sta(...)`, `start_ap(...)`, `stop()` |
| `ntp.py` | Time sync with retries | `sync_time(server, timezone_offset, retries)` |

### Storage & Transport

| Module | Responsibility | Key API |
|---|---|---|
| `sd.py` | Mount with retry, timestamped save | `mount()`, `unmount()`, `save_image(bytes, prefix)` |
| `utils.py` | Base64 + raw-socket webhook POST | `image_to_base64(bytes)`, `send_webhook_json(url, dict)` |
| `mqtt.py` | MQTT v5 over raw TCP | `connect()`, `publish(topic, bytes)`, `publish_image(suffix, bytes)` |
| `dns.py` | Wildcard A-record responder | `CaptiveDNS(ip)`, `.start()`, `.stop()` |

### Observability & UI

| Module | Responsibility | Key API |
|---|---|---|
| `battery.py` | ADC voltage → percentage | `read_voltage()`, `read_percentage()`, `get_status()` |
| `diagnostics.py` | Uptime, RAM, SD space, WiFi state | `Diagnostics(wifi_manager)`, `.get_all()` |
| `httpd.py` | All HTTP routing + embedded HTML/JS | `HTTPServer(...)`, `.start(port)`, `.serve_forever()` |
| `ha_discovery.py` | HA MQTT discovery (optional) | `HADiscovery(mqtt, cfg)` |

---

## Memory Discipline

```python
gc.collect()                  # before every capture
jpeg = cam.capture()
...
sd.save_image(jpeg, "prefix") # SD first — network may fail
...
del jpeg
gc.collect()
```

- **Never hold two full-resolution frames.**
- **Stream files, don't slurp them.**
- **MQTT sends raw bytes, not Base64.**

---

## Firmware Compatibility Rules (lemariva v1.18)

| Rule | Reason |
|---|---|
| `camera.init(0)` — **positional only** | Rejects kwargs on this build |
| Never `camera.deinit()` → `camera.init()` | SCCB/I²C locks up |
| `bytes.decode('utf-8')` — **no `errors=` kwarg** | Built-ins reject kwargs |
| Don't rely on `esp32.RTC` | Absent in this build |
| Don't rely on `umqtt` | Stripped from camera builds |
| Avoid deep-sleep wake for WiFi/SD workloads | Dirty driver state after wake |
| Don't mount SD before WiFi init | Poisons subsequent STA connect |

---

## The Single-Threaded HTTP Server

`serve_forever()` accepts one connection, handles it fully, closes it, then accepts the next. `/mjpeg` blocks that loop indefinitely.

**Pattern used by the stream page:**
```javascript
var savedSrc = stream.src;
stream.src = '';              // close stream, free the server
fetch('/api/snap')            // now this can be accepted
  .then(...)
  .then(function() {
      stream.src = savedSrc;  // reopen
  });
```

---

## Writing a New App

### 1. Create `apps/myapp_app.py`

```python
"""
My custom app.
Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import time
import gc
from esp32cam import get_logger
from esp32cam.board import Board
from esp32cam.camera import Camera
from esp32cam.led import LED
from esp32cam.wifi import WiFiManager
from esp32cam.sd import SDManager

log = get_logger("myapp")


def run(cfg):
    log.info("=== My App Starting ===")

    board = Board(cfg.get("board.variant", "ai_thinker"))
    led = LED(board)

    # WiFi BEFORE camera
    wifi = WiFiManager()
    ssid = cfg.get("wifi.sta.ssid")
    if ssid:
        gc.collect()
        wifi.start_sta(ssid, cfg.get("wifi.sta.password"),
                       timeout=25,
                       sync_ntp=cfg.get("ntp.enabled", True),
                       ntp_offset=cfg.get("ntp.timezone_offset", 0))

    cam = Camera(board)
    try:
        gc.collect()
        cam.init(frame_size=cfg.get("camera.frame_size", "VGA"),
                 quality=cfg.get("camera.quality", 12))
    except Exception as e:
        log.error("Camera init failed: %s", e)
        return

    sd = SDManager() if cfg.get("sd.enabled", True) else None
    if sd:
        sd.mount()

    try:
        while True:
            gc.collect()
            jpeg = cam.capture()
            if jpeg and sd:
                sd.save_image(jpeg, prefix="myapp")
            del jpeg
            gc.collect()
            time.sleep(cfg.get("myapp.interval_seconds", 60))
    finally:
        cam.deinit()
        if sd:
            sd.unmount()
        wifi.stop()
        led.off()
```

### 2. Register in `main.py::_load_app()`

```python
    elif mode == "myapp":
        from apps import myapp_app
        return myapp_app
```

### 3. Add config defaults

Add a `myapp` block to `config.json`. Read every value with `cfg.get(path, default)`.

### Checklist
- [ ] GPL header
- [ ] `run(cfg)` entry point
- [ ] WiFi before camera
- [ ] `gc.collect()` around captures
- [ ] SD save before network delivery
- [ ] `finally:` block releases camera, SD, WiFi, LED
- [ ] All config reads have defaults
- [ ] Registered in launcher
- [ ] No `deinit()`+`init()` cycles
- [ ] Tested on hardware with serial log
