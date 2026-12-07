"""
Logging module for ESP32-CAM Suite.

Memory-efficient, leveled logging with timestamps and module prefixes.
Designed for MicroPython on ESP32 with limited RAM.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import sys
import time

# Log levels
DEBUG = 10
INFO = 20
WARNING = 30
ERROR = 40
CRITICAL = 50

_LEVEL_NAMES = {
    DEBUG: "DEBUG",
    INFO: "INFO",
    WARNING: "WARNING",
    ERROR: "ERROR",
    CRITICAL: "CRITICAL",
}


class Logger:
    """
    Simple logger with level filtering and module prefix.
    
    Usage:
        log = get_logger("wifi")
        log.info("Connected to %s", ssid)
        log.error("Failed: %s", err)
    """
    
    def __init__(self, name, level=INFO):
        self.name = name
        self.level = level
        self._file = None
    
    def set_level(self, level):
        """Set minimum log level."""
        self.level = level
    
    def set_file(self, filepath):
        """
        Enable file logging to the given path.
        File is opened in append mode.
        """
        try:
            self._file = open(filepath, "a")
        except Exception as e:
            # Fail silently — logger should never crash the app
            self._file = None
    
    def _log(self, level, msg, *args):
        """Internal log method."""
        if level < self.level:
            return
        
        try:
            # Format message
            if args:
                formatted = msg % args
            else:
                formatted = msg
            
            # Timestamp
            t = time.time()
            ms = int((t - int(t)) * 1000)
            tm = time.localtime(t)
            timestamp = "%04d-%02d-%02d %02d:%02d:%02d.%03d" % (
                tm[0], tm[1], tm[2], tm[3], tm[4], tm[5], ms
            )
            
            # Level name
            level_name = _LEVEL_NAMES.get(level, "UNKNOWN")
            
            # Format line
            line = "[%s] [%s] [%s] %s\n" % (timestamp, level_name, self.name, formatted)
            
            # Write to stdout
            sys.stdout.write(line)
            
            # Write to file if enabled
            if self._file:
                try:
                    self._file.write(line)
                    self._file.flush()
                except Exception:
                    # File write failed — disable file logging
                    self._file.close()
                    self._file = None
        
        except Exception:
            # Never let logging crash the app
            pass
    
    def debug(self, msg, *args):
        """Log at DEBUG level."""
        self._log(DEBUG, msg, *args)
    
    def info(self, msg, *args):
        """Log at INFO level."""
        self._log(INFO, msg, *args)
    
    def warning(self, msg, *args):
        """Log at WARNING level."""
        self._log(WARNING, msg, *args)
    
    def error(self, msg, *args):
        """Log at ERROR level."""
        self._log(ERROR, msg, *args)
    
    def critical(self, msg, *args):
        """Log at CRITICAL level."""
        self._log(CRITICAL, msg, *args)


# Global log level
_global_level = INFO

# Logger cache
_loggers = {}


def set_global_level(level):
    """Set global log level for all new loggers."""
    global _global_level
    _global_level = level
    # Update existing loggers
    for logger in _loggers.values():
        logger.set_level(level)


def get_logger(name):
    """
    Get or create a logger for the given module name.
    
    Args:
        name: Module name (e.g., "wifi", "camera")
    
    Returns:
        Logger instance
    """
    if name not in _loggers:
        _loggers[name] = Logger(name, _global_level)
    return _loggers[name]