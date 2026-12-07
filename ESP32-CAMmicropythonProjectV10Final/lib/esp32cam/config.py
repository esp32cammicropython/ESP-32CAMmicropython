"""
Configuration management for ESP32-CAM Suite.

Loads JSON config from flash or SD, merges with defaults, validates.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import json
import os
from .log import get_logger

log = get_logger("config")


def _file_exists(path):
    """Check if a file exists (MicroPython-compatible)."""
    try:
        os.stat(path)
        return True
    except OSError:
        return False


# Default configuration
DEFAULTS = {
    "board": {
        "variant": "ai_thinker",
        "psram": True,
    },
    "wifi": {
        "mode": "sta",
        "sta": {
            "ssid": "",
            "password": "",
            "hostname": "esp32cam",
            "reconnect": True,
            "reconnect_interval": 5,
        },
        "ap": {
            "ssid": "ESP32-CAM-Setup",
            "password": "",
            "channel": 1,
        },
    },
    "camera": {
        "frame_size": "SVGA",
        "quality": 12,
        "brightness": 0,
        "contrast": 0,
        "saturation": 0,
        "special_effect": 0,
        "whitebal": True,
        "awb_gain": True,
        "wb_mode": 0,
        "aec2": True,
        "aed_value": 0,
        "agc_gain": 0,
        "gainceiling": 0,
        "bpc": True,
        "wpc": True,
        "raw_gma": True,
        "lenc": True,
        "hmirror": False,
        "vflip": False,
        "dcw": True,
        "colorbar": False,
    },
    "led": {
        "enabled": True,
        "gpio": 4,
        "flash_on_capture": False,
    },
    "httpd": {
        "enabled": True,
        "port": 80,
        "stream_enabled": True,
        "api_enabled": True,
    },
    "mqtt": {
        "enabled": False,
        "broker": "",
        "port": 1883,
        "client_id": "",
        "user": "",
        "password": "",
        "topic_prefix": "esp32cam",
        "keepalive": 60,
    },
    "webhook": {
        "enabled": False,
        "url": "",
        "method": "POST",
        "headers": {},
        "timeout": 10,
    },
    "sd": {
        "enabled": False,
        "cs_gpio": 5,
        "mount_point": "/sd",
    },
    "power": {
        "deep_sleep": False,
        "wake_gpio": None,
        "wake_level": 0,
        "sleep_after_seconds": 0,
    },
    "ota": {
        "enabled": False,
        "url": "",
        "check_interval": 3600,
    },
}


class ConfigError(Exception):
    """Configuration error."""
    pass


class Config:
    """
    Configuration manager.
    
    Loads config from JSON file, merges with defaults, provides access.
    
    Usage:
        cfg = Config()
        cfg.load("/config.json")
        ssid = cfg.get("wifi.sta.ssid")
        cfg.set("wifi.sta.ssid", "MyNetwork")
        cfg.save()
    """
    
    def __init__(self):
        self._data = {}
        self._filepath = None
    
    def load(self, filepath=None):
        """
        Load configuration from JSON file.
        
        If filepath is None, tries:
        1. /sd/config.json (if SD is mounted)
        2. /config.json (flash)
        
        If no file exists, uses defaults.
        """
        if filepath:
            self._filepath = filepath
        else:
            # Auto-detect
            if _file_exists("/sd/config.json"):
                self._filepath = "/sd/config.json"
            elif _file_exists("/config.json"):
                self._filepath = "/config.json"
            else:
                log.info("No config file found, using defaults")
                self._data = _deep_copy(DEFAULTS)
                return
        
        log.info("Loading config from %s", self._filepath)
        
        try:
            with open(self._filepath, "r") as f:
                user_config = json.load(f)
        except Exception as e:
            log.error("Failed to load config: %s", e)
            log.info("Using defaults")
            self._data = _deep_copy(DEFAULTS)
            return
        
        # Merge user config over defaults
        self._data = _deep_merge(_deep_copy(DEFAULTS), user_config)
        
        # Validate
        self._validate()
        
        log.info("Config loaded successfully")
    
    def save(self, filepath=None):
        """Save current configuration to JSON file."""
        path = filepath or self._filepath
        if not path:
            raise ConfigError("No filepath specified")
        
        try:
            with open(path, "w") as f:
                json.dump(self._data, f)
            log.info("Config saved to %s", path)
        except Exception as e:
            log.error("Failed to save config: %s", e)
            raise ConfigError("Save failed: %s" % e)
    
    def get(self, key, default=None):
        """
        Get config value by dot-notation key.
        
        Example: cfg.get("wifi.sta.ssid")
        """
        keys = key.split(".")
        value = self._data
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key, value):
        """
        Set config value by dot-notation key.
        
        Example: cfg.set("wifi.sta.ssid", "MyNetwork")
        """
        keys = key.split(".")
        data = self._data
        
        for k in keys[:-1]:
            if k not in data:
                data[k] = {}
            data = data[k]
        
        data[keys[-1]] = value
    
    def as_dict(self):
        """Return config as dictionary."""
        return _deep_copy(self._data)
    
    def _validate(self):
        """Validate configuration."""
        # WiFi mode
        mode = self.get("wifi.mode")
        if mode not in ("sta", "ap", "mixed"):
            raise ConfigError("wifi.mode must be 'sta', 'ap', or 'mixed'")
        
        # STA mode requires SSID
        if mode in ("sta", "mixed"):
            ssid = self.get("wifi.sta.ssid")
            if not ssid:
                log.warning("wifi.sta.ssid is empty")
        
        # Camera quality range
        quality = self.get("camera.quality")
        if not (1 <= quality <= 63):
            raise ConfigError("camera.quality must be 1-63")
        
        # LED GPIO
        led_gpio = self.get("led.gpio")
        if led_gpio is not None and not (0 <= led_gpio <= 39):
            raise ConfigError("led.gpio must be 0-39")
        
        # HTTP port
        port = self.get("httpd.port")
        if not (1 <= port <= 65535):
            raise ConfigError("httpd.port must be 1-65535")


def _deep_merge(base, override):
    """Deep merge override into base."""
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def _deep_copy(obj):
    """Deep copy a dict/list structure."""
    if isinstance(obj, dict):
        return {k: _deep_copy(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_deep_copy(item) for item in obj]
    else:
        return obj


# Singleton instance
_config = None


def get_config():
    """Get the global config instance."""
    global _config
    if _config is None:
        _config = Config()
    return _config