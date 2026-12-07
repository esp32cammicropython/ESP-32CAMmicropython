"""
Battery Voltage Monitor for ESP32-CAM.

Reads battery voltage via ADC pin with configurable voltage divider.
Provides voltage, percentage, and low-battery warnings.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import machine
from .log import get_logger

log = get_logger("battery")


class BatteryMonitor:
    """
    Monitor battery voltage via ADC pin.
    
    Usage:
        batt = BatteryMonitor(cfg)
        if batt.enabled:
            voltage = batt.read_voltage()
            percent = batt.read_percentage()
    """
    
    def __init__(self, cfg):
        self.enabled = cfg.get("battery.enabled", False)
        self.adc = None
        self.divider_ratio = cfg.get("battery.divider_ratio", 2.0)
        self.min_voltage = cfg.get("battery.min_voltage", 3.0)
        self.max_voltage = cfg.get("battery.max_voltage", 4.2)
        self.low_threshold = cfg.get("battery.low_threshold", 20)  # percentage
        
        if self.enabled:
            try:
                pin_num = cfg.get("battery.adc_pin", 35)
                adc_pin = machine.Pin(pin_num)
                self.adc = machine.ADC(adc_pin)
                self.adc.atten(machine.ADC.ATTN_11DB)  # Full range (~3.3V)
                self.adc.width(machine.ADC.WIDTH_12BIT)  # 12-bit (0-4095)
                log.info("Battery monitor enabled on GPIO%d", pin_num)
            except Exception as e:
                log.error("Battery ADC init failed: %s", e)
                self.enabled = False
    
    def read_voltage(self):
        """Read battery voltage in volts."""
        if not self.enabled or not self.adc:
            return None
        
        try:
            # Read ADC (12-bit, 0-4095)
            raw = self.adc.read()
            # Convert to voltage: (raw / 4095) * 3.3V * divider_ratio
            voltage = (raw / 4095.0) * 3.3 * self.divider_ratio
            return round(voltage, 2)
        except Exception as e:
            log.error("Battery read failed: %s", e)
            return None
    
    def read_percentage(self):
        """Read battery percentage (0-100)."""
        voltage = self.read_voltage()
        if voltage is None:
            return None
        
        # Linear interpolation between min and max voltage
        percent = ((voltage - self.min_voltage) / (self.max_voltage - self.min_voltage)) * 100
        percent = max(0, min(100, percent))  # Clamp to 0-100
        return round(percent)
    
    def is_low(self):
        """Check if battery is low."""
        percent = self.read_percentage()
        if percent is None:
            return False
        return percent < self.low_threshold
    
    def get_status(self):
        """Get complete battery status as dict."""
        return {
            "enabled": self.enabled,
            "voltage": self.read_voltage(),
            "percentage": self.read_percentage(),
            "low": self.is_low()
        }