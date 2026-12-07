"""
WiFi management for ESP32-CAM.

Defensive STA connect: clears stale state, settles, retries once in-boot.
Automatically syncs NTP time upon successful connection.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import time
import network
from .log import get_logger

log = get_logger("wifi")


class WiFiError(Exception):
    """WiFi operation error."""
    pass


class WiFiManager:
    def __init__(self):
        self._sta = network.WLAN(network.STA_IF)
        self._ap = network.WLAN(network.AP_IF)
        self._mdns = None
        self._mode = None

    def start_sta(self, ssid, password, hostname="esp32cam", timeout=15,
                  reconnect=True, set_hostname=False, sync_ntp=True, ntp_offset=0):
        if not ssid:
            raise WiFiError("SSID is required for STA mode")

        log.info("Connecting to STA: %s", ssid)

        if self._ap.active():
            self._ap.active(False)

        try:
            self._sta.disconnect()
        except Exception:
            pass

        self._sta.active(True)
        time.sleep_ms(100)

        if set_hostname:
            try:
                self._sta.config(dhcp_hostname=hostname)
            except Exception as e:
                log.debug("dhcp_hostname skipped: %s", e)

        for attempt in (1, 2):
            try:
                self._sta.connect(ssid, password)
            except Exception as e:
                log.error("connect() attempt %d raised: %s", attempt, e)

            start_time = time.time()
            while not self._sta.isconnected():
                if time.time() - start_time > timeout:
                    break
                time.sleep_ms(500)

            if self._sta.isconnected():
                break

            log.warning("STA attempt %d failed; resetting interface", attempt)
            try:
                self._sta.disconnect()
            except Exception:
                pass
            self._sta.active(False)
            time.sleep_ms(200)
            self._sta.active(True)
            time.sleep_ms(100)

        if not self._sta.isconnected():
            log.error("STA connection failed after retries")
            self._sta.active(False)
            return False

        self._setup_mdns(hostname)

        if reconnect:
            try:
                self._sta.config(reconnects=-1)
            except Exception:
                pass

        # --- NEW: Sync Time ---
        if sync_ntp:
            from .ntp import sync_time
            # Give the network 1 second to fully route before hitting NTP
            time.sleep(1) 
            sync_time(timezone_offset=ntp_offset)

        self._mode = "sta"
        log.info("STA connected. IP: %s", self._sta.ifconfig()[0])
        return True

    def start_ap(self, ssid="ESP32CAM-Setup", password="", channel=1, hidden=False):
        log.info("Starting AP: %s", ssid)

        if self._sta.isconnected():
            self._sta.disconnect()
        self._sta.active(False)

        self._ap.active(True)

        if password:
            self._ap.config(essid=ssid, password=password, channel=channel,
                            authmode=network.AUTH_WPA2_PSK, hidden=hidden)
        else:
            self._ap.config(essid=ssid, channel=channel,
                            authmode=network.AUTH_OPEN, hidden=hidden)

        self._mode = "ap"
        log.info("AP started. IP: %s", self._ap.ifconfig()[0])
        return True

    def start_mixed(self, sta_ssid, sta_password, ap_ssid="ESP32CAM-Setup",
                    ap_password="", hostname="esp32cam"):
        log.info("Starting mixed mode...")
        self.start_ap(ap_ssid, ap_password)
        sta_success = self.start_sta(sta_ssid, sta_password, hostname=hostname)
        self._mode = "mixed" if sta_success else "ap"
        return sta_success

    def stop(self):
        log.info("Stopping WiFi...")
        if self._sta.isconnected():
            self._sta.disconnect()
        self._sta.active(False)
        self._ap.active(False)
        if self._mdns:
            try:
                self._mdns.deinit()
            except Exception:
                pass
            self._mdns = None
        self._mode = None
        log.info("WiFi stopped")

    def is_connected(self):
        return self._sta.isconnected()

    def get_ip(self):
        if self._mode == "ap":
            return self._ap.ifconfig()[0]
        elif self._mode == "sta" and self._sta.isconnected():
            return self._sta.ifconfig()[0]
        elif self._mode == "mixed":
            return self._sta.ifconfig()[0] if self._sta.isconnected() else self._ap.ifconfig()[0]
        return None

    def get_mac(self):
        return ":".join(["%02x" % b for b in self._sta.config("mac")])

    def get_mode(self):
        return self._mode

    def _setup_mdns(self, hostname):
        try:
            import network
            if not hasattr(network, 'mDNS'):
                log.debug("mDNS not available in this firmware (use IP address)")
                return
            self._mdns = network.mDNS()
            self._mdns.begin(hostname)
            self._mdns.addService("_http", "_tcp", 80, "ESP32-CAM Web Server")
            log.info("mDNS registered as %s.local", hostname)
        except Exception as e:
            log.debug("mDNS setup failed: %s", e)
            self._mdns = None