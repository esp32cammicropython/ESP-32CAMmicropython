"""
System Diagnostics for ESP32-CAM.
"""

import gc
import os
import time
from .log import get_logger

log = get_logger("diagnostics")

_boot_ticks = time.ticks_ms()

class Diagnostics:
    _sd_warned = False  # Prevent spamming the log on every poll
    
    def __init__(self, wifi_manager=None):
        self.wifi = wifi_manager
    
    def get_uptime(self):
        try:
            return time.ticks_diff(time.ticks_ms(), _boot_ticks) / 1000.0
        except Exception:
            return 0
    
    def get_uptime_string(self):
        seconds = int(self.get_uptime())
        if seconds < 60:
            return "%ds" % seconds
        elif seconds < 3600:
            return "%dm %ds" % (seconds // 60, seconds % 60)
        elif seconds < 86400:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return "%dh %dm" % (hours, minutes)
        else:
            days = seconds // 86400
            hours = (seconds % 86400) // 3600
            return "%dd %dh" % (days, hours)
    
    def get_ram_info(self):
        try:
            gc.collect()
            free = gc.mem_free()
            allocated = gc.mem_alloc()
            total = free + allocated
            percent_used = (allocated / total * 100) if total > 0 else 0
            return {
                "free_bytes": free,
                "free_kb": round(free / 1024, 1),
                "allocated_bytes": allocated,
                "total_bytes": total,
                "percent_used": round(percent_used, 1)
            }
        except Exception as e:
            log.error("RAM info failed: %s", e)
            return {"free_bytes": 0, "free_kb": 0, "percent_used": 0}
    
    def get_sd_info(self):
        try:
            stat = os.statvfs('/sd')
            block_size = stat[0]
            total_blocks = stat[2]
            free_blocks = stat[3]
            
            if total_blocks == 0 or block_size == 0:
                return {"mounted": True, "free_str": "Unknown", "total_str": "Unknown", "percent_used": 0}

            free_bytes = block_size * free_blocks
            total_bytes = block_size * total_blocks
            
            # Sanity check for the firmware statvfs bug
            if total_bytes < 10 * 1024 * 1024:
                if not Diagnostics._sd_warned:
                    log.warning("SD card reports suspiciously small size (%.1f MB). This is a known firmware quirk with os.statvfs. Actual card size is likely correct.", total_bytes / (1024*1024))
                    Diagnostics._sd_warned = True
                return {
                    "free_bytes": free_bytes,
                    "free_str": "Unknown",
                    "total_bytes": total_bytes,
                    "total_str": "Unknown",
                    "percent_used": 0,
                    "mounted": True
                }
            
            if total_bytes > 1024 * 1024 * 1024:
                free_str = "%.1f GB" % (free_bytes / (1024 * 1024 * 1024))
                total_str = "%.1f GB" % (total_bytes / (1024 * 1024 * 1024))
            else:
                free_str = "%.1f MB" % (free_bytes / (1024 * 1024))
                total_str = "%.1f MB" % (total_bytes / (1024 * 1024))
            
            percent_used = ((total_bytes - free_bytes) / total_bytes * 100) if total_bytes > 0 else 0
            
            return {
                "free_bytes": free_bytes,
                "free_str": free_str,
                "total_bytes": total_bytes,
                "total_str": total_str,
                "percent_used": round(percent_used, 1),
                "mounted": True
            }
        except OSError as e:
            return {
                "free_bytes": 0,
                "free_str": "N/A",
                "total_bytes": 0,
                "total_str": "N/A",
                "percent_used": 0,
                "mounted": False
            }
        except Exception as e:
            log.error("SD info failed: %s", e)
            return {"free_bytes": 0, "free_str": "Error", "mounted": False}
    
    def get_wifi_info(self):
        if not self.wifi:
            return {"connected": False, "rssi": None, "ip": "N/A"}
        
        try:
            connected = self.wifi.is_connected()
            ip = self.wifi.get_ip() or "N/A"
            mode = self.wifi.get_mode() or "unknown"
            
            rssi = None
            if connected:
                try:
                    sta = self.wifi._sta
                    status = sta.status()
                    if isinstance(status, int) and status < 0:
                        rssi = status
                except Exception:
                    pass
            
            return {
                "connected": connected,
                "mode": mode,
                "ip": ip,
                "rssi": rssi,
                "rssi_str": "%d dBm" % rssi if rssi is not None else "N/A"
            }
        except Exception as e:
            log.error("WiFi info failed: %s", e)
            return {"connected": False, "rssi": None, "ip": "Error"}
    
    def get_all(self):
        return {
            "uptime_seconds": self.get_uptime(),
            "uptime_str": self.get_uptime_string(),
            "ram": self.get_ram_info(),
            "sd": self.get_sd_info(),
            "wifi": self.get_wifi_info()
        }