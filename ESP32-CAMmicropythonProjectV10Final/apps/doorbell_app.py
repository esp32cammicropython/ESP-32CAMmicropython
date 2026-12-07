"""
ESP32-CAM Smart Doorbell Application (reset-button trigger).

Runs on every clean boot: capture -> SD backup -> Webhook/MQTT -> deep sleep.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import machine
import time
import gc
from esp32cam import get_logger
from esp32cam.board import Board
from esp32cam.camera import Camera
from esp32cam.led import LED
from esp32cam.wifi import WiFiManager
from esp32cam.utils import image_to_base64, send_webhook_json
from esp32cam.sd import SDManager
from esp32cam.mqtt import MQTTManager

log = get_logger("doorbell")


def _sleep_until_next_ring(cfg):
    wake_gpio = cfg.get("doorbell.wake_gpio", None)
    if wake_gpio is not None:
        try:
            import esp32
            pin = machine.Pin(int(wake_gpio), machine.Pin.IN, machine.Pin.PULL_UP)
            start = time.ticks_ms()
            while pin.value() == 0:
                if time.ticks_diff(time.ticks_ms(), start) > 10000:
                    break
                time.sleep_ms(50)
            time.sleep_ms(200)
            esp32.wake_on_ext0(pin=pin, level=esp32.WAKEUP_ALL_LOW)
            log.info("Wake pin GPIO%d armed", wake_gpio)
        except Exception as e:
            log.error("Wake pin config failed (%s); sleeping until RST", e)
    else:
        log.info("Sleeping. Press RST (or EN button) to ring again.")
    machine.deepsleep()


def run(cfg):
    log.info("=== Smart Doorbell Ring ===")

    board = Board(cfg.get("board.variant", "ai_thinker"))
    led = LED(board)
    if led.is_available():
        led.blink(times=3, on_ms=150, off_ms=150)

    log.info("Performing camera hardware reset...")
    try:
        pwdn = machine.Pin(32, machine.Pin.OUT)
        pwdn.value(1)
        time.sleep_ms(100)
        pwdn.value(0)
        time.sleep_ms(300)
    except Exception as e:
        log.error("Camera hardware reset failed: %s", e)

    log.info("Connecting to WiFi...")
    wifi = WiFiManager()
    connected = False
    ssid = cfg.get("wifi.sta.ssid")
    password = cfg.get("wifi.sta.password")
    if ssid and password:
        gc.collect()
        connected = wifi.start_sta(ssid, password, hostname="doorbell", timeout=10)
    else:
        log.warning("No WiFi credentials configured")

    log.info("Initializing camera...")
    cam = Camera(board)
    try:
        gc.collect()
        cam.init(frame_size=cfg.get("camera.frame_size", "VGA"),
                 quality=cfg.get("camera.quality", 12))
    except Exception as e:
        log.error("Camera init failed: %s", e)
        _sleep_until_next_ring(cfg)
        return

    log.info("Capturing image...")
    jpeg = cam.capture()
    cam.deinit()

    if not jpeg:
        log.error("Capture failed")
        _sleep_until_next_ring(cfg)
        return

    log.info("Captured %d bytes", len(jpeg))

    # 1. Local backup to SD card
    sd = None
    if cfg.get("sd.enabled", True):
        try:
            sd = SDManager(
                mount_point=cfg.get("sd.mount_point", "/sd"),
                gallery_dir=cfg.get("sd.gallery_dir", "/sd/captures"),
            )
            if sd.mount():
                sd.save_image(jpeg, prefix="doorbell")
        except Exception as e:
            log.error("SD backup failed: %s", e)

    # 2. Webhook notification
    if connected and cfg.get("webhook.enabled"):
        url = cfg.get("webhook.url")
        if url:
            log.info("Sending webhook...")
            b64 = image_to_base64(jpeg)
            if b64:
                payload = {
                    "device": "esp32cam-doorbell",
                    "event": "doorbell_ring",
                    "timestamp": time.time(),
                    "image_base64": b64,
                }
                send_webhook_json(url, payload, timeout=10)
            del b64
            gc.collect()

    # 3. MQTT notification (Raw binary image + JSON telemetry)
    mqtt = None
    if connected and cfg.get("mqtt.enabled", False):
        try:
            mqtt = MQTTManager(cfg)
            if mqtt.connect():
                # Publish telemetry
                mqtt.publish_telemetry("event", {
                    "event": "doorbell_ring",
                    "timestamp": time.time()
                })
                # Publish raw image
                mqtt.publish_image("image", jpeg)
        except Exception as e:
            log.error("MQTT failed: %s", e)

    log.info("Going back to deep sleep...")
    wifi.stop()
    led.off()
    if mqtt: mqtt.disconnect()
    if sd: 
        try: sd.unmount()
        except: pass

    del jpeg
    gc.collect()
    _sleep_until_next_ring(cfg)


if __name__ == "__main__":
    from esp32cam import Config
    try:
        _cfg = Config()
        _cfg.load()
        run(_cfg)
    except Exception as e:
        log.critical("Unhandled error: %s", e)
        try: machine.deepsleep(5000)
        except: time.sleep(5)