"""
SD Card management for ESP32-CAM.

Mounting (with retry), directories, memory-safe image saving, clean
unmount, and a wear-free boot-attempt counter stored on the card.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import os
import machine
import time
import gc
from .log import get_logger

log = get_logger("sd")

# AI-Thinker ESP32-CAM SD Card SPI pins
SD_CS = 13
SD_SCK = 14
SD_MOSI = 15
SD_MISO = 2

BOOT_MARKER = "/sd/.bootcount"


def _ensure_sd_mounted():
    """Mount /sd if not already mounted. Returns True if usable."""
    try:
        os.stat("/sd")
        return True
    except OSError:
        pass
    try:
        sd = machine.SDCard(slot=1, cs=SD_CS, sck=SD_SCK,
                            mosi=SD_MOSI, miso=SD_MISO)
        os.mount(sd, "/sd")
        return True
    except Exception:
        return False


def boot_count_read():
    """Read consecutive-boot counter from SD (0 if unavailable)."""
    if not _ensure_sd_mounted():
        return 0
    try:
        with open(BOOT_MARKER, "rb") as f:
            return int(f.read() or b"0")
    except Exception:
        return 0


def boot_count_write(n):
    """Write consecutive-boot counter to SD (no-op if unavailable)."""
    if not _ensure_sd_mounted():
        return
    try:
        with open(BOOT_MARKER, "wb") as f:
            f.write(b"%d" % n)
    except Exception:
        pass


class SDManager:
    """
    SD Card manager.

    Usage:
        sd = SDManager()
        sd.mount()
        sd.save_image(jpeg_bytes, "doorbell")
        sd.unmount()
    """

    def __init__(self, mount_point="/sd", gallery_dir="/sd/captures"):
        self.mount_point = mount_point
        self.gallery_dir = gallery_dir
        self.is_mounted = False
        self._sd = None

    def _new_card(self):
        try:
            return machine.SDCard(slot=1, cs=SD_CS, sck=SD_SCK,
                                  mosi=SD_MOSI, miso=SD_MISO)
        except Exception as e:
            log.warning("SDCard with explicit pins failed: %s; trying slot defaults", e)
            return machine.SDCard(slot=1)

    def mount(self):
        """Mount the SD card (with one retry). Returns True if mounted."""
        if self.is_mounted:
            return True

        try:
            os.stat(self.mount_point)
            self.is_mounted = True
            log.info("SD card already mounted at %s", self.mount_point)
            return True
        except OSError:
            pass

        log.info("Mounting SD card...")
        for attempt in (1, 2):
            sd = None
            try:
                sd = self._new_card()
                os.mount(sd, self.mount_point)
                self._sd = sd
                self.is_mounted = True
                log.info("SD card mounted at %s", self.mount_point)
                self._ensure_dir(self.gallery_dir)
                return True
            except Exception as e:
                log.error("SD mount attempt %d failed: %s", attempt, e)
                if sd is not None:
                    try:
                        sd.deinit()
                    except Exception:
                        pass
                time.sleep_ms(200)

        self.is_mounted = False
        return False

    def unmount(self):
        """Unmount and release the SPI bus / pins."""
        if self.is_mounted:
            try:
                os.umount(self.mount_point)
            except Exception as e:
                log.error("Failed to unmount SD card: %s", e)
            self.is_mounted = False
        if self._sd is not None:
            try:
                self._sd.deinit()
            except Exception:
                pass
            self._sd = None
        log.info("SD card unmounted")

    def _ensure_dir(self, path):
        try:
            os.mkdir(path)
        except OSError as e:
            if e.args and e.args[0] == 17:  # EEXIST
                pass
            else:
                raise

    def save_image(self, jpeg_bytes, prefix="capture"):
        """Save JPEG bytes with a timestamp. Returns path or None."""
        if not self.is_mounted:
            log.error("SD card not mounted")
            return None

        gc.collect()

        try:
            ts = time.localtime()
            filename = "%s_%04d%02d%02d_%02d%02d%02d.jpg" % (
                prefix, ts[0], ts[1], ts[2], ts[3], ts[4], ts[5]
            )
            filepath = self.gallery_dir + "/" + filename

            log.info("Saving image to %s (%d bytes)", filepath, len(jpeg_bytes))

            with open(filepath, "wb") as f:
                f.write(jpeg_bytes)

            log.info("Image saved successfully")
            return filepath

        except Exception as e:
            log.error("Failed to save image to SD: %s", e)
            return None
        finally:
            gc.collect()

    def list_images(self, limit=20):
        """List recent images (newest first)."""
        if not self.is_mounted:
            return []
        try:
            files = os.listdir(self.gallery_dir)
            jpgs = [f for f in files if f.endswith(".jpg")]
            jpgs.sort(reverse=True)
            return jpgs[:limit]
        except Exception as e:
            log.error("Failed to list images: %s", e)
            return []

    def get_image_path(self, filename):
        return self.gallery_dir + "/" + filename