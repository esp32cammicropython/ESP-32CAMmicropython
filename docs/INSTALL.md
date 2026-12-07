# Installation Guide

## 1. Prerequisites

**Hardware**
- ESP32-CAM (AI-Thinker variant) + MB USB baseboard (recommended)
- 5V / 2A power supply (weak USB ports cause brownouts)
- microSD card, formatted as **FAT32** (insert *before* powering on)
- USB-TTL adapter (if not using an MB baseboard)

**Software**
- [Thonny IDE](https://thonny.org/) or `mpremote` (`pip install mpremote`)
- `esptool` (`pip install esptool`)
- **A camera-capable MicroPython firmware** (see below)

---

## 2. Flash MicroPython ⚠️ CRITICAL STEP

> **🔧 REQUIRED FIRMWARE: [lemariva/micropython-camera-driver](https://github.com/lemariva/micropython-camera-driver)**
> 
> This project **will not work** with standard MicroPython. You must flash a camera-capable build.
> 
> **Tested version:** `MicroPython v1.18-74-gfeeeb5ea3 on 2022-02-02; ESP32-cam module (i2s) with ESP32`
> 
> Download the latest `.bin` from the [lemariva releases page](https://github.com/lemariva/micropython-camera-driver/releases).

### Step-by-Step Flashing

1. **Enter Flash Mode:**
   - **MB baseboard:** Hold the `IO0` button while pressing `RST`, then release both.
   - **USB-TTL:** Jumper **GPIO 0 → GND**, then power on.

2. **Erase the existing firmware:**
   ```bash
   esptool.py --chip esp32 --port /dev/ttyUSB0 erase_flash
   ```
   *(Windows users: replace `/dev/ttyUSB0` with `COM3` or your port number)*

3. **Flash the camera firmware:**
   ```bash
   esptool.py --chip esp32 --port /dev/ttyUSB0 --baud 460800 \
     write_flash -z 0x1000 micropython_camera.bin
   ```

4. **Exit Flash Mode:**
   - Remove the GPIO 0 jumper (if used).
   - Press **RST** to reboot.

5. **Verify the flash:**
   Open a serial terminal at **115200 baud**. You should see:
   ```
   MicroPython v1.18-74-gfeeeb5ea3 on 2022-02-02; ESP32-cam module (i2s) with ESP32
   Type "help()" for more information.
   >>>
   ```

6. **Test the camera module:**
   ```python
   import camera
   print(dir(camera))
   ```
   You should see a list including `init`, `capture`, `deinit`, `framesize`, etc.

### Why This Specific Firmware?

The lemariva build is the only actively-maintained MicroPython fork with native camera support for the classic ESP32. All workarounds in this project (raw-socket MQTT, dynamic resolution switching, RST-button doorbell, etc.) were designed around its specific behavior. See [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for details.

### Other Firmwares

- **Standard MicroPython:** ❌ No `camera` module. Will not work.
- **loboris/MicroPython_ESP32_psRAM_LoBo:** ❌ Obsolete (2018, MicroPython v1.9). Do not use.
- **M5Stack builds:** ⚠️ Tied to M5Stack hardware. Requires significant porting.
- **Future builds:** ✅ May resolve some quirks, allowing code simplification. Test and report!

---

## 3. Upload the Project

### Using Thonny
1. Go to **View → Files** to show the device file browser.
2. On the device, create the folders `/lib` and `/apps`. Inside `/lib`, create `/esp32cam`.
3. Upload all files from your local `lib/esp32cam/` folder into `/lib/esp32cam/`.
4. Upload all files from your local `apps/` folder into `/apps/`.
5. Upload `boot.py`, `main.py`, and `config.json` to the root directory (`/`).

### Using mpremote
```bash
mpremote connect /dev/ttyUSB0 fs mkdir lib/esp32cam
mpremote connect /dev/ttyUSB0 fs mkdir apps
mpremote connect /dev/ttyUSB0 fs cp -r lib/esp32cam :lib/esp32cam
mpremote connect /dev/ttyUSB0 fs cp -r apps :apps
mpremote connect /dev/ttyUSB0 fs cp boot.py main.py config.json :
```

### Verify the Layout
```python
import os
os.listdir('/')
os.listdir('/lib/esp32cam')
os.listdir('/apps')
```

Expected:
```
/            → boot.py, main.py, config.json, lib, apps
/lib/esp32cam → __init__.py, board.py, camera.py, config.py, log.py,
                wifi.py, ntp.py, httpd.py, sd.py, led.py, utils.py,
                mqtt.py, battery.py, diagnostics.py, dns.py
/apps        → __init__.py, streamer_app.py, doorbell_app.py,
                motion_app.py, timelapse_app.py, tank_app.py, setup_app.py
```

---

## 4. Configure & First Boot

### Option A: Edit `config.json`
Update the `wifi.sta.ssid` and `wifi.sta.password` in `/config.json` before uploading. See [CONFIGURATION.md](CONFIGURATION.md) for all options.

### Option B: Setup Wizard (Zero-Config)
Delete or rename `config.json` on the device. On next boot, the device will create an open WiFi network named `ESP32CAM-SETUP`. 
1. Connect your phone to `ESP32CAM-SETUP`.
2. A captive portal should open automatically. If not, browse to `http://192.168.4.1/`.
3. Enter your home WiFi credentials, select an App Mode, and click **Save & Connect**.

### Verify Boot
Insert the microSD card and press **RST**. Expected serial output:
```text
[INFO] [launcher] === ESP32-CAM Suite Launcher ===
[INFO] [wifi] STA connected. IP: 192.168.0.14
[INFO] [ntp] Time synced (UTC).
[INFO] [camera] Camera initialized successfully
[INFO] [streamer]  READY! Open:  http://192.168.0.14/
```
Open that URL in your browser. You should see the Control Panel with live system diagnostics.

---

## 5. Verification Checklist

- [ ] Serial log shows `STA connected` with an IP
- [ ] Control panel loads at that IP
- [ ] System Status shows RAM, SD space, uptime
- [ ] `/stream` shows live video
- [ ] Snapshot button saves to the gallery (repeat 3×)
- [ ] `/gallery` lists and displays images
- [ ] Delete removes an image
- [ ] `/settings` loads current values
- [ ] LED on/off/flash respond
- [ ] Reboot button restarts the device

---

## 6. Updating Later

| What changed | Method |
|---|---|
| `config.json` only | Web OTA upload, or Settings page, or Thonny |
| Any `.py` file | **Thonny or mpremote** — OTA truncates files >4 KB |
| Firmware | esptool, then re-upload everything |

⚠️ Never OTA-upload `main.py` or library modules. See [KNOWN_ISSUES.md](KNOWN_ISSUES.md#1-ota-upload-truncates-large-files).

---

## 7. Common First-Boot Problems

| Symptom | Fix |
|---|---|
| `no module named 'esp32cam'` | Library uploaded to the wrong path — must be `/lib/esp32cam/` |
| `no module named 'camera'` | **Wrong firmware** — flash the lemariva camera build |
| STA timeout | 2.4 GHz only; check credentials and power |
| Camera init failed | Reseat ribbon; ensure WiFi initializes first |
| SD mount failed | FAT32, inserted before power-on |
| Boot loop | Ctrl+C within 2 s of RST, rename `main.py` |

More: [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
