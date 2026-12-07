# Troubleshooting Guide

Symptom → Likely Cause → Fix. Always check [KNOWN_ISSUES.md](KNOWN_ISSUES.md) first.

---

## Boot & Crashes

### `AttributeError: 'module' object has no attribute 'RTC'`
**Cause:** An outdated `boot.py` is trying to use `esp32.RTC`, which the lemariva firmware lacks.  
**Fix:** Replace `boot.py` with the current minimal version (just a docstring).

### Device boot-loops or crashes on WiFi connect
**Cause:** Power brownout, dirty deep-sleep wake state, or camera initialized before WiFi.  
**Fix:** 
1. Ensure a robust 5V/2A power supply.
2. Press **RST** for a clean boot (do not rely on deep-sleep wake).
3. Verify `main.py` initializes WiFi *before* the camera.

### `Unknown app mode 'X'; falling back to streamer`
**Cause:** The mode in `config.json` is not registered in `main.py::_load_app()`.  
**Fix:** Add the `elif` branch in `main.py` and ensure the module exists in `/apps/`.

---

## Camera

### `extra keyword arguments given` on camera init
**Cause:** The lemariva camera driver rejects kwargs.  
**Fix:** Use `camera.init(0)` followed by `camera.framesize(...)` and `camera.quality(...)`.

### `SCCB_Write Failed` / `Detected camera not supported`
**Cause:** The code attempted to `camera.deinit()` and then `camera.init()`, locking the I²C bus.  
**Fix:** Never re-initialize the camera. Switch resolutions dynamically using `camera.framesize()`. Recover by pressing RST.

### Snapshots are tiny (~2 KB) at high resolutions
**Cause:** The sensor hasn't settled after a resolution change.  
**Fix:** Increase the settle delay (`time.sleep_ms(800)`) after calling `framesize()` and discard the first frame.

### `no module named 'camera'`
**Cause:** **Wrong firmware flashed.** Standard MicroPython does not include the camera module.  
**Fix:** Flash the [lemariva/micropython-camera-driver](https://github.com/lemariva/micropython-camera-driver) firmware. See [INSTALL.md](INSTALL.md#2-flash-micropython).

---

## WiFi & Network

### STA connection timeout
**Cause:** 5GHz network, weak signal, or dirty wake state.  
**Fix:** Ensure the router is 2.4GHz. Check credentials. Press RST for a clean boot. The framework now waits up to 25 seconds for handshake completion.

### Can't reach the web UI
**Cause:** Wrong IP, or device fell back to AP mode.  
**Fix:** Check the serial console for the IP. If it says `AP started`, connect your device to the `ESP32CAM-Stream` WiFi network and browse to `192.168.4.1`.

---

## SD Card

### `Failed to mount SD card`
**Cause:** Card is exFAT, inserted after power-on, or a dirty wake state.  
**Fix:** Format as FAT32. Insert *before* powering on. Press RST.

### Web UI shows SD Size as "Unknown"
**Cause:** Known `os.statvfs` firmware quirk on the lemariva build (see [KNOWN_ISSUES](KNOWN_ISSUES.md#2-sd-card-statvfs-reports-1-mb)).  
**Fix:** None required. The card is mounting and saving files correctly. The UI gracefully hides the broken metric.

---

## Web UI

### Snapshot button works once, then does nothing
**Cause:** The single-threaded server is blocked by the open MJPEG stream.  
**Fix:** Use the provided `/stream` page, which programmatically closes the stream, requests the snapshot, and reopens the stream.

### OTA upload "succeeded" but device won't boot
**Cause:** The file was larger than 4KB and was truncated.  
**Fix:** Recover via USB serial. **Never** OTA upload `main.py` or library modules. Use Thonny.

---

## MQTT

### Connects, but no image arrives (JSON does)
**Cause:** Maximum Packet Size wasn't negotiated, so the broker dropped the large binary payload.  
**Fix:** Ensure you are using the latest `mqtt.py`, which negotiates packet size and uses a safe `_send_all()` loop.

### Image arrives but shows as Base64 text
**Cause:** MQTT client display setting.  
**Fix:** Switch the payload view to "Image" or "Render as Image" in your client (e.g., MQTT Explorer), or use an Android client like MyMQTT.

### `no module named 'umqtt'`
**Cause:** Using an old `mqtt.py` that imports `umqtt`, which the lemariva firmware strips.  
**Fix:** Replace with the current raw-socket MQTT v5 client.
