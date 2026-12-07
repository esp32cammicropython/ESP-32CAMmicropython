"""
LED control for ESP32-CAM white LED.

Provides simple on/off control, PWM brightness, and flash patterns.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import time
from machine import Pin, PWM
from .log import get_logger

log = get_logger("led")


class LED:
    """
    White LED control.
    
    Usage:
        board = Board("ai_thinker")
        led = LED(board)
        led.on()
        led.flash(duration_ms=100)
        led.off()
    """
    
    def __init__(self, board, use_pwm=False):
        """
        Initialize LED control.
        
        Args:
            board: Board instance with LED configuration
            use_pwm: Enable PWM brightness control (default False)
        """
        self.board = board
        self._gpio = board.get_led_gpio()
        self._use_pwm = use_pwm
        self._pin = None
        self._pwm = None
        self._state = False
        self._brightness = 1023  # Max brightness (0-1023)
        self._flash_on_capture = False
        
        if self._gpio is None:
            log.warning("Board has no LED")
            return
        
        # Initialize pin
        try:
            if use_pwm:
                self._pwm = PWM(Pin(self._gpio))
                self._pwm.freq(1000)  # 1kHz PWM frequency
                self._pwm.duty(0)  # Start off
                log.info("LED initialized with PWM on GPIO%d", self._gpio)
            else:
                self._pin = Pin(self._gpio, Pin.OUT)
                self._pin.value(0)  # Start off
                log.info("LED initialized on GPIO%d", self._gpio)
        except Exception as e:
            log.error("Failed to initialize LED: %s", e)
            self._pin = None
            self._pwm = None
    
    def on(self):
        """Turn LED on."""
        if self._pin:
            self._pin.value(1)
            self._state = True
            log.debug("LED on")
        elif self._pwm:
            self._pwm.duty(self._brightness)
            self._state = True
            log.debug("LED on (brightness=%d)", self._brightness)
    
    def off(self):
        """Turn LED off."""
        if self._pin:
            self._pin.value(0)
            self._state = False
            log.debug("LED off")
        elif self._pwm:
            self._pwm.duty(0)
            self._state = False
            log.debug("LED off")
    
    def toggle(self):
        """Toggle LED state."""
        if self._state:
            self.off()
        else:
            self.on()
    
    def set_brightness(self, brightness):
        """
        Set LED brightness (PWM only).
        
        Args:
            brightness: 0-1023 (0=off, 1023=max)
        """
        if not self._pwm:
            log.warning("PWM not enabled, brightness control unavailable")
            return
        
        if not (0 <= brightness <= 1023):
            raise ValueError("Brightness must be 0-1023")
        
        self._brightness = brightness
        if self._state:
            self._pwm.duty(brightness)
        log.debug("Brightness set to %d", brightness)
    
    def flash(self, duration_ms=100):
        """
        Flash LED for specified duration.
        
        Args:
            duration_ms: Flash duration in milliseconds
        """
        self.on()
        time.sleep_ms(duration_ms)
        self.off()
        log.debug("Flashed for %d ms", duration_ms)
    
    def blink(self, times=3, on_ms=200, off_ms=200):
        """
        Blink LED multiple times.
        
        Args:
            times: Number of blinks
            on_ms: On duration in milliseconds
            off_ms: Off duration in milliseconds
        """
        for i in range(times):
            self.on()
            time.sleep_ms(on_ms)
            self.off()
            if i < times - 1:  # Don't sleep after last blink
                time.sleep_ms(off_ms)
        log.debug("Blinked %d times", times)
    
    def sos(self):
        """Flash SOS pattern (... --- ...)."""
        # Three short
        for _ in range(3):
            self.flash(duration_ms=100)
            time.sleep_ms(100)
        
        time.sleep_ms(200)
        
        # Three long
        for _ in range(3):
            self.flash(duration_ms=300)
            time.sleep_ms(100)
        
        time.sleep_ms(200)
        
        # Three short
        for _ in range(3):
            self.flash(duration_ms=100)
            time.sleep_ms(100)
        
        log.debug("SOS pattern complete")
    
    def custom_pattern(self, pattern):
        """
        Flash custom pattern.
        
        Args:
            pattern: List of (on_ms, off_ms) tuples
                     Example: [(100, 100), (200, 100), (100, 100)]
        """
        for on_ms, off_ms in pattern:
            self.on()
            time.sleep_ms(on_ms)
            self.off()
            time.sleep_ms(off_ms)
        log.debug("Custom pattern complete")
    
    def set_flash_on_capture(self, enable):
        """
        Enable/disable flash on camera capture.
        
        Args:
            enable: True to flash on capture, False to disable
        """
        self._flash_on_capture = enable
        log.info("Flash on capture: %s", "enabled" if enable else "disabled")
    
    def should_flash_on_capture(self):
        """Check if LED should flash on camera capture."""
        return self._flash_on_capture
    
    def is_on(self):
        """Check if LED is currently on."""
        return self._state
    
    def is_available(self):
        """Check if LED is available on this board."""
        return self._pin is not None or self._pwm is not None
    
    def deinit(self):
        """Deinitialize LED and release resources."""
        self.off()
        if self._pwm:
            try:
                self._pwm.deinit()
            except Exception as e:
                log.error("PWM deinit failed: %s", e)
            self._pwm = None
        if self._pin:
            self._pin = None
        log.info("LED deinitialized")