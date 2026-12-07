"""
Board abstraction for ESP32-CAM variants.

Defines pin maps and capabilities for different ESP32-CAM boards.
Provides auto-detection and explicit variant selection.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import machine
from .log import get_logger

log = get_logger("board")


# Variant definitions
VARIANTS = {
    "ai_thinker": {
        "name": "AI-Thinker ESP32-CAM",
        "camera": {
            "pin_pwdn": 32,
            "pin_reset": -1,  # not connected
            "pin_xclk": 0,
            "pin_sccb_sda": 26,
            "pin_sccb_scl": 27,
            "pin_d7": 35,
            "pin_d6": 34,
            "pin_d5": 39,
            "pin_d4": 36,
            "pin_d3": 21,
            "pin_d2": 19,
            "pin_d1": 18,
            "pin_d0": 5,
            "pin_vsync": 25,
            "pin_href": 23,
            "pin_pclk": 22,
            "xclk_freq_hz": 20000000,
            "ledc_channel": 1,
            "timer_channel": 1,
            "grab_mode": "when_empty",
        },
        "led": {
            "gpio": 4,
            "active_low": False,
        },
        "sd": {
            "cs": 5,
            "mosi": 13,
            "miso": 2,
            "clk": 14,
        },
        "available_gpios": [3, 12, 13, 15, 16, 17],
        "features": {
            "psram": True,
            "sd_card": True,
            "white_led": True,
            "flash_led": False,
        },
    },
    "esp32_cam_mb": {
        "name": "ESP32-CAM-MB (USB board)",
        "camera": {
            "pin_pwdn": 32,
            "pin_reset": -1,
            "pin_xclk": 0,
            "pin_sccb_sda": 26,
            "pin_sccb_scl": 27,
            "pin_d7": 35,
            "pin_d6": 34,
            "pin_d5": 39,
            "pin_d4": 36,
            "pin_d3": 21,
            "pin_d2": 19,
            "pin_d1": 18,
            "pin_d0": 5,
            "pin_vsync": 25,
            "pin_href": 23,
            "pin_pclk": 22,
            "xclk_freq_hz": 20000000,
            "ledc_channel": 1,
            "timer_channel": 1,
            "grab_mode": "when_empty",
        },
        "led": {
            "gpio": 4,
            "active_low": False,
        },
        "sd": {
            "cs": 5,
            "mosi": 13,
            "miso": 2,
            "clk": 14,
        },
        "available_gpios": [3, 12, 13, 15, 16, 17],
        "features": {
            "psram": True,
            "sd_card": True,
            "white_led": True,
            "flash_led": False,
        },
    },
    "m5stack_timer": {
        "name": "M5Stack Timer Camera",
        "camera": {
            "pin_pwdn": -1,
            "pin_reset": 15,
            "pin_xclk": 27,
            "pin_sccb_sda": 25,
            "pin_sccb_scl": 23,
            "pin_d7": 19,
            "pin_d6": 36,
            "pin_d5": 18,
            "pin_d4": 39,
            "pin_d3": 5,
            "pin_d2": 34,
            "pin_d1": 35,
            "pin_d0": 32,
            "pin_vsync": 22,
            "pin_href": 26,
            "pin_pclk": 21,
            "xclk_freq_hz": 20000000,
            "ledc_channel": 1,
            "timer_channel": 1,
            "grab_mode": "when_empty",
        },
        "led": {
            "gpio": 2,
            "active_low": False,
        },
        "sd": None,
        "available_gpios": [13, 14],
        "features": {
            "psram": True,
            "sd_card": False,
            "white_led": True,
            "flash_led": False,
            "battery": True,
        },
    },
    "esp_eye": {
        "name": "ESP-EYE",
        "camera": {
            "pin_pwdn": -1,
            "pin_reset": -1,
            "pin_xclk": 4,
            "pin_sccb_sda": 18,
            "pin_sccb_scl": 23,
            "pin_d7": 36,
            "pin_d6": 37,
            "pin_d5": 38,
            "pin_d4": 39,
            "pin_d3": 35,
            "pin_d2": 14,
            "pin_d1": 13,
            "pin_d0": 34,
            "pin_vsync": 5,
            "pin_href": 27,
            "pin_pclk": 25,
            "xclk_freq_hz": 20000000,
            "ledc_channel": 1,
            "timer_channel": 1,
            "grab_mode": "when_empty",
        },
        "led": {
            "gpio": None,
            "active_low": False,
        },
        "sd": None,
        "available_gpios": [15, 16, 17, 19, 21],
        "features": {
            "psram": True,
            "sd_card": False,
            "white_led": False,
            "flash_led": False,
            "mic": True,
        },
    },
}


class BoardError(Exception):
    """Board configuration error."""
    pass


class Board:
    """
    Board abstraction for ESP32-CAM variants.
    
    Usage:
        # Explicit selection
        board = Board("ai_thinker")
        
        # Auto-detect
        board = Board()
        
        # Query configuration
        cam_pins = board.get_camera_pins()
        led_gpio = board.get_led_gpio()
    """
    
    def __init__(self, variant=None):
        """
        Initialize board.
        
        Args:
            variant: Variant name (e.g., "ai_thinker") or None for auto-detect
        """
        if variant:
            self.variant = variant
            if variant not in VARIANTS:
                raise BoardError("Unknown variant: %s" % variant)
            self._config = VARIANTS[variant]
            log.info("Board variant: %s", self._config["name"])
        else:
            self.variant = self._auto_detect()
            self._config = VARIANTS[self.variant]
            log.info("Auto-detected board: %s", self._config["name"])
    
    def _auto_detect(self):
        """
        Attempt to auto-detect board variant.
        
        Strategy:
        1. Check PSRAM presence
        2. Try camera init with different configs
        3. Fall back to ai_thinker (most common)
        
        Returns:
            Variant name
        """
        log.info("Attempting auto-detection...")
        
        # Check PSRAM
        try:
            import esp
            psram_size = esp.flash_size()
            has_psram = psram_size > 4 * 1024 * 1024  # >4MB suggests PSRAM
            log.debug("PSRAM detected: %s", has_psram)
        except Exception:
            has_psram = False
            log.debug("PSRAM detection failed")
        
        # For now, default to ai_thinker
        # Future: try camera init with different configs
        if has_psram:
            log.info("PSRAM detected, defaulting to ai_thinker")
            return "ai_thinker"
        else:
            log.warning("No PSRAM detected, defaulting to ai_thinker")
            return "ai_thinker"
    
    def get_camera_pins(self):
        """Get camera pin configuration."""
        return self._config["camera"].copy()
    
    def get_led_config(self):
        """Get LED configuration."""
        return self._config["led"].copy()
    
    def get_led_gpio(self):
        """Get LED GPIO number (or None if no LED)."""
        return self._config["led"]["gpio"]
    
    def get_sd_config(self):
        """Get SD card configuration (or None if not supported)."""
        sd = self._config.get("sd")
        return sd.copy() if sd else None
    
    def get_available_gpios(self):
        """Get list of available GPIOs for user scenarios."""
        return self._config["available_gpios"].copy()
    
    def has_feature(self, feature):
        """Check if board has a specific feature."""
        return self._config["features"].get(feature, False)
    
    def has_psram(self):
        """Check if board has PSRAM."""
        return self.has_feature("psram")
    
    def has_sd_card(self):
        """Check if board supports SD card."""
        return self.has_feature("sd_card")
    
    def has_white_led(self):
        """Check if board has white LED."""
        return self.has_feature("white_led")
    
    def get_name(self):
        """Get human-readable board name."""
        return self._config["name"]
    
    def get_variant(self):
        """Get variant name."""
        return self.variant
    
    def list_variants(self):
        """List all available variants."""
        return list(VARIANTS.keys())