"""
Utility functions for ESP32-CAM Suite.

Includes lightweight webhook sender optimized for MicroPython.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import socket
import gc
import ubinascii
from .log import get_logger

log = get_logger("utils")


def image_to_base64(jpeg_bytes):
    """
    Convert JPEG bytes to base64 string.
    Optimized to avoid MemoryError on large images.
    """
    gc.collect()
    try:
        # ubinascii.b2a_base64 adds a trailing newline, so we strip it
        b64 = ubinascii.b2a_base64(jpeg_bytes).decode('utf-8').strip()
        return b64
    except Exception as e:
        log.error("Base64 conversion failed: %s", e)
        return None


def send_webhook_json(url, payload, timeout=10):
    """
    Send a JSON payload to a webhook URL via raw sockets.
    Much more memory-efficient than urequests for ESP32.
    
    Args:
        url: Full webhook URL (e.g., "http://example.com/webhook")
        payload: Dictionary to send as JSON
        timeout: Connection timeout in seconds
    
    Returns:
        True if successful (HTTP 2xx), False otherwise
    """
    import json
    
    # Parse URL
    if not url.startswith("http://") and not url.startswith("https://"):
        log.error("Invalid URL: must start with http:// or https://")
        return False
    
    # Simple parser (assumes http://host:port/path or http://host/path)
    url_part = url.split("://", 1)[1]
    if "/" in url_part:
        host_part, path = url_part.split("/", 1)
        path = "/" + path
    else:
        host_part = url_part
        path = "/"
    
    if ":" in host_part:
        host, port_str = host_part.split(":", 1)
        port = int(port_str)
    else:
        host = host_part
        port = 80
    
    json_data = json.dumps(payload)
    
    # Build HTTP POST request
    request = "POST %s HTTP/1.1\r\n" % path
    request += "Host: %s\r\n" % host
    request += "Content-Type: application/json\r\n"
    request += "Content-Length: %d\r\n" % len(json_data)
    request += "Connection: close\r\n"
    request += "\r\n"
    request += json_data
    
    try:
        log.info("Sending webhook to %s", host)
        gc.collect()
        
        # Resolve host and connect
        addr = socket.getaddrinfo(host, port)[0][-1]
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(addr)
        
        # Send request in chunks if large, else all at once
        s.send(request.encode('utf-8'))
        
        # Read response (just enough to get status code)
        response = s.recv(128).decode('utf-8')
        s.close()
        
        if "200 OK" in response or "201 Created" in response or "202 Accepted" in response:
            log.info("Webhook sent successfully")
            return True
        else:
            log.warning("Webhook failed, response: %s", response.split('\r\n')[0])
            return False
            
    except Exception as e:
        log.error("Webhook send error: %s", e)
        return False
    finally:
        gc.collect()