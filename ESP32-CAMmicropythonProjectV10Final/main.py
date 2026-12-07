"""
ESP32-CAM Suite Launcher.

Reads config and dispatches to the selected app.
On app crash: falls back to AP-mode streamer in the same boot (no reset loop).

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import gc
from esp32cam import Config, get_logger

log = get_logger("launcher")


def _config_file_exists():
    import os
    for p in ("/sd/config.json", "/config.json"):
        try:
            os.stat(p)
            return True
        except OSError:
            pass
    return False


def _load_app(mode):
    if mode == "streamer":
        from apps import streamer_app
        return streamer_app
    elif mode == "doorbell":
        from apps import doorbell_app
        return doorbell_app
    elif mode == "tank_monitor":
        from apps import tank_app
        return tank_app
    elif mode == "motion":
        from apps import motion_app
        return motion_app
    elif mode == "timelapse":
        from apps import timelapse_app
        return timelapse_app
    elif mode == "setup":
        try:
            from apps import setup_app
            return setup_app
        except ImportError:
            log.error("Setup Wizard not installed; falling back to streamer")
            from apps import streamer_app
            return streamer_app
    else:
        log.error("Unknown app mode '%s'; falling back to streamer", mode)
        from apps import streamer_app
        return streamer_app


def main():
    log.info("=== ESP32-CAM Suite Launcher ===")

    cfg = Config()
    cfg.load()

    mode = cfg.get("app.mode", "streamer")

    if not _config_file_exists():
        log.info("No config file found -> entering Setup Wizard")
        mode = "setup"
    elif mode != "setup":
        ssid = cfg.get("wifi.sta.ssid")
        if not ssid and mode in ("doorbell", "tank_monitor"):
            log.warning("Mode '%s' needs WiFi credentials -> Setup Wizard", mode)
            mode = "setup"

    log.info("Launching app: %s", mode)
    gc.collect()

    try:
        app = _load_app(mode)
        app.run(cfg)
    except Exception as e:
        log.critical("App crashed (%s) -> safe mode AP streamer", e)
        try:
            cfg.set("wifi.mode", "ap")
            from apps import streamer_app
            streamer_app.run(cfg)
        except Exception as e2:
            log.critical("Safe mode also failed (%s); dropping to REPL", e2)


if __name__ == "__main__":
    main()