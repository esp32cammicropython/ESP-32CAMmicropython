# ESP-32CAMmicropython
ESP-32 CAM Micropython project. Uses micropython to provide a ESP32-CAM suite with several app options allowing for code reusability and expadability.

## First-Time Setup

1. Upload all files from `ESP32-CAMmicropythonProjectV10Final/` to your ESP32-CAM
2. Edit `/config.json` with your WiFi credentials (or delete it to use the Setup Wizard)
3. Reboot the device
   You can also edit the config.json directly to your preference.
# ESP32-CAM Suite

**A modular, resilient MicroPython framework for classic ESP32-CAM boards.**

The classic ESP32-CAM is a powerful, cheap piece of hardware, but developing for it in MicroPython is notoriously fragile. Missing modules, camera driver lockups, deep-sleep wake corruption, and memory constraints turn simple projects into debugging nightmares.

**ESP32-CAM Suite** solves this. It is not just a collection of scripts; it is a complete application framework. It provides a permanent bootloader, five interchangeable application modes, a responsive web UI, and architectural workarounds for every known firmware quirk.

> **Status:** Production-ready. Heavily tested on AI-Thinker ESP32-CAM.

---

## ⚠️ FIRMWARE REQUIREMENTS — READ THIS FIRST

**This project requires a camera-capable MicroPython firmware.** The official MicroPython ESP32 build does **not** include the `camera` module and will not work with this project.

### Tested & Supported Firmware

This project was developed, tested, and validated against the following firmware:

> **🔧 [lemariva/micropython-camera-driver](https://github.com/lemariva/micropython-camera-driver)**
> 
> Specifically: `MicroPython v1.18-74-gfeeeb5ea3 on 2022-02-02; ESP32-cam module (i2s) with ESP32`

This is the **only firmware we guarantee compatibility with**. All workarounds, pin mappings, and architectural decisions in this project are based on the behavior of this specific build.

### Why This Firmware?

The lemariva build is the most actively maintained MicroPython fork that includes native camera support for the classic ESP32 (non-S3). It provides:
- The `camera` module with full sensor control
- PSRAM support for higher resolutions
- Stable SPI SD card access
- The specific quirks (and strengths) this project works around

### Other Camera Firmwares

Other firmwares exist (e.g., the obsolete `loboris/MicroPython_ESP32_psRAM_LoBo` from 2018, or M5Stack-specific builds), but:
- **loboris** is based on MicroPython v1.9 and is no longer maintained — **do not use it**.
- **M5Stack builds** are tied to M5Stack hardware and require significant porting.
- **Future firmwares** may resolve some of the quirks documented in [KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md), which would allow simplifying this codebase.

### How to Flash

See the detailed [Installation Guide](docs/INSTALL.md#2-flash-micropython) for step-by-step instructions. The short version:

```bash
esptool.py --chip esp32 --port /dev/ttyUSB0 erase_flash
esptool.py --chip esp32 --port /dev/ttyUSB0 --baud 460800 \
  write_flash -z 0x1000 micropython_camera.bin
```

Download the latest `.bin` file from the [lemariva releases page](https://github.com/lemariva/micropython-camera-driver/releases).

---

## 🌟 Key Features

### 5 Interchangeable Application Modes
Select your use case in `config.json` or via the web UI. No code changes required.
1. **Streamer:** Always-on MJPEG live stream with a full web control panel.
2. **Doorbell:** One capture per boot, then deep sleep. The RST button acts as the "ring".
3. **Motion:** Software-based pixel-difference detection. Switches to high-res only when movement is detected.
4. **Timelapse:** Intervalometer capturing frames at configurable intervals.
5. **Tank Monitor:** Periodic visual checks with optional HC-SR04 ultrasonic distance sensing.

### Robust Infrastructure
- **Crash-Safe Launcher:** If an app fails, the device automatically falls back to an Access Point (AP) mode streamer *in the same boot*. No more bricked devices or reset loops.
- **Local-First Storage:** Every capture is saved to the microSD card *before* attempting network delivery. If WiFi drops, your data is safe.
- **Dependency-Free MQTT v5:** A custom raw-socket MQTT client that publishes JSON telemetry and **raw binary JPEGs** (with `Content-Type` headers), bypassing the missing `umqtt` module in camera firmwares.
- **Web-Based Management:** Live diagnostics (RAM, SD space, uptime), OTA file uploads, remote reboot, and a comprehensive settings editor.
- **NTP Time Sync:** Real timestamps for filenames, logs, and payloads.
- **Battery Monitoring:** ADC-based voltage and percentage tracking with a live web indicator.
- **Captive Portal Setup:** A factory-fresh device can be configured entirely from a smartphone.

---

## 🚀 Quick Start

### 1. Flash the Required Firmware
Download the camera-capable MicroPython from [lemariva/micropython-camera-driver](https://github.com/lemariva/micropython-camera-driver) and flash it to your ESP32-CAM. See [Installation Guide](docs/INSTALL.md) for details.

### 2. Upload the Project
Using [Thonny](https://thonny.org/) or `mpremote`, copy the repository contents to the device:
- `/boot.py` and `/main.py` to the root directory.
- The entire `/lib/esp32cam/` folder to `/lib/esp32cam/`.
- The entire `/apps/` folder to `/apps/`.

### 3. Configure
Edit `/config.json` with your WiFi credentials, or delete it entirely to trigger the **Setup Wizard** captive portal on first boot.

### 4. Boot and Connect
Insert a FAT32 microSD card and press **RST**. Watch the serial console for the IP address, then open `http://<device-ip>/` in your browser.

---

## 📚 Documentation

Comprehensive guides are available in the `docs/` directory:

| Document | Purpose |
|---|---|
| [INSTALL.md](docs/INSTALL.md) | Step-by-step flashing, wiring, and first-boot guide. |
| [CONFIGURATION.md](docs/CONFIGURATION.md) | Complete reference for every `config.json` key and default. |
| [HARDWARE.md](docs/HARDWARE.md) | Pinouts, battery voltage divider wiring, and power recommendations. |
| [API.md](docs/API.md) | HTTP endpoints, MQTT topics, and payload schemas for integrations. |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Module map, memory discipline, and how to write a new app. |
| [KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) | **Read this.** Honest accounting of firmware quirks and design trade-offs. |
| [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Symptom → cause → fix reference table. |

---

## ⚠️ Important Design Choices

1. **The Doorbell uses the RST button.** GPIO 14 is the SD card clock. Using it as a wake pin causes intermittent SD corruption. Pressing RST guarantees a clean, reliable boot every time.
2. **No Camera Re-initialization.** Calling `camera.deinit()` followed by `camera.init()` locks the I²C bus on the lemariva firmware. The Motion app dynamically switches resolution using `camera.framesize()` instead.
3. **Single-Threaded HTTP Server.** The `/mjpeg` stream blocks the server. The web UI gracefully closes the stream connection before requesting a snapshot, then reopens it. Custom integrations must do the same.
4. **OTA Upload Limits.** The web OTA uploader is for small files (like `config.json`). It truncates files larger than ~4KB. **Never** OTA upload `main.py` or library modules; use Thonny/`mpremote` for code.

---

## 🛡️ Security Notice

This project is designed for **trusted local networks**. 
- The web UI has **no authentication**. 
- The Setup Wizard AP is open by default.
- Using public MQTT brokers (like `test.mosquitto.org`) exposes your images to anyone subscribing to your topic.

For production use: use a local MQTT broker with credentials, place the device behind a VPN/reverse proxy, and set a password on the Setup AP.

---

## 🤝 Contributing

Contributions are highly welcome, especially:
- Testing on newer MicroPython camera builds to retire legacy workarounds.
- Fixing the OTA multipart parser to handle large files safely.
- Adding support for new board variants (e.g., M5Stack, ESP32-S3).

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for coding standards and the mandatory "Ground Rules" that keep this project stable.

---

## 🙏 Acknowledgments

This project stands on the shoulders of giants. We want to explicitly acknowledge:

### Primary Firmware Dependency
**[lemariva/micropython-camera-driver](https://github.com/lemariva/micropython-camera-driver)**  
This project would not exist without Mauro Rinaldi's (lemariva) incredible work maintaining the only actively-supported MicroPython fork with native camera support for the classic ESP32. His firmware provides the foundation upon which every feature in this suite is built. If you use this project, please star his repository and consider supporting his work.

### Hardware
- **AI-Thinker** for the ESP32-CAM module design.
- **Espressif** for the ESP32 chip and ESP-IDF.

### Community
- The **MicroPython** project and community.
- The **ESP32-CAM** maker community whose shared experiences and troubleshooting informed many of the workarounds in this codebase.

### Development
This project was developed iteratively on real hardware, with every design decision driven by an actual failure encountered during testing. Those scars are documented in [KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) so you don't have to repeat them.

---

## 📜 License

Copyright (C) 2026 ESP32-CAM Suite Contributors  
Licensed under the **GNU General Public License v3.0 or later** (GPL-3.0-or-later).  
See the [LICENSE](LICENSE) file for details.
