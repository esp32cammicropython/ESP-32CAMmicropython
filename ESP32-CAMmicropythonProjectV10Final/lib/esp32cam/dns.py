"""
Lightweight Captive DNS Server for ESP32-CAM.

Intercepts DNS queries and redirects all A-records to the ESP32's IP,
forcing mobile devices to open the captive portal web page.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import socket
import _thread
from .log import get_logger

log = get_logger("dns")


class CaptiveDNS:
    def __init__(self, ip="192.168.4.1"):
        self.ip = ip
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('0.0.0.0', 53))
        self.running = False

    def _build_response(self, query):
        """Build a minimal DNS response pointing to our IP."""
        transaction_id = query[:2]
        # Flags: 0x8180 (Standard response, Authoritative, No error)
        # QDCount=1, ANCount=1, NSCount=0, ARCount=0
        header = transaction_id + b'\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00'
        
        # Find the end of the question section
        idx = 12
        while idx < len(query) and query[idx] != 0:
            idx += 1
        idx += 5  # skip 0x00, QTYPE (2), QCLASS (2)
        question = query[12:idx]
        
        # Answer section:
        # Name: 0xC00C (Pointer to offset 12, the question name)
        # Type: 0x0001 (A record)
        # Class: 0x0001 (IN)
        # TTL: 0x0000003C (60 seconds)
        # RDLength: 0x0004 (4 bytes for IPv4)
        answer = b'\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04'
        
        ip_parts = [int(x) for x in self.ip.split('.')]
        answer += bytes(ip_parts)
        
        return header + question + answer

    def _listen(self):
        """Background thread to listen for DNS queries."""
        while self.running:
            try:
                data, addr = self.sock.recvfrom(512)
                if len(data) > 12:
                    response = self._build_response(data)
                    self.sock.sendto(response, addr)
            except Exception:
                pass

    def start(self):
        self.running = True
        _thread.start_new_thread(self._listen, ())
        log.info("Captive DNS listening on port 53")

    def stop(self):
        self.running = False
        try:
            self.sock.close()
        except Exception:
            pass