"""
Raw-socket MQTT v5 Client for ESP32-CAM.

Implements MQTT v5 directly over raw TCP sockets. 
Negotiates Maximum Packet Size to prevent silent drops of large images,
and uses User Properties so clients like MQTTX auto-render thumbnails.

Copyright (C) 2026 ESP32-CAM Suite Contributors
License: GPL-3.0-or-later
"""

import socket
import gc
import json
from .log import get_logger

log = get_logger("mqtt")


def _utf8_len(s):
    """Encode a string with a 2-byte length prefix (MQTT format)."""
    b = s.encode('utf-8')
    return len(b).to_bytes(2, 'big') + b


def _var_len_int(length):
    """Encode an integer as an MQTT Variable Byte Integer."""
    res = bytearray()
    while True:
        byte = length % 128
        length = length // 128
        if length > 0:
            byte |= 0x80
        res.append(byte)
        if length == 0:
            break
    return bytes(res)


def _send_all(sock, data):
    """Ensure ALL bytes are sent over the socket (safe for large payloads)."""
    while data:
        sent = sock.send(data)
        if sent == 0:
            raise RuntimeError("Socket connection broken during send")
        data = data[sent:]


class MQTTManager:
    """
    Lightweight raw-socket MQTT v5 wrapper.
    """
    
    def __init__(self, cfg):
        self.cfg = cfg
        self.sock = None
        self.broker = cfg.get("mqtt.broker", "")
        self.port = cfg.get("mqtt.port", 1883)
        self.client_id = cfg.get("mqtt.client_id", "esp32cam")
        self.user = cfg.get("mqtt.user", "")
        self.password = cfg.get("mqtt.password", "")
        self.prefix = cfg.get("mqtt.topic_prefix", "esp32cam")
        self.connected = False
    
    def connect(self):
        if not self.broker:
            log.warning("MQTT broker not configured")
            return False
            
        if self.connected:
            return True
            
        log.info("Connecting to MQTT v5 broker: %s:%d", self.broker, self.port)
        gc.collect()
        
        try:
            addr = socket.getaddrinfo(self.broker, self.port)[0][-1]
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(10)
            self.sock.connect(addr)

            # --- MQTT v5 CONNECT Packet ---
            client_id_bytes = _utf8_len(self.client_id)
            
            # Negotiate Maximum Packet Size = 20480 (0x5000) to allow image transfer
            # Property ID 0x27 = Maximum Packet Size
            max_pkt_prop = b'\x27\x00\x00\x50\x00'
            props_len = b'\x05'  # 5 bytes of properties
            
            # Protocol Name: MQTT, Level: 5, Flags: Clean Start (0x02), 
            # KeepAlive: 60, Properties Length: 5, Max Packet Size Prop
            var_header = b'\x00\x04MQTT\x05\x02\x00\x3c' + props_len + max_pkt_prop
            payload = client_id_bytes
            remaining = len(var_header) + len(payload)
            
            packet = b'\x10' + _var_len_int(remaining) + var_header + payload
            _send_all(self.sock, packet)

            # Read CONNACK (at least 4 bytes)
            connack = self.sock.recv(4)
            if len(connack) >= 4 and connack[3] == 0:
                self.connected = True
                log.info("MQTT v5 connected (Max Packet Size negotiated)")
                return True
            else:
                log.error("MQTT connection refused: %s", connack)
                self.sock.close()
                return False

        except Exception as e:
            log.error("MQTT connection failed: %s", e)
            self.connected = False
            if self.sock:
                try:
                    self.sock.close()
                except Exception:
                    pass
            return False
    
    def _reconnect(self):
        self.connected = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
        return self.connect()
    
    def publish(self, topic, payload_bytes, content_type=None):
        """Publish raw bytes to a topic, optionally with a Content-Type property."""
        if not self.connected and not self._reconnect():
            return False
        try:
            topic_bytes = _utf8_len(topic)
            
            # Build MQTT v5 Properties
            properties = b''
            if content_type:
                # 0x26 = User Property identifier
                key = _utf8_len("Content-Type")
                val = _utf8_len(content_type)
                properties += b'\x26' + key + val
                
            props_len = _var_len_int(len(properties))
            
            # Calculate remaining length
            remaining = len(topic_bytes) + len(props_len) + len(properties) + len(payload_bytes)
            
            # 0x30 = PUBLISH, QoS 0
            packet = b'\x30' + _var_len_int(remaining) + topic_bytes + props_len + properties + payload_bytes
            _send_all(self.sock, packet)
            return True
        except Exception as e:
            log.error("MQTT publish failed: %s", e)
            return self._reconnect()

    def publish_telemetry(self, suffix, data_dict):
        """Publish a JSON dictionary with application/json content type."""
        topic = "%s/%s" % (self.prefix, suffix)
        payload = json.dumps(data_dict).encode('utf-8')
        return self.publish(topic, payload, "application/json")
    
    def publish_image(self, suffix, jpeg_bytes):
        """Publish raw binary JPEG with image/jpeg content type."""
        topic = "%s/%s" % (self.prefix, suffix)
        return self.publish(topic, jpeg_bytes, "image/jpeg")
    
    def disconnect(self):
        if self.sock and self.connected:
            try:
                # MQTT DISCONNECT packet
                self.sock.send(b'\xe0\x00')
                self.sock.close()
            except Exception:
                pass
            self.connected = False
            log.info("MQTT disconnected")