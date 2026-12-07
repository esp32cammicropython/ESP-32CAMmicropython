# Known Issues & Limitations

This project was built against the **lemariva/micropython-camera-driver** firmware (specifically `v1.18-74-gfeeeb5ea3`). Many of the issues below are firmware-level quirks, not bugs in this codebase. The workarounds are documented here so you understand the trade-offs.

---

## Firmware Quirks (Workarounds Implemented)

These are properties of the lemariva firmware. The code already works around every one of them. **Do not remove these workarounds.**

| Quirk | Symptom if ignored | Workaround in code |
|---|---|---|
| `esp32.RTC` is absent | `AttributeError` in `boot.py` | `boot.py` is intentionally minimal. |
| `umqtt` is not bundled | `no module named 'umqtt'` | Custom raw-socket MQTT v5 client. |
| `camera.init()` rejects kwargs | `extra keyword arguments given` | Use positional `camera.init(0)` + setters. |
| `deinit()` → `init()` locks SCCB | `Detected camera not supported` | Never re-init; switch resolution via `framesize()`. |
| Deep-sleep wake corrupts drivers | SD/WiFi failures after wake | Doorbell uses RST; Timelapse uses light sleep. |
| `bytes.decode()` rejects kwargs | `function doesn't take keyword arguments` | Use try/except with positional encoding. |
| `os.statvfs('/sd')` reports 1 MB | Misleading SD size in UI | Log warning once, display "Unknown" in UI. |

---

## Real Bugs & Limitations

### 1. OTA Upload Truncates Large Files
**Severity: High.**  
The HTTP server reads a single 4096-byte buffer. Files larger than ~3.5 KB are silently truncated.  
**Impact:** Uploading `main.py` or library modules via the web UI will corrupt them and break boot.  
**Workaround:** Only use the web OTA for `config.json`. Use Thonny or `mpremote` for all `.py` files.

### 2. SD Card `statvfs` Reports 1 MB
**Severity: Cosmetic.**  
On the lemariva firmware, `os.statvfs('/sd')` often fails to parse the partition table correctly, returning a hardcoded minimum of 256 blocks × 4096 bytes = 1 MB.  
**Impact:** The web UI will display "Unknown" for SD size to prevent misleading percentages. The card still reads/writes perfectly. A warning is logged to the console exactly once per boot.

### 3. NTP Timezone Offset is Not Applied
**Severity: Medium.**  
`ntptime.settime()` sets the RTC to UTC. The configured `timezone_offset` is logged but not applied to the system clock.  
**Impact:** Filenames and log timestamps will be in UTC.  
**Workaround:** Convert timestamps on the receiving end, or apply a manual RTC offset in `ntp.py`.

### 4. Settings Page Overwrites Config
**Severity: Medium.**  
`POST /api/settings` writes the posted JSON verbatim. Fields not present in the web form are reset to defaults, and `mqtt.client_id` is randomized on each save.  
**Workaround:** Use `POST /api/config` with dot-notation keys for partial updates, or edit `config.json` directly.

---

## Deliberate Design Trade-offs

- **Single-Threaded HTTP Server:** Streaming blocks all other requests. The web UI closes the stream connection before issuing commands. A threaded server was rejected due to stability risks with camera DMA and SD SPI on the lemariva firmware.
- **Motion Detection compares JPEG bytes:** Decoding to pixels requires more RAM than available. The watchdog sums absolute differences of compressed 96×96 bytes. It is a proxy metric and can be triggered by global exposure shifts.
- **Battery Percentage is Linear:** LiPo discharge is non-linear. The reported percentage is a straight-line interpolation. Treat it as indicative, not a precise fuel gauge.
- **Doorbell uses RST button:** GPIO 14 is the SD clock. Deep-sleep wake on the lemariva firmware corrupts WiFi/SD drivers. RST produces a clean boot every time.
