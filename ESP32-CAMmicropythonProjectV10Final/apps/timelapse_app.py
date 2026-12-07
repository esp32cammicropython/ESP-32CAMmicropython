"""
ESP32-CAM Timelapse / Intervalometer Application.

Captures an image at a set interval, saves it to the SD card, 
and sends notifications via Webhook/MQTT. 
Uses a stable sleep loop to avoid deep-sleep wake bugs on this firmware.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import machine
import time
import gc
import camera
from esp32cam import get_logger
from esp32cam.board import Board
from esp32cam.led import LED
from esp32cam.wifi import WiFiManager
from esp32cam.utils import image_to_base64, send_webhook_json
from esp32cam.sd import SDManager
from esp32cam.mqtt import MQTTManager

# Make HA Discovery optional
try:
    from esp32cam.ha_discovery import HADiscovery
    HA_AVAILABLE = True
except ImportError:
    HA_AVAILABLE = False

log = get_logger("timelapse")

DEFAULT_INTERVAL = 300 # 5 minutes in seconds


def run(cfg):
    log.info("=== Timelapse App Starting ===")
    
    board = Board(cfg.get("board.variant", "ai_thinker"))
    led = LED(board)
    
    # --- 1. Connect to WiFi ---
    log.info("Connecting to WiFi...")
    wifi = WiFiManager()
    connected = False
    ssid = cfg.get("wifi.sta.ssid")
    password = cfg.get("wifi.sta.password")
    if ssid and password:
        gc.collect()
        connected = wifi.start_sta(ssid, password, hostname="timelapse-cam", timeout=15, 
                                   sync_ntp=True, ntp_offset=cfg.get("ntp.timezone_offset", 0))
    else:
        log.warning("No WiFi credentials configured")

    # --- 2. Setup MQTT & HA Discovery (Optional) ---
    mqtt = None
    if connected and cfg.get("mqtt.enabled", False):
        try:
            mqtt = MQTTManager(cfg)
            if mqtt.connect():
                if HA_AVAILABLE:
                    ha = HADiscovery(mqtt, cfg)
                    ha.publish_camera_discovery()
                else:
                    log.info("HA Discovery skipped (module not installed)")
        except Exception as e:
            log.error("MQTT setup failed: %s", e)

    # --- 3. Initialize Camera ---
    log.info("Initializing camera for timelapse...")
    try:
        camera.init(0)
        hi_res = cfg.get("camera.frame_size", "SVGA")
        size_map = {
            "VGA": camera.FRAME_VGA,
            "SVGA": camera.FRAME_SVGA,
            "XGA": camera.FRAME_XGA,
            "HD": camera.FRAME_HD,
        }
        camera.framesize(size_map.get(hi_res, camera.FRAME_SVGA))
        camera.quality(cfg.get("camera.quality", 12))
    except Exception as e:
        log.error("Camera init failed: %s", e)
        return

    interval = cfg.get("timelapse.interval_seconds", DEFAULT_INTERVAL)
    log.info("Timelapse ready. Capturing every %d seconds.", interval)

    # --- 4. Main Loop ---
    while True:
        try:
            log.info("Capturing timelapse frame...")
            if led.is_available():
                led.flash(100)
                
            gc.collect()
            jpeg = camera.capture()
            
            if not jpeg:
                log.error("Capture failed, retrying in %d seconds...", interval)
                time.sleep(interval)
                continue
                
            log.info("Captured %d bytes", len(jpeg))
            
            # Save to SD
            if cfg.get("sd.enabled", True):
                try:
                    sd = SDManager()
                    if sd.mount():
                        sd.save_image(jpeg, prefix="timelapse")
                except Exception as e:
                    log.error("SD save failed: %s", e)
            
            # Send Webhook
            if connected and cfg.get("webhook.enabled"):
                url = cfg.get("webhook.url")
                if url:
                    b64 = image_to_base64(jpeg)
                    if b64:
                        send_webhook_json(url, {
                            "device": "esp32cam-timelapse",
                            "event": "timelapse_frame",
                            "timestamp": time.time(),
                            "image_base64": b64
                        }, timeout=10)
                    del b64
                    gc.collect()
            
            # Send MQTT
            if mqtt and mqtt.connected:
                try:
                    mqtt.publish_image("image", jpeg)
                except Exception as e:
                    log.error("MQTT publish failed: %s", e)
                    
            del jpeg
            gc.collect()
            
            log.info("Sleeping for %d seconds until next frame...", interval)
            time.sleep(interval)
            
        except Exception as e:
            log.error("Timelapse loop error: %s", e)
            time.sleep(10)
            gc.collect()