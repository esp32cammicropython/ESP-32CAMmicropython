"""
High-level camera wrapper for ESP32-CAM.

Wraps MicroPython's camera module with robust error handling,
configuration management, and memory-safe frame capture.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import gc
from .log import get_logger

log = get_logger("camera")


# Frame size mapping (string -> camera module constant)
FRAME_SIZES = {
    "96x96": "FRAME_96X96",
    "QQVGA": "FRAME_QQVGA",
    "QCIF": "FRAME_QCIF",
    "HQVGA": "FRAME_HQVGA",
    "QVGA": "FRAME_QVGA",
    "240x240": "FRAME_240X240",
    "CIF": "FRAME_CIF",
    "HVGA": "FRAME_HVGA",
    "VGA": "FRAME_VGA",
    "SVGA": "FRAME_SVGA",
    "XGA": "FRAME_XGA",
    "SXGA": "FRAME_SXGA",
    "UXGA": "FRAME_UXGA",
    "QXGA": "FRAME_QXGA",
    "QHD": "FRAME_QHD",
    "QHD+": "FRAME_QSXGA",
    "WQXGA": "FRAME_WQXGA",
    "P_FHD": "FRAME_P_FHD",
    "P_HD": "FRAME_P_HD",
    "P_3MP": "FRAME_P_3MP",
    "HD": "FRAME_HD",
    "FHD": "FRAME_FHD",
}

# Default frame sizes for different use cases
FRAME_SIZE_PRESETS = {
    "low": "QVGA",
    "medium": "SVGA",
    "high": "XGA",
    "max": "UXGA",
}

# Special effects
SPECIAL_EFFECTS = {
    "none": "EFFECT_NONE",
    "negative": "EFFECT_NEG",
    "grayscale": "EFFECT_BW",
    "red": "EFFECT_RED",
    "green": "EFFECT_GREEN",
    "blue": "EFFECT_BLUE",
    "retro": "EFFECT_RETRO",
}

# White balance modes
WHITE_BALANCE = {
    "none": "WB_NONE",
    "sunny": "WB_SUNNY",
    "cloudy": "WB_CLOUDY",
    "office": "WB_OFFICE",
    "home": "WB_HOME",
}


class CameraError(Exception):
    """Camera operation error."""
    pass


class Camera:
    """
    High-level camera interface.
    
    Usage:
        board = Board("ai_thinker")
        cam = Camera(board)
        cam.init()
        jpeg = cam.capture()
        cam.deinit()
    """
    
    def __init__(self, board):
        """
        Initialize camera wrapper.
        
        Args:
            board: Board instance (used for feature detection)
        """
        self.board = board
        self._initialized = False
        self._camera = None
        self._quality = 12
        self._frame_size = "SVGA"
    
    def init(self, frame_size=None, quality=None):
        """
        Initialize the camera hardware.
        
        Args:
            frame_size: Frame size name (e.g., "SVGA") or None for default
            quality: JPEG quality 1-63 (lower = better) or None for default
        
        Returns:
            True if successful
        
        Raises:
            CameraError: If initialization fails
        """
        if self._initialized:
            log.warning("Camera already initialized")
            return True
        
        log.info("Initializing camera...")
        
        # Import camera module
        try:
            import camera
            self._camera = camera
        except ImportError:
            raise CameraError("Camera module not available. Is this firmware with camera support?")
        
        # Set frame size
        if frame_size:
            self._frame_size = frame_size
        
        if quality:
            self._quality = quality
        
        # Initialize camera (simple API - just index)
        try:
            result = self._camera.init(0)
            if not result:
                raise CameraError("Camera init returned False")
        except Exception as e:
            raise CameraError("Camera init failed: %s" % e)
        
        self._initialized = True
        log.info("Camera initialized successfully")
        
        # Apply settings
        self.set_frame_size(self._frame_size)
        self.set_quality(self._quality)
        
        return True
    
    def deinit(self):
        """Deinitialize the camera and release resources."""
        if not self._initialized:
            return
        
        log.info("Deinitializing camera...")
        
        try:
            self._camera.deinit()
        except Exception as e:
            log.error("Camera deinit failed: %s", e)
        
        self._initialized = False
        self._camera = None
        gc.collect()
        log.info("Camera deinitialized")
    
    def capture(self):
        """
        Capture a single frame.
        
        Returns:
            JPEG bytes or None if capture failed
        """
        if not self._initialized:
            raise CameraError("Camera not initialized")
        
        gc.collect()
        
        try:
            jpeg = self._camera.capture()
            if jpeg is None:
                log.warning("Capture returned None")
                return None
            
            log.debug("Captured %d bytes", len(jpeg))
            return jpeg
        
        except Exception as e:
            log.error("Capture failed: %s", e)
            return None
    
    def capture_to_file(self, filepath):
        """
        Capture a frame and save to file.
        Optimized for speed to avoid WDT resets during flash I/O.
        
        Args:
            filepath: Path to save JPEG file
        
        Returns:
            True if successful, False otherwise
        """
        if not self._initialized:
            raise CameraError("Camera not initialized")
        
        # Force garbage collection BEFORE capture to ensure maximum contiguous RAM
        gc.collect()
        
        try:
            jpeg = self._camera.capture()
            if jpeg is None:
                log.warning("Capture returned None")
                return False
            
            # Write in one single, fast operation
            with open(filepath, "wb") as f:
                f.write(jpeg)
            
            log.info("Saved capture to %s (%d bytes)", filepath, len(jpeg))
            return True
        
        except Exception as e:
            log.error("Failed to save capture: %s", e)
            return False
        finally:
            # Explicitly drop the reference to free RAM immediately
            jpeg = None
            gc.collect()
    
    def set_quality(self, quality):
        """
        Set JPEG quality.
        
        Args:
            quality: Quality 1-63 (lower = better quality)
        """
        if not (1 <= quality <= 63):
            raise ValueError("Quality must be 1-63")
        
        self._quality = quality
        
        if self._initialized:
            try:
                self._camera.quality(quality)
                log.debug("Quality set to %d", quality)
            except Exception as e:
                log.error("Failed to set quality: %s", e)
    
    def set_frame_size(self, size_name):
        """
        Set frame size.
        
        Args:
            size_name: Frame size name (e.g., "SVGA", "VGA", "XGA")
        """
        if size_name not in FRAME_SIZES:
            raise ValueError("Unknown frame size: %s" % size_name)
        
        self._frame_size = size_name
        
        if self._initialized:
            try:
                # Get the constant name and resolve it
                const_name = FRAME_SIZES[size_name]
                frame_const = getattr(self._camera, const_name)
                self._camera.framesize(frame_const)
                log.debug("Frame size set to %s", size_name)
            except Exception as e:
                log.error("Failed to set frame size: %s", e)
    
    def set_brightness(self, level):
        """Set brightness (-2 to 2)."""
        if not self._initialized:
            return
        
        try:
            self._camera.brightness(level)
        except Exception as e:
            log.error("Failed to set brightness: %s", e)
    
    def set_contrast(self, level):
        """Set contrast (-2 to 2)."""
        if not self._initialized:
            return
        
        try:
            self._camera.contrast(level)
        except Exception as e:
            log.error("Failed to set contrast: %s", e)
    
    def set_saturation(self, level):
        """Set saturation (-2 to 2)."""
        if not self._initialized:
            return
        
        try:
            self._camera.saturation(level)
        except Exception as e:
            log.error("Failed to set saturation: %s", e)
    
    def set_hmirror(self, enable):
        """Enable/disable horizontal mirror."""
        if not self._initialized:
            return
        
        try:
            self._camera.mirror(enable)
        except Exception as e:
            log.error("Failed to set mirror: %s", e)
    
    def set_vflip(self, enable):
        """Enable/disable vertical flip."""
        if not self._initialized:
            return
        
        try:
            self._camera.flip(enable)
        except Exception as e:
            log.error("Failed to set flip: %s", e)
    
    def set_special_effect(self, effect_name):
        """
        Set special effect.
        
        Args:
            effect_name: Effect name (e.g., "none", "negative", "grayscale")
        """
        if effect_name not in SPECIAL_EFFECTS:
            raise ValueError("Unknown effect: %s" % effect_name)
        
        if not self._initialized:
            return
        
        try:
            const_name = SPECIAL_EFFECTS[effect_name]
            effect_const = getattr(self._camera, const_name)
            self._camera.speffect(effect_const)
        except Exception as e:
            log.error("Failed to set special effect: %s", e)
    
    def set_white_balance(self, wb_name):
        """
        Set white balance mode.
        
        Args:
            wb_name: White balance name (e.g., "sunny", "cloudy", "office")
        """
        if wb_name not in WHITE_BALANCE:
            raise ValueError("Unknown white balance: %s" % wb_name)
        
        if not self._initialized:
            return
        
        try:
            const_name = WHITE_BALANCE[wb_name]
            wb_const = getattr(self._camera, const_name)
            self._camera.whitebalance(wb_const)
        except Exception as e:
            log.error("Failed to set white balance: %s", e)
    
    def is_initialized(self):
        """Check if camera is initialized."""
        return self._initialized
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.deinit()
        return False